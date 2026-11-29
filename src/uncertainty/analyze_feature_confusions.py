
from pathlib import Path

import numpy as np
import pandas as pd


# ============================================================
# PATHS AND CONFIGURATION
# ============================================================

ROOT = Path(__file__).resolve().parents[2]

INPUT_DIR = ROOT / "experiments" / "regional_feature_combinations"
OUTPUT_DIR = INPUT_DIR / "confusion_analysis"

CONFUSION_FILE = INPUT_DIR / "confusion_matrices.csv"

EXPECTED_CLASS_COUNTS = {
    "antakya": 23167,
    "jindires": 6081,
    "nurdagi": 874,
    "ALL_REGIONS": 30122,
}

CLASSES = [1, 2, 3, 4]

FEATURE_SETS_TO_COMPARE = [
    "all_five_features",
    "dem_pgv_lithology",
]


# ============================================================
# HELPER FUNCTIONS
# ============================================================

def calculate_metrics_from_confusion(matrix):
    """
    Calculate classwise precision, recall and F1
    directly from a 4x4 confusion matrix.

    Rows = actual classes
    Columns = predicted classes
    """

    matrix = np.asarray(matrix, dtype=float)

    true_positive = np.diag(matrix)
    actual_support = matrix.sum(axis=1)
    predicted_support = matrix.sum(axis=0)

    precision = np.divide(
        true_positive,
        predicted_support,
        out=np.zeros_like(true_positive),
        where=predicted_support != 0,
    )

    recall = np.divide(
        true_positive,
        actual_support,
        out=np.zeros_like(true_positive),
        where=actual_support != 0,
    )

    f1 = np.divide(
        2 * precision * recall,
        precision + recall,
        out=np.zeros_like(precision),
        where=(precision + recall) != 0,
    )

    return precision, recall, f1, actual_support, predicted_support


def safe_normalize_rows(matrix):
    """Normalize each actual-class row."""

    matrix = np.asarray(matrix, dtype=float)
    row_sums = matrix.sum(axis=1, keepdims=True)

    return np.divide(
        matrix,
        row_sums,
        out=np.zeros_like(matrix),
        where=row_sums != 0,
    )


def safe_normalize_columns(matrix):
    """Normalize each predicted-class column."""

    matrix = np.asarray(matrix, dtype=float)
    column_sums = matrix.sum(axis=0, keepdims=True)

    return np.divide(
        matrix,
        column_sums,
        out=np.zeros_like(matrix),
        where=column_sums != 0,
    )


def matrix_to_long_dataframe(
    matrix,
    region,
    feature_set,
    normalization,
):
    """Convert a 4x4 matrix into a tidy dataframe."""

    rows = []

    for i, actual_class in enumerate(CLASSES):
        for j, predicted_class in enumerate(CLASSES):
            rows.append({
                "region": region,
                "feature_set": feature_set,
                "normalization": normalization,
                "actual_class": actual_class,
                "predicted_class": predicted_class,
                "value": matrix[i, j],
            })

    return rows


# ============================================================
# MAIN ANALYSIS
# ============================================================

def main():

    print("=" * 75)
    print("SEISMOTWIN: AGGREGATED OUT-OF-FOLD CONFUSION ANALYSIS")
    print("=" * 75)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # --------------------------------------------------------
    # 1. LOAD AND VALIDATE INPUT
    # --------------------------------------------------------

    print("\n[1/7] Loading fold-level confusion matrices...")

    if not CONFUSION_FILE.exists():
        raise FileNotFoundError(
            f"Missing input file: {CONFUSION_FILE}"
        )

    df = pd.read_csv(CONFUSION_FILE)

    required_columns = {
        "region",
        "fold",
        "feature_set",
        "actual_class",
        "predicted_class",
        "count",
    }

    missing = required_columns - set(df.columns)

    if missing:
        raise ValueError(
            f"Missing required columns: {sorted(missing)}\n"
            f"Found columns: {list(df.columns)}"
        )

    df["region"] = (
        df["region"]
        .astype(str)
        .str.strip()
    )

    for column in [
        "actual_class",
        "predicted_class",
        "count",
        "fold",
    ]:
        df[column] = pd.to_numeric(
            df[column],
            errors="raise",
        )

    df["actual_class"] = df["actual_class"].astype(int)
    df["predicted_class"] = df["predicted_class"].astype(int)
    df["count"] = df["count"].astype(int)

    if (df["count"] < 0).any():
        raise ValueError("Negative confusion counts detected.")

    if not set(df["actual_class"]).issubset(CLASSES):
        raise ValueError("Unexpected actual class code detected.")

    if not set(df["predicted_class"]).issubset(CLASSES):
        raise ValueError("Unexpected predicted class code detected.")

    print(f"Rows loaded: {len(df):,}")
    print(f"Regions: {sorted(df['region'].unique())}")
    print(f"Feature sets: {sorted(df['feature_set'].unique())}")

    # --------------------------------------------------------
    # 2. AGGREGATE FOLD COUNTS
    # --------------------------------------------------------

    print("\n[2/7] Aggregating confusion counts across folds...")

    aggregate = (
        df.groupby(
            [
                "region",
                "feature_set",
                "actual_class",
                "predicted_class",
            ],
            as_index=False,
        )["count"]
        .sum()
    )

    aggregate.to_csv(
        OUTPUT_DIR / "aggregate_confusion_counts.csv",
        index=False,
    )

    # --------------------------------------------------------
    # 3. BUILD AND VALIDATE MATRICES
    # --------------------------------------------------------

    print("\n[3/7] Building and validating 4x4 matrices...")

    matrix_records = []
    normalized_records = []
    classwise_records = []
    worst_confusion_records = []

    grouped = aggregate.groupby(
        ["region", "feature_set"],
        sort=True,
    )

    validation_count = 0

    for (region, feature_set), group in grouped:

        matrix = np.zeros((4, 4), dtype=np.int64)

        for _, row in group.iterrows():
            actual_index = int(row["actual_class"]) - 1
            predicted_index = int(row["predicted_class"]) - 1

            matrix[actual_index, predicted_index] += int(row["count"])

        total = int(matrix.sum())

        # Check expected sample totals.
        expected_total = EXPECTED_CLASS_COUNTS.get(region)

        if expected_total is not None and total != expected_total:
            raise ValueError(
                f"Sample count mismatch for {region}, {feature_set}: "
                f"expected {expected_total:,}, got {total:,}"
            )

        # Check row-normalized and column-normalized matrices.
        row_normalized = safe_normalize_rows(matrix)
        column_normalized = safe_normalize_columns(matrix)

        precision, recall, f1, support, predicted_support = (
            calculate_metrics_from_confusion(matrix)
        )

        accuracy = float(np.trace(matrix) / total) if total else 0.0

        balanced_accuracy = float(np.mean(recall))

        macro_f1 = float(np.mean(f1))

        weighted_f1 = (
            float(np.average(f1, weights=support))
            if support.sum() > 0
            else 0.0
        )

        matrix_records.append({
            "region": region,
            "feature_set": feature_set,
            "total_samples": total,
            "accuracy": accuracy,
            "balanced_accuracy": balanced_accuracy,
            "macro_f1": macro_f1,
            "weighted_f1": weighted_f1,
            "confusion_matrix": str(matrix.tolist()),
        })

        normalized_records.extend(
            matrix_to_long_dataframe(
                row_normalized,
                region,
                feature_set,
                "row_actual_class",
            )
        )

        normalized_records.extend(
            matrix_to_long_dataframe(
                column_normalized,
                region,
                feature_set,
                "column_predicted_class",
            )
        )

        # Classwise metrics.
        for i, class_code in enumerate(CLASSES):

            classwise_records.append({
                "region": region,
                "feature_set": feature_set,
                "class_code": class_code,
                "support": int(support[i]),
                "predicted_count": int(predicted_support[i]),
                "precision": float(precision[i]),
                "recall": float(recall[i]),
                "f1": float(f1[i]),
            })

            # Most frequent incorrect destination for this class.
            off_diagonal = matrix[i].copy()
            off_diagonal[i] = 0

            worst_index = int(np.argmax(off_diagonal))
            worst_count = int(off_diagonal[worst_index])

            worst_confusion_records.append({
                "region": region,
                "feature_set": feature_set,
                "actual_class": class_code,
                "most_common_wrong_prediction": CLASSES[worst_index],
                "wrong_prediction_count": worst_count,
                "actual_class_support": int(support[i]),
                "wrong_prediction_rate": (
                    float(worst_count / support[i])
                    if support[i] > 0
                    else 0.0
                ),
            })

        validation_count += 1

    # --------------------------------------------------------
    # 4. SAVE RESULTS
    # --------------------------------------------------------

    print("\n[4/7] Saving aggregated results...")

    matrix_summary = pd.DataFrame(matrix_records)
    normalized_df = pd.DataFrame(normalized_records)
    classwise_df = pd.DataFrame(classwise_records)
    worst_df = pd.DataFrame(worst_confusion_records)

    matrix_summary.to_csv(
        OUTPUT_DIR / "aggregate_matrix_summary.csv",
        index=False,
    )

    normalized_df.to_csv(
        OUTPUT_DIR / "normalized_confusion_matrices.csv",
        index=False,
    )

    classwise_df.to_csv(
        OUTPUT_DIR / "aggregate_classwise_metrics.csv",
        index=False,
    )

    worst_df.to_csv(
        OUTPUT_DIR / "most_common_class_confusions.csv",
        index=False,
    )

    # --------------------------------------------------------
    # 5. COMPARE ALL-FIVE AGAINST DEM + PGV + LITHOLOGY
    # --------------------------------------------------------

    print("\n[5/7] Comparing selected feature combinations...")

    selected = matrix_summary[
        matrix_summary["feature_set"].isin(
            FEATURE_SETS_TO_COMPARE
        )
    ].copy()

    comparison = selected.pivot(
        index="region",
        columns="feature_set",
        values=[
            "accuracy",
            "balanced_accuracy",
            "macro_f1",
            "weighted_f1",
        ],
    )

    comparison.columns = [
        f"{metric}_{feature_set}"
        for metric, feature_set in comparison.columns
    ]

    comparison = comparison.reset_index()

    for metric in [
        "accuracy",
        "balanced_accuracy",
        "macro_f1",
        "weighted_f1",
    ]:

        left = f"{metric}_dem_pgv_lithology"
        right = f"{metric}_all_five_features"

        if left in comparison.columns and right in comparison.columns:
            comparison[f"{metric}_delta_lithology_vs_all5"] = (
                comparison[left] - comparison[right]
            )

    comparison.to_csv(
        OUTPUT_DIR / "selected_feature_set_comparison.csv",
        index=False,
    )

    # --------------------------------------------------------
    # 6. VERIFY CLASS SUPPORTS AGAINST ORIGINAL DATASET
    # --------------------------------------------------------

    print("\n[6/7] Checking class supports...")

    support_checks = []

    for region in EXPECTED_CLASS_COUNTS:

        region_rows = classwise_df[
            (classwise_df["region"] == region)
            & (classwise_df["feature_set"] == "all_five_features")
        ]

        if region_rows.empty:
            print(f"WARNING: No all-five results for {region}")
            continue

        observed = int(region_rows["support"].sum())
        expected = EXPECTED_CLASS_COUNTS[region]

        passed = observed == expected

        support_checks.append({
            "region": region,
            "expected_samples": expected,
            "observed_samples": observed,
            "passed": passed,
        })

        if not passed:
            raise ValueError(
                f"Class support validation failed for {region}: "
                f"{observed} != {expected}"
            )

    pd.DataFrame(support_checks).to_csv(
        OUTPUT_DIR / "support_validation.csv",
        index=False,
    )

    # --------------------------------------------------------
    # 7. PRINT SUMMARY
    # --------------------------------------------------------

    print("\n[7/7] Analysis complete.")

    print("\nAGGREGATED OUT-OF-FOLD METRICS")
    print("-" * 75)

    print(
        matrix_summary[
            [
                "region",
                "feature_set",
                "total_samples",
                "accuracy",
                "balanced_accuracy",
                "macro_f1",
                "weighted_f1",
            ]
        ].round(4).to_string(index=False)
    )

    print("\nMOST COMMON WRONG PREDICTION")
    print("-" * 75)

    print(
        worst_df[
            worst_df["feature_set"].isin(
                FEATURE_SETS_TO_COMPARE
            )
        ][
            [
                "region",
                "feature_set",
                "actual_class",
                "most_common_wrong_prediction",
                "wrong_prediction_count",
                "wrong_prediction_rate",
            ]
        ].round(4).to_string(index=False)
    )

    print("\nSELECTED FEATURE SET COMPARISON")
    print("-" * 75)

    print(comparison.round(4).to_string(index=False))

    print("\nVALIDATION")
    print("-" * 75)

    print(f"Validated matrices: {validation_count}")
    print(f"Support checks passed: {len(support_checks)}")

    print("\nOutput directory:")
    print(OUTPUT_DIR)

    print("\nGenerated files:")
    for path in sorted(OUTPUT_DIR.glob("*.csv")):
        print(f"  {path.name}")

    print("\nCONFUSION ANALYSIS: PASSED")


if __name__ == "__main__":
    main()
