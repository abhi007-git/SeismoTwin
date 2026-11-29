
from pathlib import Path
from itertools import combinations

import numpy as np
import pandas as pd


# ============================================================
# CONFIGURATION
# ============================================================

ROOT = Path(__file__).resolve().parents[2]

DATA_FILE = (
    ROOT
    / "data"
    / "processed"
    / "buildings_modeling.parquet"
)

CONFUSION_FILE = (
    ROOT
    / "experiments"
    / "regional_feature_combinations"
    / "confusion_analysis"
    / "aggregate_confusion_counts.csv"
)

OUTPUT_DIR = (
    ROOT
    / "experiments"
    / "regional_feature_distribution_bias"
)

FEATURES = [
    "dem_raw",
    "epicenter_raw",
    "fault_raw",
    "lithology_raw",
    "pgv_raw",
]

CLASSES = [1, 2, 3, 4]

REGIONS = [
    "antakya",
    "jindires",
    "nurdagi",
    "all_regions",
]

INDIVIDUAL_REGIONS = [
    "antakya",
    "jindires",
    "nurdagi",
]

FEATURE_SETS = [
    "all_five_features",
    "dem_pgv_lithology",
]

EXPECTED_COUNTS = {
    "antakya": 23167,
    "jindires": 6081,
    "nurdagi": 874,
    "all_regions": 30122,
}


# ============================================================
# HELPERS
# ============================================================

def normalize_region(value):
    return str(value).strip().lower()


def calculate_quantile(series, q):
    if len(series) == 0:
        return np.nan

    return float(series.quantile(q))


def standardized_mean_difference(a, b):
    """
    Descriptive standardized mean difference.

    This is not a statistical significance test.
    """

    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)

    if len(a) == 0 or len(b) == 0:
        return np.nan

    var_a = np.var(a, ddof=1) if len(a) > 1 else 0.0
    var_b = np.var(b, ddof=1) if len(b) > 1 else 0.0

    pooled_variance = (
        ((len(a) - 1) * var_a + (len(b) - 1) * var_b)
        / max(len(a) + len(b) - 2, 1)
    )

    if pooled_variance <= 0:

        if np.isclose(np.mean(a), np.mean(b)):
            return 0.0

        return np.nan

    return float(
        (np.mean(a) - np.mean(b))
        / np.sqrt(pooled_variance)
    )


def empirical_distribution_overlap(a, b, bins=40):
    """
    Histogram intersection coefficient.

    0 = no histogram overlap
    1 = identical normalized histogram distributions

    Descriptive approximation dependent on binning.
    """

    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)

    if len(a) == 0 or len(b) == 0:
        return np.nan

    combined = np.concatenate([a, b])

    lower = float(np.min(combined))
    upper = float(np.max(combined))

    if np.isclose(lower, upper):
        return 1.0

    edges = np.linspace(lower, upper, bins + 1)

    hist_a, _ = np.histogram(a, bins=edges)
    hist_b, _ = np.histogram(b, bins=edges)

    hist_a = hist_a / max(hist_a.sum(), 1)
    hist_b = hist_b / max(hist_b.sum(), 1)

    return float(
        np.minimum(hist_a, hist_b).sum()
    )


def make_matrix(group):
    """
    Construct a 4x4 confusion matrix.

    Rows    = actual classes
    Columns = predicted classes

    Rejects duplicate class-pair entries and invalid labels.
    """

    required_pairs = {
        (actual, predicted)
        for actual in CLASSES
        for predicted in CLASSES
    }

    observed_pairs = list(
        zip(
            group["actual_class"].astype(int),
            group["predicted_class"].astype(int),
        )
    )

    if len(observed_pairs) != len(set(observed_pairs)):
        raise ValueError(
            "Duplicate actual/predicted class pairs found "
            "in confusion data."
        )

    observed_pair_set = set(observed_pairs)

    missing_pairs = required_pairs - observed_pair_set
    unexpected_pairs = observed_pair_set - required_pairs

    if missing_pairs or unexpected_pairs:
        raise ValueError(
            "Invalid confusion matrix class-pair structure. "
            f"Missing pairs: {sorted(missing_pairs)}. "
            f"Unexpected pairs: {sorted(unexpected_pairs)}."
        )

    matrix = np.zeros(
        (len(CLASSES), len(CLASSES)),
        dtype=np.int64,
    )

    for _, row in group.iterrows():

        actual = int(row["actual_class"])
        predicted = int(row["predicted_class"])
        count = int(row["count"])

        if count < 0:
            raise ValueError("Negative confusion count detected.")

        matrix[
            actual - 1,
            predicted - 1
        ] = count

    return matrix


def get_region_data(buildings, region):
    """
    Return the correct building subset.

    IMPORTANT:
    all_regions means the complete dataset.
    """

    region = normalize_region(region)

    if region == "all_regions":
        return buildings

    return buildings[
        buildings["region"] == region
    ]


def validate_confusion_data(confusion):
    """
    Validate the entire confusion-count dataset before analysis.
    """

    if confusion.empty:
        raise ValueError("Confusion CSV is empty.")

    if not set(confusion["actual_class"].unique()).issubset(CLASSES):
        raise ValueError("Unexpected actual class in confusion CSV.")

    if not set(confusion["predicted_class"].unique()).issubset(CLASSES):
        raise ValueError("Unexpected predicted class in confusion CSV.")

    if (confusion["count"] < 0).any():
        raise ValueError("Negative confusion counts detected.")

    duplicate_columns = [
        "region",
        "feature_set",
        "actual_class",
        "predicted_class",
    ]

    duplicate_mask = confusion.duplicated(
        subset=duplicate_columns,
        keep=False,
    )

    if duplicate_mask.any():
        duplicates = confusion.loc[
            duplicate_mask,
            duplicate_columns,
        ]

        raise ValueError(
            "Duplicate confusion records detected:\n"
            + duplicates.to_string(index=False)
        )

    print("Confusion data structure: PASSED")


# ============================================================
# MAIN
# ============================================================

def main():

    print("=" * 75)
    print(
        "SEISMOTWIN: REGIONAL FEATURE DISTRIBUTION "
        "AND PREDICTION-BIAS AUDIT"
    )
    print("=" * 75)

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    # --------------------------------------------------------
    # 1. LOAD BUILDING DATA
    # --------------------------------------------------------

    print("\n[1/7] Loading building-level modeling dataset...")

    if not DATA_FILE.exists():
        raise FileNotFoundError(DATA_FILE)

    buildings = pd.read_parquet(DATA_FILE)

    required = {
        "building_id",
        "region",
        "damage_lev",
        *FEATURES,
    }

    missing = required - set(buildings.columns)

    if missing:
        raise ValueError(
            f"Missing columns in modeling dataset: {sorted(missing)}"
        )

    buildings["region"] = buildings["region"].map(
        normalize_region
    )

    buildings["damage_lev"] = pd.to_numeric(
        buildings["damage_lev"],
        errors="raise",
    ).astype(int)

    for feature in FEATURES:

        buildings[feature] = pd.to_numeric(
            buildings[feature],
            errors="raise",
        )

    if buildings["building_id"].duplicated().any():
        raise ValueError("Duplicate building_id values found.")

    if buildings[FEATURES].isna().any().any():
        raise ValueError("Missing feature values detected.")

    if buildings["damage_lev"].isna().any():
        raise ValueError("Missing damage labels detected.")

    if not set(
        buildings["damage_lev"].unique()
    ).issubset(CLASSES):

        raise ValueError("Unexpected damage level code detected.")

    if not set(buildings["region"].unique()).issubset(
        INDIVIDUAL_REGIONS
    ):
        raise ValueError("Unexpected region detected in building data.")

    print(f"Buildings loaded: {len(buildings):,}")
    print(f"Regions: {sorted(buildings['region'].unique())}")
    print(f"Features: {FEATURES}")

    # --------------------------------------------------------
    # 2. VALIDATE REGIONAL SAMPLE COUNTS
    # --------------------------------------------------------

    print("\n[2/7] Validating regional sample counts...")

    count_records = []

    for region in INDIVIDUAL_REGIONS:

        observed = int(
            (buildings["region"] == region).sum()
        )

        expected = EXPECTED_COUNTS[region]

        passed = observed == expected

        count_records.append({
            "region": region,
            "expected": expected,
            "observed": observed,
            "passed": passed,
        })

        if not passed:
            raise ValueError(
                f"Building count mismatch for {region}: "
                f"{observed} != {expected}"
            )

    total_observed = len(buildings)
    total_expected = EXPECTED_COUNTS["all_regions"]

    if total_observed != total_expected:
        raise ValueError(
            f"Pooled building count mismatch: "
            f"{total_observed} != {total_expected}"
        )

    count_records.append({
        "region": "all_regions",
        "expected": total_expected,
        "observed": total_observed,
        "passed": True,
    })

    pd.DataFrame(count_records).to_csv(
        OUTPUT_DIR / "data_integrity_checks.csv",
        index=False,
    )

    print("Regional sample counts: PASSED")
    print(f"Total buildings: {len(buildings):,}")

    # --------------------------------------------------------
    # 3. REGIONAL CLASS AND FEATURE SUMMARIES
    # --------------------------------------------------------

    print(
        "\n[3/7] Computing class-conditional feature distributions..."
    )

    summary_records = []
    variability_records = []

    for region in REGIONS:

        regional_data = get_region_data(
            buildings,
            region,
        )

        for class_code in CLASSES:

            class_data = regional_data[
                regional_data["damage_lev"] == class_code
            ]

            for feature in FEATURES:

                values = class_data[feature]

                summary_records.append({
                    "region": region,
                    "class_code": class_code,
                    "feature": feature,
                    "support": len(values),
                    "mean": values.mean(),
                    "std": values.std(),
                    "median": values.median(),
                    "q05": calculate_quantile(values, 0.05),
                    "q25": calculate_quantile(values, 0.25),
                    "q75": calculate_quantile(values, 0.75),
                    "q95": calculate_quantile(values, 0.95),
                    "minimum": values.min(),
                    "maximum": values.max(),
                    "unique_values": values.nunique(),
                })

        for feature in FEATURES:

            values = regional_data[feature]

            variability_records.append({
                "region": region,
                "feature": feature,
                "support": len(values),
                "mean": values.mean(),
                "std": values.std(),
                "median": values.median(),
                "minimum": values.min(),
                "maximum": values.max(),
                "unique_values": values.nunique(),
                "coefficient_of_variation": (
                    values.std() / abs(values.mean())
                    if not np.isclose(values.mean(), 0)
                    else np.nan
                ),
            })

    feature_summary = pd.DataFrame(summary_records)

    variability = pd.DataFrame(variability_records)

    feature_summary.to_csv(
        OUTPUT_DIR / "regional_class_feature_summary.csv",
        index=False,
    )

    variability.to_csv(
        OUTPUT_DIR / "regional_feature_variability.csv",
        index=False,
    )

    # --------------------------------------------------------
    # 4. PAIRWISE CLASS SEPARABILITY
    # --------------------------------------------------------

    print(
        "\n[4/7] Computing descriptive pairwise class separability..."
    )

    pairwise_records = []

    for region in REGIONS:

        regional_data = get_region_data(
            buildings,
            region,
        )

        for feature in FEATURES:

            for class_a, class_b in combinations(CLASSES, 2):

                a = regional_data.loc[
                    regional_data["damage_lev"] == class_a,
                    feature,
                ].dropna()

                b = regional_data.loc[
                    regional_data["damage_lev"] == class_b,
                    feature,
                ].dropna()

                pairwise_records.append({
                    "region": region,
                    "feature": feature,
                    "class_a": class_a,
                    "class_b": class_b,
                    "support_a": len(a),
                    "support_b": len(b),
                    "mean_a": a.mean(),
                    "mean_b": b.mean(),
                    "median_a": a.median(),
                    "median_b": b.median(),
                    "standardized_mean_difference": (
                        standardized_mean_difference(a, b)
                    ),
                    "histogram_overlap": (
                        empirical_distribution_overlap(a, b)
                    ),
                })

    pairwise = pd.DataFrame(pairwise_records)

    pairwise.to_csv(
        OUTPUT_DIR / "regional_pairwise_feature_separability.csv",
        index=False,
    )

    # --------------------------------------------------------
    # 5. LOAD AND VALIDATE CONFUSION COUNTS
    # --------------------------------------------------------

    print(
        "\n[5/7] Loading aggregate out-of-fold predictions..."
    )

    if not CONFUSION_FILE.exists():
        raise FileNotFoundError(
            f"Missing confusion file: {CONFUSION_FILE}"
        )

    confusion = pd.read_csv(CONFUSION_FILE)

    required_confusion_columns = {
        "region",
        "feature_set",
        "actual_class",
        "predicted_class",
        "count",
    }

    missing = (
        required_confusion_columns
        - set(confusion.columns)
    )

    if missing:
        raise ValueError(
            f"Missing confusion columns: {sorted(missing)}"
        )

    confusion["region"] = confusion["region"].map(
        normalize_region
    )

    confusion["feature_set"] = (
        confusion["feature_set"]
        .astype(str)
        .str.strip()
    )

    for column in [
        "actual_class",
        "predicted_class",
        "count",
    ]:

        confusion[column] = pd.to_numeric(
            confusion[column],
            errors="raise",
        ).astype(int)

    validate_confusion_data(confusion)

    # --------------------------------------------------------
    # 6. ACTUAL VS PREDICTED DISTRIBUTION
    # --------------------------------------------------------

    print("\n[6/7] Measuring regional prediction bias...")

    distribution_records = []
    bias_records = []
    support_validation_records = []

    for region in REGIONS:

        # FIX:
        # all_regions returns the complete 30,122-building dataset.
        regional_data = get_region_data(
            buildings,
            region,
        )

        actual_counts = (
            regional_data["damage_lev"]
            .value_counts()
            .reindex(CLASSES, fill_value=0)
        )

        total_actual = int(actual_counts.sum())

        if total_actual != EXPECTED_COUNTS[region]:
            raise ValueError(
                f"Actual support total mismatch for {region}: "
                f"{total_actual} != {EXPECTED_COUNTS[region]}"
            )

        for feature_set in FEATURE_SETS:

            selected = confusion[
                (confusion["region"] == region)
                & (confusion["feature_set"] == feature_set)
            ]

            if selected.empty:
                raise ValueError(
                    f"No confusion results for {region}, {feature_set}"
                )

            matrix = make_matrix(selected)

            matrix_total = int(matrix.sum())

            expected_total = EXPECTED_COUNTS[region]

            if matrix_total != expected_total:
                raise ValueError(
                    f"Confusion total mismatch for {region}, "
                    f"{feature_set}: {matrix_total} != {expected_total}"
                )

            matrix_actual = matrix.sum(axis=1)
            predicted_counts = matrix.sum(axis=0)

            expected_actual = actual_counts.to_numpy(
                dtype=np.int64
            )

            if not np.array_equal(
                matrix_actual,
                expected_actual,
            ):

                differences = []

                for index, class_code in enumerate(CLASSES):

                    differences.append({
                        "class": class_code,
                        "dataset_support": int(
                            expected_actual[index]
                        ),
                        "confusion_support": int(
                            matrix_actual[index]
                        ),
                        "difference": int(
                            matrix_actual[index]
                            - expected_actual[index]
                        ),
                    })

                raise ValueError(
                    "Actual class supports disagree for "
                    f"{region}, {feature_set}.\n"
                    + pd.DataFrame(differences).to_string(index=False)
                )

            support_validation_records.append({
                "region": region,
                "feature_set": feature_set,
                "dataset_total": total_actual,
                "confusion_total": matrix_total,
                "class_support_match": True,
                "total_match": True,
            })

            predicted_total = int(
                predicted_counts.sum()
            )

            for class_code in CLASSES:

                index = class_code - 1

                actual_n = int(
                    actual_counts.loc[class_code]
                )

                predicted_n = int(
                    predicted_counts[index]
                )

                actual_share = (
                    actual_n / total_actual
                    if total_actual
                    else 0.0
                )

                predicted_share = (
                    predicted_n / predicted_total
                    if predicted_total
                    else 0.0
                )

                count_bias = predicted_n - actual_n

                share_bias = (
                    predicted_share - actual_share
                )

                distribution_records.append({
                    "region": region,
                    "feature_set": feature_set,
                    "class_code": class_code,
                    "actual_count": actual_n,
                    "predicted_count": predicted_n,
                    "actual_share": actual_share,
                    "predicted_share": predicted_share,
                    "count_bias": count_bias,
                    "share_bias": share_bias,
                })

                bias_records.append({
                    "region": region,
                    "feature_set": feature_set,
                    "class_code": class_code,
                    "actual_count": actual_n,
                    "predicted_count": predicted_n,
                    "over_under_prediction": (
                        "overpredicted"
                        if count_bias > 0
                        else "underpredicted"
                        if count_bias < 0
                        else "balanced"
                    ),
                    "count_bias": count_bias,
                    "percentage_point_bias": (
                        share_bias * 100
                    ),
                })

    distribution_df = pd.DataFrame(
        distribution_records
    )

    bias_df = pd.DataFrame(
        bias_records
    )

    support_validation_df = pd.DataFrame(
        support_validation_records
    )

    distribution_df.to_csv(
        OUTPUT_DIR
        / "regional_actual_vs_predicted_distribution.csv",
        index=False,
    )

    bias_df.to_csv(
        OUTPUT_DIR
        / "regional_prediction_bias.csv",
        index=False,
    )

    support_validation_df.to_csv(
        OUTPUT_DIR
        / "confusion_support_validation.csv",
        index=False,
    )

    # --------------------------------------------------------
    # 7. REPORT AND VALIDATION
    # --------------------------------------------------------

    print("\n[7/7] Saving audit summary...")

    report_path = (
        OUTPUT_DIR / "audit_summary.txt"
    )

    with open(
        report_path,
        "w",
        encoding="utf-8",
    ) as report:

        report.write(
            "SEISMOTWIN: REGIONAL FEATURE DISTRIBUTION "
            "AND PREDICTION-BIAS AUDIT\n"
        )

        report.write("=" * 75 + "\n\n")

        report.write("DATASET\n")
        report.write(
            f"Buildings: {len(buildings):,}\n"
        )

        report.write(
            f"Features: {FEATURES}\n\n"
        )

        report.write(
            "REGIONAL FEATURE DISTRIBUTIONS\n"
        )

        for region in REGIONS:

            report.write(
                f"\nREGION: {region}\n"
            )

            subset = feature_summary[
                feature_summary["region"] == region
            ]

            report.write(
                subset[
                    [
                        "class_code",
                        "feature",
                        "support",
                        "mean",
                        "median",
                        "std",
                        "q25",
                        "q75",
                    ]
                ].round(4).to_string(index=False)
            )

            report.write("\n")

        report.write(
            "\n\nREGIONAL PREDICTION BIAS\n"
        )

        report.write(
            bias_df[
                [
                    "region",
                    "feature_set",
                    "class_code",
                    "actual_count",
                    "predicted_count",
                    "over_under_prediction",
                    "count_bias",
                    "percentage_point_bias",
                ]
            ].round(4).to_string(index=False)
        )

        report.write("\n")

        report.write(
            "\n\nCONFUSION SUPPORT VALIDATION\n"
        )

        report.write(
            support_validation_df.to_string(
                index=False
            )
        )

        report.write("\n")

    # --------------------------------------------------------
    # CONSOLE OUTPUT
    # --------------------------------------------------------

    print("\nFEATURE DISTRIBUTION SUMMARY")
    print("-" * 75)

    print(
        feature_summary[
            (
                feature_summary["region"]
                != "all_regions"
            )
            & (
                feature_summary["feature"].isin(
                    ["dem_raw", "pgv_raw"]
                )
            )
        ][
            [
                "region",
                "class_code",
                "feature",
                "support",
                "mean",
                "median",
                "std",
                "q25",
                "q75",
            ]
        ].round(3).to_string(index=False)
    )

    print("\nPAIRWISE FEATURE SEPARABILITY")
    print("-" * 75)

    print(
        pairwise[
            (
                pairwise["region"]
                != "all_regions"
            )
            & (
                pairwise["feature"].isin(
                    ["dem_raw", "pgv_raw"]
                )
            )
        ][
            [
                "region",
                "feature",
                "class_a",
                "class_b",
                "standardized_mean_difference",
                "histogram_overlap",
            ]
        ].round(4).to_string(index=False)
    )

    print("\nREGIONAL PREDICTION BIAS")
    print("-" * 75)

    print(
        bias_df[
            bias_df["feature_set"]
            == "all_five_features"
        ][
            [
                "region",
                "class_code",
                "actual_count",
                "predicted_count",
                "over_under_prediction",
                "count_bias",
                "percentage_point_bias",
            ]
        ].round(3).to_string(index=False)
    )

    print("\nCONFUSION SUPPORT VALIDATION")
    print("-" * 75)

    print(
        support_validation_df.to_string(
            index=False
        )
    )

    print("\nVALIDATION")
    print("-" * 75)

    print(
        f"Building count: {len(buildings):,}"
    )

    print(
        f"Regional integrity checks: {len(count_records)}"
    )

    print(
        f"Pairwise comparisons: {len(pairwise):,}"
    )

    print(
        f"Prediction bias records: {len(bias_df):,}"
    )

    print(
        "Actual class support alignment: PASSED"
    )

    print(
        "Confusion matrix totals: PASSED"
    )

    print(
        "Confusion support validation: PASSED"
    )

    print("\nOUTPUT DIRECTORY")
    print(OUTPUT_DIR)

    print("\nGenerated files:")

    for path in sorted(OUTPUT_DIR.iterdir()):

        if path.is_file():
            print(f"  {path.name}")

    print(
        "\nREGIONAL FEATURE DISTRIBUTION "
        "AND BIAS AUDIT: PASSED"
    )


if __name__ == "__main__":
    main()
