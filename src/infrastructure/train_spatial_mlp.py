
from pathlib import Path
import json
import random

import numpy as np
import pandas as pd
import torch
import torch.nn as nn

from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    f1_score,
    classification_report,
    confusion_matrix,
)


# ============================================================
# 1. CONFIGURATION
# ============================================================

ROOT = Path(__file__).resolve().parents[2]

FOLD_DIR = ROOT / "data" / "processed" / "gnn_spatial_folds_50m"
MANIFEST_PATH = FOLD_DIR / "gnn_spatial_fold_manifest.csv"

OUTPUT_DIR = ROOT / "experiments" / "spatial_mlp_50m"
CHECKPOINT_DIR = ROOT / "models" / "baselines" / "spatial_mlp_50m"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
CHECKPOINT_DIR.mkdir(parents=True, exist_ok=True)

DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")

EPOCHS = 150
LEARNING_RATE = 0.01
WEIGHT_DECAY = 0.0005
HIDDEN_DIM = 64
DROPOUT = 0.3
BASE_SEED = 42

CLASSES = [1, 2, 3, 4]


# ============================================================
# 2. REPRODUCIBILITY
# ============================================================

def set_seed(seed):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)

    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


# ============================================================
# 3. MODEL
# ============================================================

class SpatialMLP(nn.Module):

    def __init__(self, input_dim=5, hidden_dim=64, dropout=0.3):
        super().__init__()

        self.network = nn.Sequential(
            nn.Linear(input_dim, hidden_dim),
            nn.ReLU(),
            nn.Dropout(dropout),
            nn.Linear(hidden_dim, 4),
        )

    def forward(self, x):
        return self.network(x)


# ============================================================
# 4. LOAD GRAPH DATA AS FEATURE MATRICES
# ============================================================

def load_fold_graph(filename):

    path = FOLD_DIR / filename

    if not path.exists():
        raise FileNotFoundError(f"Missing fold file: {path}")

    # These files contain PyTorch Geometric Data objects.
    # We use node features and labels only, not edge_index.
    data = torch.load(
        path,
        map_location="cpu",
        weights_only=False
    )

    x = data.x.float()
    y = data.y.long().view(-1)

    if x.ndim != 2 or x.shape[1] != 5:
        raise ValueError(f"Unexpected feature shape: {x.shape}")

    if not torch.isfinite(x).all():
        raise ValueError(f"Non-finite features found in {filename}")

    if not torch.isin(y, torch.tensor(CLASSES)).all():
        raise ValueError(f"Unexpected labels found in {filename}")

    return x, y


# ============================================================
# 5. TRAINING-ONLY NORMALIZATION
# ============================================================

def normalize_features(train_x, test_x):

    mean = train_x.mean(dim=0)
    std = train_x.std(dim=0, unbiased=False)

    # Prevent division by zero for constant features.
    std[std == 0] = 1.0

    train_normalized = (train_x - mean) / std
    test_normalized = (test_x - mean) / std

    return train_normalized, test_normalized, mean, std


# ============================================================
# 6. CLASS WEIGHTS
# ============================================================

def calculate_class_weights(train_y):

    # Original labels are 1, 2, 3, 4.
    # CrossEntropyLoss expects class indices 0, 1, 2, 3.

    labels = train_y - 1

    counts = torch.bincount(labels, minlength=4).float()

    if (counts == 0).any():
        raise ValueError(
            f"A training fold is missing a class. Counts: {counts.tolist()}"
        )

    weights = 1.0 / torch.sqrt(counts)

    # Normalize weights to mean 1.
    weights = weights / weights.mean()

    return weights


# ============================================================
# 7. METRICS
# ============================================================

def calculate_metrics(actual, predicted):

    return {
        "accuracy": accuracy_score(actual, predicted),
        "balanced_accuracy": balanced_accuracy_score(
            actual, predicted
        ),
        "macro_f1": f1_score(
            actual, predicted,
            labels=CLASSES,
            average="macro",
            zero_division=0
        ),
        "weighted_f1": f1_score(
            actual, predicted,
            labels=CLASSES,
            average="weighted",
            zero_division=0
        ),
    }


# ============================================================
# 8. TRAIN ONE FOLD
# ============================================================

def train_one_fold(row, region_index):

    region = str(row["region"])
    fold = int(row["fold"])

    print("\n" + "=" * 72)
    print(f"REGION: {region.upper()} | FOLD: {fold}")
    print("=" * 72)

    seed = BASE_SEED + region_index * 100 + fold
    set_seed(seed)

    train_x, train_y = load_fold_graph(row["train_file"])
    test_x, test_y = load_fold_graph(row["test_file"])

    print(f"Training buildings: {len(train_y):,}")
    print(f"Testing buildings:  {len(test_y):,}")

    # Normalize using training data only.
    train_x, test_x, mean, std = normalize_features(
        train_x, test_x
    )

    # Convert labels from 1-4 to 0-3.
    train_labels = train_y - 1

    # Move tensors to the selected device.
    train_x = train_x.to(DEVICE)
    test_x = test_x.to(DEVICE)

    train_labels = train_labels.to(DEVICE)

    # Calculate class weights from training labels only.
    class_weights = calculate_class_weights(
        train_y
    ).to(DEVICE)

    model = SpatialMLP(
        input_dim=5,
        hidden_dim=HIDDEN_DIM,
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

    loss_records = []

    # --------------------------------------------------------
    # TRAINING
    # --------------------------------------------------------

    for epoch in range(1, EPOCHS + 1):

        model.train()

        optimizer.zero_grad()

        logits = model(train_x)

        loss = criterion(logits, train_labels)

        loss.backward()

        optimizer.step()

        loss_records.append({
            "region": region,
            "fold": fold,
            "epoch": epoch,
            "training_loss": loss.item()
        })

        if epoch == 1 or epoch % 25 == 0:
            print(
                f"Epoch {epoch:03d}/{EPOCHS} "
                f"| Loss: {loss.item():.5f}"
            )

    # --------------------------------------------------------
    # EVALUATION
    # --------------------------------------------------------

    model.eval()

    with torch.no_grad():

        logits = model(test_x)

        probabilities = torch.softmax(logits, dim=1)

        predicted_indices = probabilities.argmax(dim=1)

        predicted = (predicted_indices + 1).cpu().numpy()

        actual = test_y.cpu().numpy()

        probabilities = probabilities.cpu().numpy()

    confidence = probabilities.max(axis=1)

    entropy = -np.sum(
        probabilities * np.log(
            np.clip(probabilities, 1e-12, 1.0)
        ),
        axis=1
    )

    metrics = calculate_metrics(actual, predicted)

    print("\nFOLD RESULTS")

    for name, value in metrics.items():
        print(f"{name:20s}: {value:.4f}")

    # --------------------------------------------------------
    # SAVE PREDICTIONS
    # --------------------------------------------------------

    predictions = pd.DataFrame({
        "region": region.lower(),
        "fold": fold,
        "actual": actual,
        "predicted": predicted,
        "confidence": confidence,
        "entropy": entropy,
    })

    for class_index in range(4):
        predictions[f"p_class_{class_index + 1}"] = (
            probabilities[:, class_index]
        )

    # Save a fold-specific prediction file.
    fold_prediction_path = (
        OUTPUT_DIR /
        f"{region.lower()}_fold_{fold}_predictions.csv"
    )

    predictions.to_csv(fold_prediction_path, index=False)

    # --------------------------------------------------------
    # SAVE CHECKPOINT
    # --------------------------------------------------------

    checkpoint_path = (
        CHECKPOINT_DIR /
        f"{region.lower()}_fold_{fold}_mlp.pt"
    )

    torch.save({
        "model_state_dict": model.state_dict(),
        "input_dim": 5,
        "hidden_dim": HIDDEN_DIM,
        "dropout": DROPOUT,
        "feature_mean": mean,
        "feature_std": std,
        "class_weights": class_weights.cpu(),
        "region": region,
        "fold": fold,
        "epochs": EPOCHS,
    }, checkpoint_path)

    # --------------------------------------------------------
    # RETURN RESULTS
    # --------------------------------------------------------

    metrics_record = {
        "region": region.lower(),
        "fold": fold,
        "train_nodes": len(train_y),
        "test_nodes": len(test_y),
        **metrics
    }

    return (
        metrics_record,
        predictions,
        loss_records,
        actual,
        predicted
    )


# ============================================================
# 9. MAIN EXPERIMENT
# ============================================================

def main():

    print("=" * 72)
    print("SEISMOTWIN: FEATURE-ONLY MLP EXPERIMENT")
    print("=" * 72)

    print(f"Device: {DEVICE}")

    if torch.cuda.is_available():
        print(f"GPU: {torch.cuda.get_device_name(0)}")

    print("\nLoading spatial-block fold manifest...")

    manifest = pd.read_csv(MANIFEST_PATH)

    print(f"Fold evaluations: {len(manifest)}")

    if len(manifest) != 15:
        raise ValueError(
            f"Expected 15 folds, found {len(manifest)}"
        )

    metric_records = []
    prediction_frames = []
    loss_frames = []

    region_names = sorted(
        manifest["region"].astype(str).unique()
    )

    region_indices = {
        name: index
        for index, name in enumerate(region_names)
    }

    # --------------------------------------------------------
    # RUN ALL 15 FOLDS
    # --------------------------------------------------------

    for _, row in manifest.iterrows():

        region = str(row["region"])

        result = train_one_fold(
            row,
            region_indices[region]
        )

        metrics, predictions, losses, actual, predicted = result

        metric_records.append(metrics)

        prediction_frames.append(predictions)

        loss_frames.extend(losses)

    # --------------------------------------------------------
    # COMBINE RESULTS
    # --------------------------------------------------------

    metrics_df = pd.DataFrame(metric_records)

    predictions_df = pd.concat(
        prediction_frames,
        ignore_index=True
    )

    loss_df = pd.DataFrame(loss_frames)

    # Every building should appear exactly once in test data.
    if len(predictions_df) != 30122:
        raise ValueError(
            f"Expected 30122 predictions, got {len(predictions_df)}"
        )

    # --------------------------------------------------------
    # POOLED METRICS
    # --------------------------------------------------------

    pooled_records = []

    for region in ["OVERALL"] + sorted(
        predictions_df["region"].unique()
    ):

        if region == "OVERALL":
            subset = predictions_df
        else:
            subset = predictions_df[
                predictions_df["region"] == region
            ]

        actual = subset["actual"].to_numpy()
        predicted = subset["predicted"].to_numpy()

        pooled_records.append({
            "region": region,
            "test_nodes": len(subset),
            **calculate_metrics(actual, predicted)
        })

    pooled_df = pd.DataFrame(pooled_records)

    # --------------------------------------------------------
    # CLASS-WISE METRICS
    # --------------------------------------------------------

    classwise_records = []

    for region in ["OVERALL"] + sorted(
        predictions_df["region"].unique()
    ):

        if region == "OVERALL":
            subset = predictions_df
        else:
            subset = predictions_df[
                predictions_df["region"] == region
            ]

        report = classification_report(
            subset["actual"],
            subset["predicted"],
            labels=CLASSES,
            output_dict=True,
            zero_division=0
        )

        for damage_class in CLASSES:

            values = report[str(damage_class)]

            classwise_records.append({
                "region": region,
                "damage_class": damage_class,
                "precision": values["precision"],
                "recall": values["recall"],
                "f1_score": values["f1-score"],
                "support": values["support"]
            })

    classwise_df = pd.DataFrame(classwise_records)

    # --------------------------------------------------------
    # CONFUSION MATRICES
    # --------------------------------------------------------

    confusion_records = []

    for region in ["OVERALL"] + sorted(
        predictions_df["region"].unique()
    ):

        if region == "OVERALL":
            subset = predictions_df
        else:
            subset = predictions_df[
                predictions_df["region"] == region
            ]

        matrix = confusion_matrix(
            subset["actual"],
            subset["predicted"],
            labels=CLASSES
        )

        for i, actual_class in enumerate(CLASSES):
            for j, predicted_class in enumerate(CLASSES):

                confusion_records.append({
                    "region": region,
                    "actual_class": actual_class,
                    "predicted_class": predicted_class,
                    "count": int(matrix[i, j])
                })

    confusion_df = pd.DataFrame(confusion_records)

    # --------------------------------------------------------
    # SAVE EXPERIMENT OUTPUTS
    # --------------------------------------------------------

    metrics_df.to_csv(
        OUTPUT_DIR / "mlp_fold_metrics.csv",
        index=False
    )

    predictions_df.to_csv(
        OUTPUT_DIR / "mlp_predictions.csv",
        index=False
    )

    pooled_df.to_csv(
        OUTPUT_DIR / "mlp_pooled_metrics.csv",
        index=False
    )

    classwise_df.to_csv(
        OUTPUT_DIR / "mlp_classwise_metrics.csv",
        index=False
    )

    confusion_df.to_csv(
        OUTPUT_DIR / "mlp_confusion_matrices.csv",
        index=False
    )

    loss_df.to_csv(
        OUTPUT_DIR / "mlp_training_loss.csv",
        index=False
    )

    config = {
        "model": "Feature-only MLP",
        "input_features": [
            "dem_raw",
            "epicenter_raw",
            "fault_raw",
            "lithology_raw",
            "pgv_raw"
        ],
        "hidden_dim": HIDDEN_DIM,
        "dropout": DROPOUT,
        "epochs": EPOCHS,
        "learning_rate": LEARNING_RATE,
        "weight_decay": WEIGHT_DECAY,
        "class_weighting": "inverse square root frequency",
        "normalization": "training-only standardization",
        "validation": "5-fold spatial block CV within each region",
        "graph_edges_used": False,
        "device": str(DEVICE)
    }

    with open(
        OUTPUT_DIR / "mlp_experiment_config.json",
        "w",
        encoding="utf-8"
    ) as file:
        json.dump(config, file, indent=4)

    # --------------------------------------------------------
    # PRINT SUMMARY
    # --------------------------------------------------------

    print("\n" + "=" * 72)
    print("POOLED MLP METRICS")
    print("=" * 72)

    print(pooled_df.to_string(index=False))

    print("\n" + "=" * 72)
    print("CLASS-WISE F1 SCORES")
    print("=" * 72)

    print(
        classwise_df[
            ["region", "damage_class", "f1_score", "support"]
        ].to_string(index=False)
    )

    print("\n" + "=" * 72)
    print("SAVED OUTPUTS")
    print("=" * 72)

    print(f"Output directory: {OUTPUT_DIR}")
    print(f"Checkpoints: {CHECKPOINT_DIR}")

    print("\nMLP EXPERIMENT COMPLETED.")


if __name__ == "__main__":
    main()
