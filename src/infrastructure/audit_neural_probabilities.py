
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    f1_score,
    log_loss,
)

# --------------------------------------------------
# 1. PATHS
# --------------------------------------------------

root = Path(r"C:\Projects\SeismoTwin")

mlp_path = (
    root / "experiments/spatial_mlp_50m/mlp_predictions_with_ids.csv"
)

gcn_path = (
    root / "experiments/spatial_gcn_50m/gcn_predictions.csv"
)

output_dir = root / "experiments/model_comparison"
output_dir.mkdir(parents=True, exist_ok=True)

# --------------------------------------------------
# 2. LOAD DATA
# --------------------------------------------------

mlp = pd.read_csv(mlp_path)
gcn = pd.read_csv(gcn_path)

print("=" * 75)
print("SEISMOTWIN: MLP VS GCN PROBABILITY AUDIT")
print("=" * 75)

# --------------------------------------------------
# 3. ALIGN BY BUILDING ID
# --------------------------------------------------

merged = mlp.merge(
    gcn,
    on="building_id",
    suffixes=("_mlp", "_gcn"),
    validate="one_to_one",
)

if len(merged) != 30122:
    raise ValueError(
        f"Expected 30122 matched buildings, got {len(merged)}"
    )

if not (
    (merged["actual_mlp"] == merged["actual_gcn"]).all()
    and (merged["region_mlp"] == merged["region_gcn"]).all()
    and (merged["fold_mlp"] == merged["fold_gcn"]).all()
):
    raise ValueError("MLP and GCN metadata alignment failed!")

print("\nAlignment: PASSED")
print("Matched buildings:", len(merged))

# --------------------------------------------------
# 4. PROBABILITY MATRICES
# --------------------------------------------------

classes = [1, 2, 3, 4]

mlp_cols = [f"p_class_{c}_mlp" for c in classes]
gcn_cols = [f"p_class_{c}_gcn" for c in classes]

P_mlp = merged[mlp_cols].to_numpy()
P_gcn = merged[gcn_cols].to_numpy()

y = merged["actual_mlp"].to_numpy()

# Validate probability values.
for name, probabilities in [
    ("MLP", P_mlp),
    ("GCN", P_gcn),
]:
    if not np.isfinite(probabilities).all():
        raise ValueError(f"{name} has non-finite probabilities!")

    if (probabilities < 0).any() or (probabilities > 1).any():
        raise ValueError(f"{name} has probabilities outside [0, 1]!")

    if not np.allclose(probabilities.sum(axis=1), 1.0, atol=1e-4):
        raise ValueError(f"{name} probabilities do not sum to 1!")

print("Probability validation: PASSED")
# Normalize rounded probabilities for metric calculations.
P_mlp = P_mlp / P_mlp.sum(axis=1, keepdims=True)
P_gcn = P_gcn / P_gcn.sum(axis=1, keepdims=True)

print("Probability normalization: PASSED")

# --------------------------------------------------
# 5. PREDICTION METRICS
# --------------------------------------------------

def calculate_metrics(name, probabilities):
    predictions = np.argmax(probabilities, axis=1) + 1

    return {
        "model": name,
        "accuracy": accuracy_score(y, predictions),
        "balanced_accuracy": balanced_accuracy_score(y, predictions),
        "macro_f1": f1_score(
            y, predictions, labels=classes,
            average="macro", zero_division=0
        ),
        "weighted_f1": f1_score(
            y, predictions, labels=classes,
            average="weighted", zero_division=0
        ),
        "log_loss": log_loss(
            y, probabilities, labels=classes
        ),
        "mean_confidence": probabilities.max(axis=1).mean(),
        "mean_entropy": (
            -np.sum(
                probabilities * np.log(
                    np.clip(probabilities, 1e-12, 1)
                ),
                axis=1,
            )
        ).mean(),
    }


metrics = pd.DataFrame([
    calculate_metrics("MLP", P_mlp),
    calculate_metrics("GCN", P_gcn),
])

print("\n" + "=" * 75)
print("OVERALL PROBABILITY AND PREDICTION METRICS")
print("=" * 75)
print(metrics.to_string(index=False))

metrics.to_csv(
    output_dir / "neural_probability_metrics.csv",
    index=False,
)

# --------------------------------------------------
# 6. CLASS-WISE PROBABILITY ANALYSIS
# --------------------------------------------------

class_rows = []

for class_index, class_label in enumerate(classes):
    actual_mask = y == class_label

    for model_name, probabilities in [
        ("MLP", P_mlp),
        ("GCN", P_gcn),
    ]:
        predicted = np.argmax(probabilities, axis=1) + 1

        class_rows.append({
            "model": model_name,
            "class": class_label,
            "actual_count": int(actual_mask.sum()),
            "mean_probability_all": probabilities[:, class_index].mean(),
            "mean_probability_when_actual": (
                probabilities[actual_mask, class_index].mean()
            ),
            "median_probability_when_actual": (
                np.median(probabilities[actual_mask, class_index])
            ),
            "predicted_count": int((predicted == class_label).sum()),
            "recall": float(
                (predicted[actual_mask] == class_label).mean()
            ),
        })

classwise = pd.DataFrame(class_rows)

print("\n" + "=" * 75)
print("CLASS-WISE PROBABILITY ANALYSIS")
print("=" * 75)
print(classwise.round(5).to_string(index=False))

classwise.to_csv(
    output_dir / "neural_classwise_probabilities.csv",
    index=False,
)

# --------------------------------------------------
# 7. MLP VS GCN PROBABILITY DIFFERENCES
# --------------------------------------------------

difference = np.abs(P_mlp - P_gcn)

comparison = pd.DataFrame({
    "class": classes,
    "mean_absolute_probability_difference": difference.mean(axis=0),
    "median_absolute_probability_difference": np.median(
        difference, axis=0
    ),
    "maximum_absolute_probability_difference": difference.max(axis=0),
})

print("\n" + "=" * 75)
print("MLP VS GCN PROBABILITY DIFFERENCES")
print("=" * 75)
print(comparison.round(6).to_string(index=False))

print(
    "\nOverall mean absolute probability difference:",
    round(difference.mean(), 6),
)

comparison.to_csv(
    output_dir / "mlp_gcn_probability_difference.csv",
    index=False,
)

# --------------------------------------------------
# 8. BUILDING-LEVEL PREDICTION AGREEMENT
# --------------------------------------------------

mlp_predictions = np.argmax(P_mlp, axis=1) + 1
gcn_predictions = np.argmax(P_gcn, axis=1) + 1

agreement = pd.DataFrame({
    "building_id": merged["building_id"],
    "actual": y,
    "mlp_prediction": mlp_predictions,
    "gcn_prediction": gcn_predictions,
    "mlp_confidence": P_mlp.max(axis=1),
    "gcn_confidence": P_gcn.max(axis=1),
    "mlp_gcn_same_prediction": (
        mlp_predictions == gcn_predictions
    ),
})

print("\n" + "=" * 75)
print("BUILDING-LEVEL AGREEMENT")
print("=" * 75)

print(
    "Prediction agreement:",
    round(agreement["mlp_gcn_same_prediction"].mean(), 5),
)

print(
    "Buildings with different predictions:",
    int((~agreement["mlp_gcn_same_prediction"]).sum()),
)

agreement.to_csv(
    output_dir / "mlp_gcn_building_agreement.csv",
    index=False,
)

# --------------------------------------------------
# 9. FINAL OUTPUTS
# --------------------------------------------------

print("\n" + "=" * 75)
print("AUDIT COMPLETED")
print("=" * 75)

for filename in [
    "neural_probability_metrics.csv",
    "neural_classwise_probabilities.csv",
    "mlp_gcn_probability_difference.csv",
    "mlp_gcn_building_agreement.csv",
]:
    print(output_dir / filename)
