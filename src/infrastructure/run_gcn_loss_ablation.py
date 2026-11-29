
from pathlib import Path
import json
import random

import numpy as np
import pandas as pd
import torch
import torch.nn.functional as F

from torch import nn
from torch_geometric.nn import GCNConv

from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    f1_score,
    precision_score,
    recall_score,
    confusion_matrix,
)


# ============================================================
# 1. CONFIGURATION
# ============================================================

ROOT = Path(__file__).resolve().parents[2]

FOLD_DIR = (
    ROOT / "data" / "processed" / "gnn_spatial_folds_50m"
)

OUTPUT_ROOT = (
    ROOT / "experiments" / "gcn_loss_ablation_50m"
)

MODEL_ROOT = (
    ROOT / "models" / "gnn" / "gcn_loss_ablation_50m"
)

REGIONS = ["antakya", "jindires", "nurdagi"]
FOLDS = range(1, 6)

FEATURE_NAMES = [
    "dem_raw",
    "epicenter_raw",
    "fault_raw",
    "lithology_raw",
    "pgv_raw",
]

NUM_FEATURES = 5
NUM_CLASSES = 4
HIDDEN_CHANNELS = 64

EPOCHS = 150
LEARNING_RATE = 0.01
WEIGHT_DECAY = 0.0005
DROPOUT = 0.3

BASE_SEED = 42

CLASS_LABELS = [1, 2, 3, 4]

EFFECTIVE_NUMBER_BETA = 0.9999

DEVICE = torch.device(
    "cuda" if torch.cuda.is_available() else "cpu"
)

# Four controlled loss configurations.
LOSS_CONFIGS = [
    "sqrt",
    "unweighted",
    "inverse",
    "effective",
]


# ============================================================
# 2. REPRODUCIBILITY
# ============================================================

def set_seed(seed):

    random.seed(seed)
    np.random.seed(seed)

    torch.manual_seed(seed)

    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)

    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False


# ============================================================
# 3. MODEL
# ============================================================

class SeismoGCN(nn.Module):

    def __init__(
        self,
        input_channels=5,
        hidden_channels=64,
        output_channels=4,
        dropout=0.3,
    ):

        super().__init__()

        self.conv1 = GCNConv(
            input_channels,
            hidden_channels
        )

        self.conv2 = GCNConv(
            hidden_channels,
            output_channels
        )

        self.dropout = dropout

    def forward(self, x, edge_index):

        x = self.conv1(x, edge_index)
        x = F.relu(x)

        x = F.dropout(
            x,
            p=self.dropout,
            training=self.training
        )

        x = self.conv2(x, edge_index)

        return x


# ============================================================
# 4. GRAPH LOADING
# ============================================================

def load_graph(path):

    if not path.exists():

        raise FileNotFoundError(
            f"Graph file not found: {path}"
        )

    graph = torch.load(
        path,
        map_location="cpu",
        weights_only=False
    )

    required_attributes = [
        "x",
        "y",
        "edge_index",
        "global_node_index",
        "building_id",
    ]

    for attribute in required_attributes:

        if not hasattr(graph, attribute):

            raise AttributeError(
                f"{path.name} is missing {attribute}"
            )

    return graph


# ============================================================
# 5. FEATURE NORMALIZATION
# ============================================================

def normalize_features(train_graph, test_graph):

    train_x = train_graph.x.float()
    test_x = test_graph.x.float()

    # Training-only statistics.
    mean = train_x.mean(dim=0)

    std = train_x.std(
        dim=0,
        unbiased=False
    )

    std = torch.where(
        std < 1e-8,
        torch.ones_like(std),
        std
    )

    train_x = (train_x - mean) / std
    test_x = (test_x - mean) / std

    if not torch.isfinite(train_x).all():
        raise ValueError("Non-finite training features.")

    if not torch.isfinite(test_x).all():
        raise ValueError("Non-finite test features.")

    return train_x, test_x, mean, std


# ============================================================
# 6. CLASS WEIGHT CALCULATION
# ============================================================

def calculate_class_weights(labels, method):

    counts = torch.bincount(
        labels,
        minlength=NUM_CLASSES
    ).float()

    if torch.any(counts == 0):

        raise ValueError(
            f"Missing training class: {counts.tolist()}"
        )

    if method == "sqrt":

        # Original baseline formula.
        weights = torch.sqrt(
            counts.sum() / (NUM_CLASSES * counts)
        )

    elif method == "inverse":

        # Inverse-frequency weighting.
        weights = 1.0 / counts

    elif method == "effective":

        # Effective-number weighting.
        beta = EFFECTIVE_NUMBER_BETA

        weights = (
            1.0 - beta
        ) / (
            1.0 - torch.pow(beta, counts)
        )

    elif method == "unweighted":

        return None, counts

    else:

        raise ValueError(
            f"Unknown weighting method: {method}"
        )

    # Normalize weights to mean approximately 1.
    weights = weights / weights.mean()

    if not torch.isfinite(weights).all():
        raise ValueError("Invalid class weights.")

    return weights, counts


# ============================================================
# 7. METRICS
# ============================================================

def calculate_metrics(actual, predicted):

    result = {
        "accuracy": accuracy_score(
            actual, predicted
        ),

        "balanced_accuracy": balanced_accuracy_score(
            actual, predicted
        ),

        "macro_f1": f1_score(
            actual,
            predicted,
            average="macro",
            zero_division=0
        ),

        "weighted_f1": f1_score(
            actual,
            predicted,
            average="weighted",
            zero_division=0
        ),
    }

    # Class-specific metrics.
    precision = precision_score(
        actual,
        predicted,
        labels=CLASS_LABELS,
        average=None,
        zero_division=0
    )

    recall = recall_score(
        actual,
        predicted,
        labels=CLASS_LABELS,
        average=None,
        zero_division=0
    )

    f1 = f1_score(
        actual,
        predicted,
        labels=CLASS_LABELS,
        average=None,
        zero_division=0
    )

    for index, label in enumerate(CLASS_LABELS):

        result[f"precision_L{label}"] = precision[index]
        result[f"recall_L{label}"] = recall[index]
        result[f"f1_L{label}"] = f1[index]

    return result


# ============================================================
# 8. RUN ONE FOLD
# ============================================================

def run_fold(region, fold, method):

    region_index = REGIONS.index(region)

    seed = (
        BASE_SEED
        + region_index * 100
        + fold
    )

    set_seed(seed)

    print("\n" + "=" * 80)
    print(
        f"LOSS: {method.upper()} | "
        f"REGION: {region.upper()} | FOLD: {fold}"
    )
    print("=" * 80)

    train_path = (
        FOLD_DIR /
        f"{region}_fold_{fold}_train.pt"
    )

    test_path = (
        FOLD_DIR /
        f"{region}_fold_{fold}_test.pt"
    )

    train_graph = load_graph(train_path)
    test_graph = load_graph(test_path)

    # --------------------------------------------------------
    # Graph separation checks.
    # --------------------------------------------------------

    train_ids = set(
        train_graph.global_node_index.tolist()
    )

    test_ids = set(
        test_graph.global_node_index.tolist()
    )

    if not train_ids.isdisjoint(test_ids):
        raise ValueError("Train/test node overlap detected.")

    if train_graph.x.shape[1] != NUM_FEATURES:
        raise ValueError("Unexpected training feature count.")

    if test_graph.x.shape[1] != NUM_FEATURES:
        raise ValueError("Unexpected test feature count.")

    # --------------------------------------------------------
    # Normalize using training nodes only.
    # --------------------------------------------------------

    train_x, test_x, feature_mean, feature_std = (
        normalize_features(
            train_graph,
            test_graph
        )
    )

    # Original labels 1-4 -> class indices 0-3.
    train_y = train_graph.y.long() - 1
    test_y = test_graph.y.long() - 1

    if train_y.min() != 0 or train_y.max() != 3:
        raise ValueError("Unexpected training labels.")

    if test_y.min() != 0 or test_y.max() != 3:
        raise ValueError("Unexpected test labels.")

    # --------------------------------------------------------
    # Move tensors to device.
    # --------------------------------------------------------

    train_x = train_x.to(DEVICE)
    train_y = train_y.to(DEVICE)

    train_edge_index = (
        train_graph.edge_index.to(DEVICE)
    )

    test_x = test_x.to(DEVICE)

    test_edge_index = (
        test_graph.edge_index.to(DEVICE)
    )

    # --------------------------------------------------------
    # Calculate weights from training labels only.
    # --------------------------------------------------------

    class_weights, class_counts = (
        calculate_class_weights(
            train_y.cpu(),
            method
        )
    )

    print("Training class counts:", class_counts.tolist())

    if class_weights is None:

        print("Class weights: None (unweighted)")

    else:

        print(
            "Class weights:",
            class_weights.numpy().round(5).tolist()
        )

        class_weights = class_weights.to(DEVICE)

    # --------------------------------------------------------
    # Initialize model.
    # --------------------------------------------------------

    model = SeismoGCN(
        input_channels=NUM_FEATURES,
        hidden_channels=HIDDEN_CHANNELS,
        output_channels=NUM_CLASSES,
        dropout=DROPOUT
    ).to(DEVICE)

    optimizer = torch.optim.Adam(
        model.parameters(),
        lr=LEARNING_RATE,
        weight_decay=WEIGHT_DECAY
    )

    criterion = nn.CrossEntropyLoss(
        weight=class_weights
    )

    print("Device:", DEVICE)
    print("Training started...")

    # --------------------------------------------------------
    # Training.
    # --------------------------------------------------------

    loss_history = []

    for epoch in range(1, EPOCHS + 1):

        model.train()

        optimizer.zero_grad()

        logits = model(
            train_x,
            train_edge_index
        )

        loss = criterion(
            logits,
            train_y
        )

        loss.backward()
        optimizer.step()

        loss_value = float(loss.item())

        loss_history.append({

            "loss_method": method,
            "region": region,
            "fold": fold,
            "epoch": epoch,
            "training_loss": loss_value,

        })

        if epoch == 1 or epoch % 25 == 0:

            print(
                f"Epoch {epoch:03d}/{EPOCHS} | "
                f"Loss: {loss_value:.5f}"
            )

    # --------------------------------------------------------
    # Evaluation.
    # --------------------------------------------------------

    model.eval()

    with torch.no_grad():

        test_logits = model(
            test_x,
            test_edge_index
        )

        probabilities = F.softmax(
            test_logits,
            dim=1
        )

        predictions = probabilities.argmax(
            dim=1
        )

    actual = test_y.cpu().numpy() + 1
    predicted = predictions.cpu().numpy() + 1

    probabilities_np = probabilities.cpu().numpy()

    # --------------------------------------------------------
    # Metrics.
    # --------------------------------------------------------

    metrics = calculate_metrics(
        actual,
        predicted
    )

    metrics.update({

        "loss_method": method,
        "region": region,
        "fold": fold,
        "train_nodes": train_graph.num_nodes,
        "test_nodes": test_graph.num_nodes,
        "epochs": EPOCHS,
        "seed": seed,

    })

    print("\nFold metrics:")

    print(
        f"Accuracy: {metrics['accuracy']:.4f}"
    )

    print(
        f"Balanced accuracy: "
        f"{metrics['balanced_accuracy']:.4f}"
    )

    print(
        f"Macro F1: {metrics['macro_f1']:.4f}"
    )

    for label in CLASS_LABELS:

        print(
            f"Level {label} recall: "
            f"{metrics[f'recall_L{label}']:.4f}"
        )

    # --------------------------------------------------------
    # Per-building predictions.
    # --------------------------------------------------------

    prediction_frame = pd.DataFrame({

        "building_id": test_graph.building_id,

        "global_node_index": (
            test_graph.global_node_index.cpu().numpy()
        ),

        "loss_method": method,

        "region": region,

        "fold": fold,

        "actual": actual,

        "predicted": predicted,

        "confidence": probabilities_np.max(axis=1),

        "p_class_1": probabilities_np[:, 0],

        "p_class_2": probabilities_np[:, 1],

        "p_class_3": probabilities_np[:, 2],

        "p_class_4": probabilities_np[:, 3],

    })

    # --------------------------------------------------------
    # Confusion matrix.
    # --------------------------------------------------------

    cm = confusion_matrix(
        actual,
        predicted,
        labels=CLASS_LABELS
    )

    confusion_records = []

    for i, actual_class in enumerate(CLASS_LABELS):

        for j, predicted_class in enumerate(CLASS_LABELS):

            confusion_records.append({

                "loss_method": method,
                "region": region,
                "fold": fold,

                "actual_class": actual_class,

                "predicted_class": predicted_class,

                "count": int(cm[i, j]),

            })

    # --------------------------------------------------------
    # Checkpoint.
    # --------------------------------------------------------

    method_model_dir = MODEL_ROOT / method
    method_model_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    checkpoint_path = (
        method_model_dir /
        f"{region}_fold_{fold}_gcn.pt"
    )

    torch.save({

        "model_state_dict": model.state_dict(),

        "feature_mean": feature_mean,

        "feature_std": feature_std,

        "class_weights": (
            class_weights.cpu()
            if class_weights is not None
            else None
        ),

        "class_counts": class_counts,

        "loss_method": method,

        "region": region,

        "fold": fold,

        "seed": seed,

        "architecture": "Two-layer GCN",

        "feature_names": FEATURE_NAMES,

        "epochs": EPOCHS,

        "hidden_channels": HIDDEN_CHANNELS,

        "dropout": DROPOUT,

        "learning_rate": LEARNING_RATE,

        "weight_decay": WEIGHT_DECAY,

    }, checkpoint_path)

    print("\nCheckpoint:", checkpoint_path.name)
    print("Fold completed.")

    return (
        metrics,
        prediction_frame,
        confusion_records,
        loss_history
    )


# ============================================================
# 9. POOLED METRICS
# ============================================================

def calculate_pooled_metrics(predictions_df):

    records = []

    # Separate regional metrics.
    for region in REGIONS:

        subset = predictions_df[
            predictions_df["region"] == region
        ]

        metrics = calculate_metrics(
            subset["actual"],
            subset["predicted"]
        )

        metrics.update({

            "region": region,
            "fold": "POOLED",
            "loss_method": subset["loss_method"].iloc[0],
            "train_nodes": None,
            "test_nodes": len(subset),
            "epochs": EPOCHS,
            "seed": None,

        })

        records.append(metrics)

    # Overall pooled metrics.
    metrics = calculate_metrics(
        predictions_df["actual"],
        predictions_df["predicted"]
    )

    metrics.update({

        "region": "ALL_REGIONS",
        "fold": "POOLED",
        "loss_method": predictions_df["loss_method"].iloc[0],
        "train_nodes": None,
        "test_nodes": len(predictions_df),
        "epochs": EPOCHS,
        "seed": None,

    })

    records.append(metrics)

    return pd.DataFrame(records)


# ============================================================
# 10. RUN ONE LOSS CONFIGURATION
# ============================================================

def run_configuration(method):

    print("\n\n" + "#" * 85)
    print(f"STARTING LOSS CONFIGURATION: {method.upper()}")
    print("#" * 85)

    all_metrics = []
    all_predictions = []
    all_confusions = []
    all_losses = []

    for region in REGIONS:

        for fold in FOLDS:

            (
                metrics,
                predictions,
                confusions,
                losses
            ) = run_fold(
                region,
                fold,
                method
            )

            all_metrics.append(metrics)
            all_predictions.append(predictions)
            all_confusions.extend(confusions)
            all_losses.extend(losses)

    metrics_df = pd.DataFrame(all_metrics)

    predictions_df = pd.concat(
        all_predictions,
        ignore_index=True
    )

    confusion_df = pd.DataFrame(
        all_confusions
    )

    losses_df = pd.DataFrame(
        all_losses
    )

    # Each building should appear exactly once
    # in the held-out predictions for this method.
    if len(predictions_df) != 30122:
        raise ValueError(
            f"Expected 30122 predictions, "
            f"got {len(predictions_df)}"
        )

    if predictions_df["building_id"].nunique() != 30122:
        raise ValueError(
            "Duplicate or missing building predictions."
        )

    pooled_df = calculate_pooled_metrics(
        predictions_df
    )

    final_metrics = pd.concat(
        [metrics_df, pooled_df],
        ignore_index=True
    )

    # --------------------------------------------------------
    # Save results in isolated method directory.
    # --------------------------------------------------------

    output_dir = OUTPUT_ROOT / method
    output_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    metrics_path = (
        output_dir / "fold_and_pooled_metrics.csv"
    )

    predictions_path = (
        output_dir / "predictions.csv"
    )

    confusion_path = (
        output_dir / "confusion_matrices.csv"
    )

    losses_path = (
        output_dir / "training_loss.csv"
    )

    config_path = (
        output_dir / "experiment_config.json"
    )

    final_metrics.to_csv(
        metrics_path,
        index=False
    )

    predictions_df.to_csv(
        predictions_path,
        index=False
    )

    confusion_df.to_csv(
        confusion_path,
        index=False
    )

    losses_df.to_csv(
        losses_path,
        index=False
    )

    config = {

        "experiment": "SeismoTwin GCN Loss Ablation",

        "loss_method": method,

        "graph_radius_metres": 50,

        "architecture": "Two-layer GCN",

        "input_features": FEATURE_NAMES,

        "hidden_channels": HIDDEN_CHANNELS,

        "output_classes": NUM_CLASSES,

        "epochs": EPOCHS,

        "learning_rate": LEARNING_RATE,

        "weight_decay": WEIGHT_DECAY,

        "dropout": DROPOUT,

        "effective_number_beta": EFFECTIVE_NUMBER_BETA,

        "normalization": "Training-only mean and standard deviation",

        "evaluation": "Three regions, five spatial folds each",

        "seed": BASE_SEED,

        "device": str(DEVICE),

        "test_data_used_for_training": False,

        "test_data_used_for_class_weights": False,

    }

    with open(
        config_path,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            config,
            file,
            indent=4
        )

    print("\n" + "=" * 80)
    print(f"COMPLETED: {method.upper()}")
    print("=" * 80)

    print("\nPooled metrics:")

    print(
        pooled_df[
            [
                "region",
                "accuracy",
                "balanced_accuracy",
                "macro_f1",
                "recall_L1",
                "recall_L2",
                "recall_L3",
                "recall_L4",
            ]
        ].round(4).to_string(index=False)
    )

    print("\nSaved to:", output_dir)

    return pooled_df


# ============================================================
# 11. MAIN
# ============================================================

def main():

    print("=" * 85)
    print("SEISMOTWIN: CONTROLLED GCN LOSS-FUNCTION ABLATION")
    print("=" * 85)

    print("PyTorch:", torch.__version__)
    print("CUDA available:", torch.cuda.is_available())
    print("Device:", DEVICE)

    if torch.cuda.is_available():

        print(
            "GPU:",
            torch.cuda.get_device_name(0)
        )

    print("\nConfigurations:", LOSS_CONFIGS)
    print("Total training runs:", len(LOSS_CONFIGS) * 15)

    OUTPUT_ROOT.mkdir(
        parents=True,
        exist_ok=True
    )

    MODEL_ROOT.mkdir(
        parents=True,
        exist_ok=True
    )

    all_pooled_results = []

    for method in LOSS_CONFIGS:

        pooled = run_configuration(method)

        all_pooled_results.append(pooled)

    # --------------------------------------------------------
    # Combined comparison.
    # --------------------------------------------------------

    combined = pd.concat(
        all_pooled_results,
        ignore_index=True
    )

    combined_path = (
        OUTPUT_ROOT / "all_methods_pooled_comparison.csv"
    )

    combined.to_csv(
        combined_path,
        index=False
    )

    overall = combined[
        combined["region"] == "ALL_REGIONS"
    ].copy()

    overall = overall.sort_values(
        "macro_f1",
        ascending=False
    )

    print("\n" + "=" * 85)
    print("FINAL LOSS ABLATION COMPARISON")
    print("=" * 85)

    print(
        overall[
            [
                "loss_method",
                "accuracy",
                "balanced_accuracy",
                "macro_f1",
                "weighted_f1",
                "recall_L1",
                "recall_L2",
                "recall_L3",
                "recall_L4",
            ]
        ].round(4).to_string(index=False)
    )

    print("\nCombined comparison saved:")
    print(combined_path)

    print("\nALL LOSS ABLATION EXPERIMENTS COMPLETED.")


if __name__ == "__main__":
    main()
