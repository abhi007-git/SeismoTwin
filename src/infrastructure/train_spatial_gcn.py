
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
    confusion_matrix,
    classification_report,
)


# ============================================================
# 1. CONFIGURATION
# ============================================================

ROOT = Path(__file__).resolve().parents[2]

FOLD_DIR = ROOT / "data" / "processed" / "gnn_spatial_folds_50m"

OUTPUT_DIR = ROOT / "experiments" / "spatial_gcn_50m"

MODEL_DIR = ROOT / "models" / "gnn" / "spatial_gcn_50m"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
MODEL_DIR.mkdir(parents=True, exist_ok=True)

REGIONS = ["antakya", "jindires", "nurdagi"]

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

DEVICE = torch.device(
    "cuda" if torch.cuda.is_available() else "cpu"
)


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
# 3. GCN ARCHITECTURE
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

    return graph


# ============================================================
# 5. TRAINING-ONLY FEATURE NORMALIZATION
# ============================================================

def normalize_features(train_graph, test_graph):

    train_x = train_graph.x.float()
    test_x = test_graph.x.float()

    # Statistics are calculated ONLY from training nodes.
    mean = train_x.mean(dim=0)

    std = train_x.std(
        dim=0,
        unbiased=False
    )

    # Constant features must not cause division by zero.
    std = torch.where(
        std < 1e-8,
        torch.ones_like(std),
        std
    )

    train_x = (train_x - mean) / std
    test_x = (test_x - mean) / std

    assert torch.isfinite(train_x).all()
    assert torch.isfinite(test_x).all()

    return train_x, test_x, mean, std


# ============================================================
# 6. CLASS WEIGHTS
# ============================================================

def calculate_class_weights(labels):

    counts = torch.bincount(
        labels,
        minlength=NUM_CLASSES
    ).float()

    if torch.any(counts == 0):

        raise ValueError(
            f"Missing training class. Counts: {counts.tolist()}"
        )

    # Inverse square-root weighting.
    weights = torch.sqrt(
        counts.sum() / (NUM_CLASSES * counts)
    )

    # Normalize weights to have mean approximately 1.
    weights = weights / weights.mean()

    return weights, counts


# ============================================================
# 7. METRICS
# ============================================================

def calculate_metrics(actual, predicted):

    return {
        "accuracy": accuracy_score(actual, predicted),

        "balanced_accuracy": balanced_accuracy_score(
            actual,
            predicted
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


# ============================================================
# 8. TRAIN ONE REGION-FOLD PAIR
# ============================================================

def run_fold(region, fold):

    seed = BASE_SEED + REGIONS.index(region) * 100 + fold

    set_seed(seed)

    print("\n" + "=" * 75)
    print(f"REGION: {region.upper()} | FOLD: {fold}")
    print("=" * 75)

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

    print(f"Training nodes: {train_graph.num_nodes}")
    print(f"Testing nodes:  {test_graph.num_nodes}")

    # --------------------------------------------------------
    # Validate graph separation.
    # --------------------------------------------------------

    train_ids = set(
        train_graph.global_node_index.tolist()
    )

    test_ids = set(
        test_graph.global_node_index.tolist()
    )

    assert train_ids.isdisjoint(test_ids)

    assert train_graph.x.shape[1] == NUM_FEATURES
    assert test_graph.x.shape[1] == NUM_FEATURES

    # --------------------------------------------------------
    # Feature normalization.
    # --------------------------------------------------------

    train_x, test_x, feature_mean, feature_std = (
        normalize_features(
            train_graph,
            test_graph
        )
    )

    # Original labels: 1, 2, 3, 4
    # CrossEntropyLoss expects: 0, 1, 2, 3

    train_y = train_graph.y.long() - 1
    test_y = test_graph.y.long() - 1

    assert train_y.min() == 0
    assert train_y.max() == 3
    assert test_y.min() == 0
    assert test_y.max() == 3

    # --------------------------------------------------------
    # Move tensors to GPU/CPU.
    # --------------------------------------------------------

    train_x = train_x.to(DEVICE)
    train_y = train_y.to(DEVICE)

    train_edge_index = train_graph.edge_index.to(DEVICE)

    test_x = test_x.to(DEVICE)

    test_edge_index = test_graph.edge_index.to(DEVICE)

    # --------------------------------------------------------
    # Class weights.
    # --------------------------------------------------------

    class_weights, class_counts = calculate_class_weights(
        train_y.cpu()
    )

    class_weights = class_weights.to(DEVICE)

    print(
        "Training class counts:",
        class_counts.tolist()
    )

    print(
        "Class weights:",
        class_weights.detach().cpu().numpy().round(3)
    )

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

    print(f"Device: {DEVICE}")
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
            "region": region,
            "fold": fold,
            "epoch": epoch,
            "training_loss": loss_value,
        })

        if epoch == 1 or epoch % 25 == 0:

            print(
                f"Epoch {epoch:03d}/{EPOCHS} | "
                f"Training loss: {loss_value:.5f}"
            )

    # --------------------------------------------------------
    # Evaluation.
    # Test graph is never used during training.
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

    metrics = calculate_metrics(
        actual,
        predicted
    )

    metrics.update({
        "region": region,
        "fold": fold,
        "train_nodes": train_graph.num_nodes,
        "test_nodes": test_graph.num_nodes,
        "epochs": EPOCHS,
        "seed": seed,
    })

    print("\nFold results:")

    for name, value in metrics.items():

        if isinstance(value, float):
            print(f"{name}: {value:.4f}")

    # --------------------------------------------------------
    # Save per-building predictions.
    # --------------------------------------------------------

    prediction_frame = pd.DataFrame({

        "building_id": test_graph.building_id,

        "global_node_index": (
            test_graph.global_node_index.cpu().numpy()
        ),

        "region": region,

        "fold": fold,

        "actual": actual,

        "predicted": predicted,

        "confidence": probabilities_np.max(axis=1),

        "entropy": -np.sum(
            probabilities_np *
            np.log(np.clip(probabilities_np, 1e-12, 1.0)),
            axis=1
        ),

        "p_class_1": probabilities_np[:, 0],

        "p_class_2": probabilities_np[:, 1],

        "p_class_3": probabilities_np[:, 2],

        "p_class_4": probabilities_np[:, 3],

    })

    # --------------------------------------------------------
    # Save confusion matrix.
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

                "region": region,

                "fold": fold,

                "actual_class": actual_class,

                "predicted_class": predicted_class,

                "count": int(cm[i, j]),

            })

    # --------------------------------------------------------
    # Save model checkpoint.
    # --------------------------------------------------------

    checkpoint_path = (
        MODEL_DIR /
        f"{region}_fold_{fold}_gcn.pt"
    )

    torch.save({

        "model_state_dict": model.state_dict(),

        "feature_mean": feature_mean,

        "feature_std": feature_std,

        "class_weights": class_weights.cpu(),

        "region": region,

        "fold": fold,

        "seed": seed,

        "architecture": "Two-layer GCN",

        "feature_names": FEATURE_NAMES,

        "epochs": EPOCHS,

        "hidden_channels": HIDDEN_CHANNELS,

        "dropout": DROPOUT,

    }, checkpoint_path)

    print(f"\nCheckpoint saved: {checkpoint_path.name}")

    print("Fold completed successfully.")

    return (
        metrics,
        prediction_frame,
        confusion_records,
        loss_history
    )


# ============================================================
# 9. MAIN EXPERIMENT
# ============================================================

def main():

    print("=" * 75)
    print("SEISMOTWIN SPATIAL-BLOCK GCN EXPERIMENT")
    print("=" * 75)

    print(f"PyTorch version: {torch.__version__}")
    print(f"CUDA available: {torch.cuda.is_available()}")
    print(f"Device: {DEVICE}")

    if torch.cuda.is_available():

        print(
            "GPU:",
            torch.cuda.get_device_name(0)
        )

    all_metrics = []
    all_predictions = []
    all_confusions = []
    all_losses = []

    for region in REGIONS:

        for fold in range(1, 6):

            (
                metrics,
                predictions,
                confusions,
                losses
            ) = run_fold(region, fold)

            all_metrics.append(metrics)

            all_predictions.append(predictions)

            all_confusions.extend(confusions)

            all_losses.extend(losses)

    # --------------------------------------------------------
    # Combine experiment results.
    # --------------------------------------------------------

    metrics_df = pd.DataFrame(all_metrics)

    predictions_df = pd.concat(
        all_predictions,
        ignore_index=True
    )

    confusion_df = pd.DataFrame(all_confusions)

    losses_df = pd.DataFrame(all_losses)

    # --------------------------------------------------------
    # Region-level pooled metrics.
    # Each building appears once in test predictions.
    # --------------------------------------------------------

    pooled_records = []

    for region in REGIONS:

        subset = predictions_df[
            predictions_df["region"] == region
        ]

        pooled = calculate_metrics(
            subset["actual"],
            subset["predicted"]
        )

        pooled.update({

            "region": region,

            "fold": "POOLED",

            "train_nodes": None,

            "test_nodes": len(subset),

            "epochs": EPOCHS,

            "seed": None,

        })

        pooled_records.append(pooled)

    pooled_df = pd.DataFrame(pooled_records)

    final_metrics = pd.concat(
        [metrics_df, pooled_df],
        ignore_index=True
    )

    # --------------------------------------------------------
    # Save outputs.
    # --------------------------------------------------------

    metrics_path = OUTPUT_DIR / "gcn_metrics.csv"

    predictions_path = OUTPUT_DIR / "gcn_predictions.csv"

    confusion_path = OUTPUT_DIR / "gcn_confusion_matrices.csv"

    losses_path = OUTPUT_DIR / "gcn_training_loss.csv"

    config_path = OUTPUT_DIR / "gcn_experiment_config.json"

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

        "experiment": "SeismoTwin Spatial-Block GCN",

        "graph_radius_metres": 50,

        "architecture": "Two-layer GCN",

        "input_features": FEATURE_NAMES,

        "hidden_channels": HIDDEN_CHANNELS,

        "output_classes": NUM_CLASSES,

        "epochs": EPOCHS,

        "learning_rate": LEARNING_RATE,

        "weight_decay": WEIGHT_DECAY,

        "dropout": DROPOUT,

        "class_weighting": "Inverse square-root frequency",

        "normalization": "Training-only mean and standard deviation",

        "evaluation": "Three regions, five spatial folds each",

        "seed": BASE_SEED,

        "device": str(DEVICE),

    }

    with open(config_path, "w", encoding="utf-8") as file:

        json.dump(
            config,
            file,
            indent=4
        )

    # --------------------------------------------------------
    # Final summary.
    # --------------------------------------------------------

    print("\n" + "=" * 75)
    print("SEISMOTWIN GCN EXPERIMENT SUMMARY")
    print("=" * 75)

    print("\nFold-level metrics:")

    print(
        metrics_df[
            [
                "region",
                "fold",
                "accuracy",
                "balanced_accuracy",
                "macro_f1",
                "weighted_f1",
            ]
        ].to_string(index=False)
    )

    print("\nRegion-level pooled metrics:")

    print(
        pooled_df[
            [
                "region",
                "accuracy",
                "balanced_accuracy",
                "macro_f1",
                "weighted_f1",
            ]
        ].to_string(index=False)
    )

    print("\nSaved files:")

    print(metrics_path)
    print(predictions_path)
    print(confusion_path)
    print(losses_path)
    print(config_path)

    print(f"\nModel checkpoints: {MODEL_DIR}")

    print("\nALL 15 GCN EVALUATIONS COMPLETED.")


if __name__ == "__main__":

    main()
