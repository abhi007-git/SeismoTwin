
from pathlib import Path
import json
import warnings

import numpy as np
import pandas as pd

from scipy.stats import spearmanr
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    f1_score,
    log_loss,
    roc_auc_score,
)


# ============================================================
# SEISMOTWIN: PREDICTION UNCERTAINTY AND RELIABILITY AUDIT
# ============================================================

ROOT = Path(__file__).resolve().parents[2]

MLP_PATH = (
    ROOT / "experiments" / "spatial_mlp_50m"
    / "mlp_predictions_with_ids.csv"
)

GCN_PATH = (
    ROOT / "experiments" / "spatial_gcn_50m"
    / "gcn_predictions.csv"
)

OUTPUT_DIR = ROOT / "experiments" / "uncertainty_audit"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

CLASSES = [1, 2, 3, 4]
PROB_COLS = [f"p_class_{c}" for c in CLASSES]
EPS = 1e-12
N_BINS = 10


def require_columns(df, columns, name):
    missing = sorted(set(columns) - set(df.columns))
    if missing:
        raise ValueError(f"{name} missing columns: {missing}")



def validate_predictions(df, name):
    required = [
        "building_id", "region", "fold", "actual",
        "predicted", "confidence", "entropy",
        *PROB_COLS,
    ]

    missing = sorted(set(required) - set(df.columns))
    if missing:
        raise ValueError(f"{name} missing columns: {missing}")

    if df["building_id"].isna().any():
        raise ValueError(f"{name}: missing building IDs")

    if df["building_id"].duplicated().any():
        raise ValueError(f"{name}: duplicate building IDs")

    if not set(df["actual"].unique()).issubset(CLASSES):
        raise ValueError(f"{name}: unexpected actual labels")

    if not set(df["predicted"].unique()).issubset(CLASSES):
        raise ValueError(f"{name}: unexpected predicted labels")

    probs = df[PROB_COLS].to_numpy(dtype=float)

    # Validate probability values.
    if not np.isfinite(probs).all():
        raise ValueError(f"{name}: non-finite probabilities")

    if (probs < -EPS).any() or (probs > 1 + EPS).any():
        raise ValueError(f"{name}: probabilities outside [0,1]")

    # Validate row sums.
    row_sums = probs.sum(axis=1)

    if not np.isfinite(row_sums).all() or (row_sums <= 0).any():
        raise ValueError(f"{name}: invalid probability row sums")

    if not np.allclose(row_sums, 1.0, atol=1e-5):
        raise ValueError(
            f"{name}: probability sums differ substantially from 1"
        )

    # Normalize tiny floating-point differences.
    probs = probs / row_sums[:, np.newaxis]

    if not np.allclose(probs.sum(axis=1), 1.0, atol=1e-12):
        raise ValueError(f"{name}: probability normalization failed")

    # Verify predicted class.
    expected_pred = np.array(CLASSES)[np.argmax(probs, axis=1)]

    if not np.array_equal(
        expected_pred, df["predicted"].to_numpy()
    ):
        raise ValueError(
            f"{name}: predicted class disagrees with probabilities"
        )

    # Verify confidence.
    expected_conf = probs.max(axis=1)

    if not np.allclose(
        expected_conf, df["confidence"].to_numpy(), atol=1e-5
    ):
        raise ValueError(
            f"{name}: confidence does not match probabilities"
        )

    return probs


def entropy_from_probabilities(probs):
    p = np.clip(probs, EPS, 1.0)
    return -(p * np.log(p)).sum(axis=1)


def expected_calibration_error(confidence, correct, bins=N_BINS):
    edges = np.linspace(0.0, 1.0, bins + 1)
    ece = 0.0
    records = []

    for i in range(bins):
        lower, upper = edges[i], edges[i + 1]

        if i == bins - 1:
            mask = (confidence >= lower) & (confidence <= upper)
        else:
            mask = (confidence >= lower) & (confidence < upper)

        count = int(mask.sum())

        if count == 0:
            continue

        mean_conf = float(confidence[mask].mean())
        accuracy = float(correct[mask].mean())
        weight = count / len(confidence)

        ece += weight * abs(accuracy - mean_conf)

        records.append({
            "bin": i + 1,
            "lower_confidence": lower,
            "upper_confidence": upper,
            "count": count,
            "mean_confidence": mean_conf,
            "observed_accuracy": accuracy,
            "absolute_gap": abs(accuracy - mean_conf),
        })

    return float(ece), pd.DataFrame(records)


def safe_auc(errors, score):
    if len(np.unique(errors)) < 2:
        return np.nan
    return float(roc_auc_score(errors, score))


def model_metrics(df, probs, model_name):
    actual = df["actual"].to_numpy(dtype=int)
    predicted = df["predicted"].to_numpy(dtype=int)
    confidence = probs.max(axis=1)
    entropy = entropy_from_probabilities(probs)
    normalized_entropy = entropy / np.log(len(CLASSES))
    correct = (actual == predicted)
    errors = (~correct).astype(int)

    ece, calibration_bins = expected_calibration_error(
        confidence, correct.astype(int)
    )

    brier = np.mean(
        np.sum(
            (probs - np.eye(len(CLASSES))[actual - 1]) ** 2,
            axis=1
        )
    )

    metrics = {
        "model": model_name,
        "n": len(df),
        "accuracy": accuracy_score(actual, predicted),
        "balanced_accuracy": balanced_accuracy_score(actual, predicted),
        "macro_f1": f1_score(
            actual, predicted, labels=CLASSES,
            average="macro", zero_division=0
        ),
        "log_loss": log_loss(actual, probs, labels=CLASSES),
        "multiclass_brier_score": brier,
        "expected_calibration_error_10_bins": ece,
        "mean_confidence": float(confidence.mean()),
        "mean_entropy": float(entropy.mean()),
        "mean_normalized_entropy": float(normalized_entropy.mean()),
        "error_rate": float(errors.mean()),
        "error_auc_using_entropy": safe_auc(errors, entropy),
        "error_auc_using_one_minus_confidence": safe_auc(
            errors, 1.0 - confidence
        ),
        "spearman_entropy_vs_error": (
            float(spearmanr(entropy, errors).statistic)
            if np.unique(entropy).size > 1 else np.nan
        ),
    }

    calibration_bins.insert(0, "model", model_name)

    return metrics, calibration_bins, confidence, entropy, correct


def selective_performance(actual, predicted, uncertainty, model_name, metric):
    order = np.argsort(uncertainty)
    rows = []

    for coverage in [1.0, 0.9, 0.8, 0.7, 0.5, 0.25]:
        keep_n = max(1, int(np.ceil(len(order) * coverage)))
        selected = order[:keep_n]

        rows.append({
            "model": model_name,
            "uncertainty_metric": metric,
            "requested_coverage": coverage,
            "actual_coverage": keep_n / len(order),
            "retained_buildings": keep_n,
            "accuracy": accuracy_score(
                actual[selected], predicted[selected]
            ),
            "error_rate": float(
                (actual[selected] != predicted[selected]).mean()
            ),
        })

    return rows


def classwise_table(df, probs, model_name):
    rows = []
    actual = df["actual"].to_numpy(dtype=int)
    predicted = df["predicted"].to_numpy(dtype=int)
    entropy = entropy_from_probabilities(probs)

    for c in CLASSES:
        mask = actual == c
        count = int(mask.sum())

        rows.append({
            "model": model_name,
            "actual_level": c,
            "building_count": count,
            "recall": (
                float((predicted[mask] == c).mean())
                if count else np.nan
            ),
            "mean_probability_assigned_to_actual_level": (
                float(probs[mask, c - 1].mean())
                if count else np.nan
            ),
            "mean_entropy": (
                float(entropy[mask].mean())
                if count else np.nan
            ),
            "mean_confidence": (
                float(probs[mask].max(axis=1).mean())
                if count else np.nan
            ),
        })

    return rows


# ============================================================
# 1. LOAD AND VALIDATE
# ============================================================

print("=" * 75)
print("SEISMOTWIN: PREDICTION UNCERTAINTY AUDIT")
print("=" * 75)

print("\n[1/6] Loading predictions...")

if not MLP_PATH.exists() or not GCN_PATH.exists():
    raise FileNotFoundError("One or both prediction files are missing.")

mlp = pd.read_csv(MLP_PATH)
gcn = pd.read_csv(GCN_PATH)

# Sort before extracting probability arrays so that
# probabilities remain aligned with their building IDs.
mlp = mlp.sort_values("building_id").reset_index(drop=True)
gcn = gcn.sort_values("building_id").reset_index(drop=True)

mlp_probs = validate_predictions(mlp, "MLP")
gcn_probs = validate_predictions(gcn, "GCN")

print("MLP rows:", f"{len(mlp):,}")
print("GCN rows:", f"{len(gcn):,}")


# ============================================================
# 2. ALIGN BUILDINGS
# ============================================================

print("\n[2/6] Aligning building predictions...")

mlp = mlp.copy()
gcn = gcn.copy()

mlp["region"] = mlp["region"].astype(str).str.lower()
gcn["region"] = gcn["region"].astype(str).str.lower()

mlp = mlp.sort_values("building_id").reset_index(drop=True)
gcn = gcn.sort_values("building_id").reset_index(drop=True)

if set(mlp["building_id"]) != set(gcn["building_id"]):
    raise ValueError("MLP and GCN building ID sets differ.")

aligned = mlp.merge(
    gcn,
    on="building_id",
    how="inner",
    suffixes=("_mlp", "_gcn"),
    validate="one_to_one",
)

for col in ["region", "fold", "actual", "global_node_index"]:
    left = aligned[f"{col}_mlp"]
    right = aligned[f"{col}_gcn"]

    if not left.equals(right):
        raise ValueError(f"MLP/GCN alignment mismatch: {col}")

if len(aligned) != 30122:
    warnings.warn(
        f"Expected 30,122 buildings; found {len(aligned)}."
    )

print("Aligned buildings:", f"{len(aligned):,}")
print("Metadata alignment: PASSED")


# ============================================================
# 3. MODEL RELIABILITY AND CALIBRATION
# ============================================================

print("\n[3/6] Computing reliability metrics...")

metric_rows = []
calibration_frames = []
classwise_rows = []
selective_rows = []

for model_name, source_df, probs in [
    ("MLP", mlp, mlp_probs),
    ("GCN", gcn, gcn_probs),
]:

    metrics, bins, confidence, entropy, correct = model_metrics(
        source_df, probs, model_name
    )

    metric_rows.append(metrics)
    calibration_frames.append(bins)

    classwise_rows.extend(
        classwise_table(source_df, probs, model_name)
    )

    actual = source_df["actual"].to_numpy(dtype=int)
    predicted = source_df["predicted"].to_numpy(dtype=int)

    selective_rows.extend(
        selective_performance(
            actual, predicted, entropy,
            model_name, "predictive_entropy"
        )
    )

    selective_rows.extend(
        selective_performance(
            actual, predicted, 1.0 - confidence,
            model_name, "one_minus_confidence"
        )
    )


metrics_df = pd.DataFrame(metric_rows)
calibration_df = pd.concat(calibration_frames, ignore_index=True)
classwise_df = pd.DataFrame(classwise_rows)
selective_df = pd.DataFrame(selective_rows)

metrics_df.to_csv(
    OUTPUT_DIR / "uncertainty_reliability_metrics.csv", index=False
)
calibration_df.to_csv(
    OUTPUT_DIR / "calibration_bins.csv", index=False
)
classwise_df.to_csv(
    OUTPUT_DIR / "classwise_uncertainty.csv", index=False
)
selective_df.to_csv(
    OUTPUT_DIR / "selective_prediction_metrics.csv", index=False
)


# ============================================================
# 4. BUILDING-LEVEL UNCERTAINTY AND DISAGREEMENT
# ============================================================

print("\n[4/6] Calculating building-level uncertainty...")

building = pd.DataFrame({
    "building_id": aligned["building_id"],
    "region": aligned["region_mlp"],
    "fold": aligned["fold_mlp"],
    "actual": aligned["actual_mlp"],
    "mlp_predicted": aligned["predicted_mlp"],
    "gcn_predicted": aligned["predicted_gcn"],
    "mlp_confidence": aligned["confidence_mlp"],
    "gcn_confidence": aligned["confidence_gcn"],
    "mlp_entropy": entropy_from_probabilities(mlp_probs),
    "gcn_entropy": entropy_from_probabilities(gcn_probs),
})

for i, col in enumerate(PROB_COLS):
    building[f"mlp_{col}"] = mlp_probs[:, i]
    building[f"gcn_{col}"] = gcn_probs[:, i]
    building[f"mean_{col}"] = (
        mlp_probs[:, i] + gcn_probs[:, i]
    ) / 2.0

building["mlp_correct"] = (
    building["mlp_predicted"] == building["actual"]
)
building["gcn_correct"] = (
    building["gcn_predicted"] == building["actual"]
)

building["model_disagreement"] = (
    building["mlp_predicted"] != building["gcn_predicted"]
)

building["probability_mean_absolute_difference"] = np.mean(
    np.abs(mlp_probs - gcn_probs), axis=1
)

building["mean_model_entropy"] = (
    building["mlp_entropy"] + building["gcn_entropy"]
) / 2.0

building["mean_model_confidence"] = (
    building["mlp_confidence"] + building["gcn_confidence"]
) / 2.0

building["normalized_entropy"] = (
    building["mean_model_entropy"] / np.log(len(CLASSES))
)

# An uncertainty-only ranking. It is NOT a damage-risk ranking.
building["uncertainty_priority_score"] = (
    0.5 * building["normalized_entropy"]
    + 0.5 * building["model_disagreement"].astype(float)
)

building = building.sort_values(
    "uncertainty_priority_score",
    ascending=False
).reset_index(drop=True)

building["uncertainty_rank"] = np.arange(1, len(building) + 1)

building.to_csv(
    OUTPUT_DIR / "building_level_uncertainty.csv",
    index=False
)

# Highest uncertainty 10% shortlist.
shortlist_n = int(np.ceil(0.10 * len(building)))

shortlist = building.head(shortlist_n).copy()
shortlist["shortlist_basis"] = (
    "Highest combined predictive entropy and MLP-GCN disagreement"
)

shortlist.to_csv(
    OUTPUT_DIR / "uncertainty_inspection_shortlist_top10pct.csv",
    index=False
)


# ============================================================
# 5. REGION AND FOLD ANALYSIS
# ============================================================

print("\n[5/6] Computing region and fold summaries...")

group_rows = []

for (region, fold), group in building.groupby(["region", "fold"]):
    group_rows.append({
        "region": region,
        "fold": int(fold),
        "building_count": len(group),
        "mlp_accuracy": float(group["mlp_correct"].mean()),
        "gcn_accuracy": float(group["gcn_correct"].mean()),
        "mlp_mean_entropy": float(group["mlp_entropy"].mean()),
        "gcn_mean_entropy": float(group["gcn_entropy"].mean()),
        "disagreement_rate": float(
            group["model_disagreement"].mean()
        ),
        "mean_probability_difference": float(
            group["probability_mean_absolute_difference"].mean()
        ),
    })

fold_df = pd.DataFrame(group_rows)

fold_df.to_csv(
    OUTPUT_DIR / "region_fold_uncertainty.csv",
    index=False
)

region_df = (
    building.groupby("region")
    .agg(
        building_count=("building_id", "count"),
        mlp_accuracy=("mlp_correct", "mean"),
        gcn_accuracy=("gcn_correct", "mean"),
        mlp_mean_entropy=("mlp_entropy", "mean"),
        gcn_mean_entropy=("gcn_entropy", "mean"),
        disagreement_rate=("model_disagreement", "mean"),
        mean_probability_difference=(
            "probability_mean_absolute_difference", "mean"
        ),
    )
    .reset_index()
)

region_df.to_csv(
    OUTPUT_DIR / "region_uncertainty_summary.csv",
    index=False
)


# ============================================================
# 6. FINAL REPORT
# ============================================================

print("\n[6/6] Writing final report...")

report = [
    "=" * 75,
    "SEISMOTWIN: UNCERTAINTY AND PREDICTION RELIABILITY REPORT",
    "=" * 75,
    "",
    f"Aligned buildings: {len(building):,}",
    "Models: MLP and GCN",
    "Validation: existing spatial-block held-out predictions",
    "Original labels: unchanged numeric levels 1, 2, 3, 4",
    "",
    "OVERALL MODEL METRICS",
    "-" * 75,
    metrics_df.to_string(index=False),
    "",
    "REGION SUMMARY",
    "-" * 75,
    region_df.to_string(index=False),
    "",
    "UNCERTAINTY SHORTLIST",
    "-" * 75,
    f"Top 10% buildings: {shortlist_n:,}",
    (
        "Shortlist is based on predictive entropy and model "
        "disagreement, not predicted damage severity."
    ),
    "",
    "INTERPRETATION LIMITATIONS",
    "-" * 75,
    "1. Predictive entropy measures uncertainty in class probabilities.",
    "2. Model disagreement is a limited two-model disagreement measure.",
    "3. Neither score is proof that a building is damaged.",
    "4. ECE and Brier scores are descriptive on held-out predictions.",
    "5. Calibration has not been corrected or independently validated.",
    "6. The shortlist is a research inspection-priority candidate list,",
    "   not an operational emergency inspection recommendation.",
    "7. The target remains source-derived numeric damage levels.",
    "",
    "NO MODEL TRAINING OR SOURCE DATA MODIFICATION PERFORMED.",
]

report_path = OUTPUT_DIR / "uncertainty_audit_report.txt"
report_path.write_text("\n".join(report), encoding="utf-8")

summary = {
    "aligned_buildings": int(len(building)),
    "mlp_gcn_disagreement_count": int(
        building["model_disagreement"].sum()
    ),
    "mlp_gcn_disagreement_rate": float(
        building["model_disagreement"].mean()
    ),
    "top_10_percent_shortlist_count": int(shortlist_n),
    "mapping": "Original numeric levels 1-4; no semantic remapping",
    "models_retrained": False,
    "original_predictions_modified": False,
}

(OUTPUT_DIR / "audit_summary.json").write_text(
    json.dumps(summary, indent=2),
    encoding="utf-8"
)

print("\n" + "=" * 75)
print("UNCERTAINTY AUDIT COMPLETED")
print("=" * 75)

print("\nOverall metrics:")
print(metrics_df.to_string(index=False))

print("\nRegion summary:")
print(region_df.to_string(index=False))

print("\nMLP-GCN disagreement:")
print(
    f"{summary['mlp_gcn_disagreement_count']:,} buildings "
    f"({summary['mlp_gcn_disagreement_rate']:.2%})"
)

print("\nTop 10% uncertainty shortlist:")
print(f"{shortlist_n:,} buildings")

print(f"\nOutputs: {OUTPUT_DIR}")
