
from pathlib import Path

import numpy as np
import pandas as pd

from sklearn.metrics import log_loss


ROOT = Path(__file__).resolve().parents[2]

FILES = {
    "GCN": ROOT / "experiments/spatial_gcn_50m/gcn_predictions.csv",
    "Effective_GCN": ROOT / "experiments/gcn_loss_ablation_50m/effective/predictions.csv",
}

CLASSES = [1, 2, 3, 4]
PROB_COLS = [f"p_class_{c}" for c in CLASSES]

OUTPUT = ROOT / "experiments/gcn_probability_comparison"
OUTPUT.mkdir(parents=True, exist_ok=True)


def calculate_ece(y_true, probabilities, bins=10):
    confidence = probabilities.max(axis=1)
    predictions = np.array(CLASSES)[np.argmax(probabilities, axis=1)]
    correct = (predictions == y_true).astype(float)

    ece = 0.0
    edges = np.linspace(0, 1, bins + 1)

    for i in range(bins):
        if i == bins - 1:
            mask = (confidence >= edges[i]) & (confidence <= edges[i + 1])
        else:
            mask = (confidence >= edges[i]) & (confidence < edges[i + 1])

        if mask.any():
            ece += (
                mask.mean()
                * abs(correct[mask].mean() - confidence[mask].mean())
            )

    return ece


def evaluate(df, model, region):
    y = df["actual"].to_numpy(dtype=int)
    p = df[PROB_COLS].to_numpy(dtype=float)

    p = np.clip(p, 1e-12, 1.0)
    p = p / p.sum(axis=1, keepdims=True)

    predicted = np.array(CLASSES)[np.argmax(p, axis=1)]
    confidence = p.max(axis=1)
    entropy = -(p * np.log(p)).sum(axis=1)

    metrics = {
        "model": model,
        "region": region,
        "n": len(df),
        "accuracy": np.mean(predicted == y),
        "log_loss": log_loss(y, p, labels=CLASSES),
        "multiclass_brier": np.mean(
            np.sum(
                (p - np.eye(4)[y - 1]) ** 2,
                axis=1
            )
        ),
        "ece_10": calculate_ece(y, p),
        "mean_confidence": confidence.mean(),
        "mean_entropy": entropy.mean(),
    }

    class_rows = []

    for c in CLASSES:
        mask = y == c

        row = {
            "model": model,
            "region": region,
            "actual_class": c,
            "support": int(mask.sum()),
        }

        for j, predicted_class in enumerate(CLASSES):
            row[f"mean_p_class_{predicted_class}"] = (
                p[mask, j].mean() if mask.any() else np.nan
            )

        class_rows.append(row)

    return metrics, class_rows


all_metrics = []
all_class_results = []

loaded = {}

for model, path in FILES.items():
    print(f"\nLoading {model}: {path}")

    if not path.exists():
        raise FileNotFoundError(path)

    df = pd.read_csv(path)

    required = {
        "building_id", "region", "fold", "actual",
        "predicted", *PROB_COLS
    }

    missing = required - set(df.columns)

    if missing:
        raise ValueError(f"{model} is missing columns: {missing}")

    if df["building_id"].duplicated().any():
        raise ValueError(f"{model} has duplicate building IDs")

    loaded[model] = df

    print("Rows:", len(df))
    print("Unique buildings:", df["building_id"].nunique())


# Verify that the same buildings and labels are being compared.
base = loaded["GCN"].set_index("building_id").sort_index()
effective = loaded["Effective_GCN"].set_index("building_id").sort_index()

if not base.index.equals(effective.index):
    raise ValueError("Building ID alignment failed")

for col in ["region", "fold", "actual"]:
    if not base[col].equals(effective[col]):
        raise ValueError(f"Metadata alignment failed: {col}")

print("\nBuilding alignment: PASSED")
print("Metadata alignment: PASSED")


for model, df in loaded.items():
    for region in ["antakya", "jindires", "nurdagi", "ALL_REGIONS"]:
        subset = df if region == "ALL_REGIONS" else df[df["region"] == region]

        metrics, class_rows = evaluate(subset, model, region)

        all_metrics.append(metrics)
        all_class_results.extend(class_rows)


metrics_df = pd.DataFrame(all_metrics)
classes_df = pd.DataFrame(all_class_results)

metrics_df.to_csv(
    OUTPUT / "regional_probability_metrics.csv",
    index=False
)

classes_df.to_csv(
    OUTPUT / "probability_by_actual_class.csv",
    index=False
)

print("\n" + "=" * 90)
print("REGIONAL PROBABILITY METRICS")
print("=" * 90)

print(
    metrics_df.round(5).to_string(index=False)
)

print("\n" + "=" * 90)
print("MEAN CLASS PROBABILITIES CONDITIONED ON ACTUAL CLASS")
print("=" * 90)

print(
    classes_df.round(4).to_string(index=False)
)

print("\nSaved results to:", OUTPUT)
