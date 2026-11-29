
from pathlib import Path
import json
import warnings

import numpy as np
import pandas as pd

from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    confusion_matrix,
    f1_score,
)


# ============================================================
# 1. CONFIGURATION
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_PATH = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "buildings_modeling.parquet"
)

FOLD_PATH = (
    PROJECT_ROOT
    / "experiments"
    / "spatial_mlp_50m"
    / "mlp_predictions_with_ids.csv"
)

OUTPUT_DIR = (
    PROJECT_ROOT
    / "experiments"
    / "spatial_feature_ablation"
)

EXPECTED_BUILDINGS = 30122
EXPECTED_FOLDS = [1, 2, 3, 4, 5]
EXPECTED_REGIONS = ["antakya", "jindires", "nurdagi"]
CLASSES = [1, 2, 3, 4]

RANDOM_STATE = 42

RF_PARAMETERS = {
    "n_estimators": 200,
    "max_features": "sqrt",
    "class_weight": "balanced_subsample",
    "random_state": RANDOM_STATE,
    "n_jobs": -1,
}

FEATURE_SETS = {
    "all_five": [
        "dem_raw",
        "epicenter_raw",
        "fault_raw",
        "lithology_raw",
        "pgv_raw",
    ],
    "dem_pgv": [
        "dem_raw",
        "pgv_raw",
    ],
    "dem_only": [
        "dem_raw",
    ],
    "pgv_only": [
        "pgv_raw",
    ],
    "all_except_pgv": [
        "dem_raw",
        "epicenter_raw",
        "fault_raw",
        "lithology_raw",
    ],
    "all_except_dem": [
        "epicenter_raw",
        "fault_raw",
        "lithology_raw",
        "pgv_raw",
    ],
}

MODEL_SCOPES = ["pooled", "within_region"]

METRIC_COLUMNS = [
    "accuracy",
    "balanced_accuracy",
    "macro_f1",
    "weighted_f1",
]


# ============================================================
# 2. GENERAL HELPERS
# ============================================================

def normalize_region(series):
    return (
        series.astype(str)
        .str.strip()
        .str.lower()
    )


def calculate_metrics(y_true, y_pred):
    return {
        "accuracy": float(
            accuracy_score(y_true, y_pred)
        ),
        "balanced_accuracy": float(
            balanced_accuracy_score(y_true, y_pred)
        ),
        "macro_f1": float(
            f1_score(
                y_true,
                y_pred,
                labels=CLASSES,
                average="macro",
                zero_division=0,
            )
        ),
        "weighted_f1": float(
            f1_score(
                y_true,
                y_pred,
                labels=CLASSES,
                average="weighted",
                zero_division=0,
            )
        ),
    }


def create_model():
    return RandomForestClassifier(**RF_PARAMETERS)


def print_section(message):
    print()
    print("=" * 78)
    print(message)
    print("=" * 78)


# ============================================================
# 3. LOAD AND VALIDATE INPUT DATA
# ============================================================

def load_and_validate_data():
    print_section("LOADING MODELING DATA AND SPATIAL FOLDS")

    if not DATA_PATH.exists():
        raise FileNotFoundError(
            f"Modeling dataset not found: {DATA_PATH}"
        )

    if not FOLD_PATH.exists():
        raise FileNotFoundError(
            f"Spatial fold prediction file not found: {FOLD_PATH}"
        )

    data = pd.read_parquet(DATA_PATH)
    fold_data = pd.read_csv(FOLD_PATH)

    required_data_columns = {
        "building_id",
        "region",
        "damage_lev",
        *FEATURE_SETS["all_five"],
    }

    required_fold_columns = {
        "building_id",
        "region",
        "fold",
        "actual",
    }

    missing_data = required_data_columns - set(data.columns)
    missing_fold = required_fold_columns - set(fold_data.columns)

    if missing_data:
        raise ValueError(
            f"Modeling dataset is missing columns: {sorted(missing_data)}"
        )

    if missing_fold:
        raise ValueError(
            f"Fold file is missing columns: {sorted(missing_fold)}"
        )

    if len(data) != EXPECTED_BUILDINGS:
        raise ValueError(
            f"Expected {EXPECTED_BUILDINGS:,} buildings; "
            f"found {len(data):,}"
        )

    if data["building_id"].duplicated().any():
        raise ValueError(
            "Duplicate building_id values in modeling dataset"
        )

    if fold_data["building_id"].duplicated().any():
        raise ValueError(
            "Duplicate building_id values in spatial fold file"
        )

    data = data.copy()
    fold_data = fold_data.copy()

    data["region_key"] = normalize_region(data["region"])
    fold_data["fold_region_key"] = normalize_region(
        fold_data["region"]
    )

    fold_data["fold"] = pd.to_numeric(
        fold_data["fold"],
        errors="raise",
    ).astype(int)

    fold_data["actual"] = pd.to_numeric(
        fold_data["actual"],
        errors="raise",
    ).astype(int)

    data["damage_lev"] = pd.to_numeric(
        data["damage_lev"],
        errors="raise",
    ).astype(int)

    if set(fold_data["fold"].unique()) != set(EXPECTED_FOLDS):
        raise ValueError(
            f"Expected folds {EXPECTED_FOLDS}; "
            f"found {sorted(fold_data['fold'].unique())}"
        )

    if set(data["building_id"]) != set(fold_data["building_id"]):
        raise ValueError(
            "Building IDs do not match between modeling data and folds"
        )

    fold_columns = [
        "building_id",
        "fold_region_key",
        "fold",
        "actual",
    ]

    data = data.merge(
        fold_data[fold_columns],
        on="building_id",
        how="left",
        validate="one_to_one",
    )

    if data["fold"].isna().any():
        raise ValueError(
            "Some buildings have no spatial fold assignment"
        )

    if not (
        data["region_key"].to_numpy()
        == data["fold_region_key"].to_numpy()
    ).all():
        raise ValueError(
            "Region mismatch between modeling dataset and spatial folds"
        )

    if not (
        data["damage_lev"].to_numpy()
        == data["actual"].to_numpy()
    ).all():
        raise ValueError(
            "Damage labels do not match between dataset and fold file"
        )

    if set(data["region_key"].unique()) != set(EXPECTED_REGIONS):
        raise ValueError(
            "Unexpected region set: "
            f"{sorted(data['region_key'].unique())}"
        )

    if not set(data["damage_lev"].unique()).issubset(set(CLASSES)):
        raise ValueError(
            "Unexpected damage_lev values detected"
        )

    for feature in FEATURE_SETS["all_five"]:
        data[feature] = pd.to_numeric(
            data[feature],
            errors="raise",
        )

        if not np.isfinite(data[feature].to_numpy()).all():
            raise ValueError(
                f"Feature {feature} contains missing or non-finite values"
            )

    print(f"Buildings validated: {len(data):,}")
    print(f"Regions: {sorted(data['region_key'].unique())}")
    print(f"Spatial folds: {sorted(data['fold'].unique())}")
    print("ID, region, label and fold alignment: PASSED")

    return data


# ============================================================
# 4. APPEND PREDICTIONS
# ============================================================

def append_predictions(
    prediction_records,
    test_data,
    y_pred,
    feature_set,
    model_scope,
):
    if len(test_data) != len(y_pred):
        raise ValueError(
            "Prediction count does not match test-set size"
        )

    for row, prediction in zip(
        test_data.itertuples(index=False),
        y_pred,
    ):
        prediction_records.append({
            "feature_set": feature_set,
            "model_scope": model_scope,
            "building_id": row.building_id,
            "region": row.region_key,
            "fold": int(row.fold),
            "actual": int(row.damage_lev),
            "predicted": int(prediction),
        })


# ============================================================
# 5. APPEND FOLD METRICS
# ============================================================

def append_fold_metrics(
    fold_metric_records,
    predictions,
    feature_set,
    model_scope,
    fold,
):
    groups = [
        ("all_regions", predictions),
    ]

    if model_scope == "pooled":
        for region in EXPECTED_REGIONS:
            region_predictions = predictions[
                predictions["region"] == region
            ]

            groups.append(
                (region, region_predictions)
            )

    else:
        if predictions["region"].nunique() != 1:
            raise ValueError(
                "Within-region evaluation contains multiple regions"
            )

        region = predictions["region"].iloc[0]

        groups = [
            (region, predictions),
        ]

    for region_name, subset in groups:
        if subset.empty:
            continue

        metrics = calculate_metrics(
            subset["actual"],
            subset["predicted"],
        )

        record = {
            "feature_set": feature_set,
            "model_scope": model_scope,
            "region": region_name,
            "fold": int(fold),
            "support": int(len(subset)),
        }

        record.update(metrics)

        fold_metric_records.append(record)


# ============================================================
# 6. RUN POOLED MODEL
# ============================================================

def evaluate_pooled_model(
    data,
    feature_set_name,
    features,
    prediction_records,
    fold_metric_records,
):
    for fold in EXPECTED_FOLDS:
        train_data = data[
            data["fold"] != fold
        ]

        test_data = data[
            data["fold"] == fold
        ]

        if train_data.empty or test_data.empty:
            raise ValueError(
                f"Empty training or testing data for fold {fold}"
            )

        model = create_model()

        model.fit(
            train_data[features],
            train_data["damage_lev"],
        )

        y_pred = model.predict(
            test_data[features]
        )

        append_predictions(
            prediction_records,
            test_data,
            y_pred,
            feature_set_name,
            "pooled",
        )

        fold_predictions = pd.DataFrame({
            "region": test_data["region_key"].to_numpy(),
            "actual": test_data["damage_lev"].to_numpy(),
            "predicted": y_pred,
        })

        append_fold_metrics(
            fold_metric_records,
            fold_predictions,
            feature_set_name,
            "pooled",
            fold,
        )


# ============================================================
# 7. RUN WITHIN-REGION MODELS
# ============================================================

def evaluate_within_region_models(
    data,
    feature_set_name,
    features,
    prediction_records,
    fold_metric_records,
):
    for region in EXPECTED_REGIONS:
        region_data = data[
            data["region_key"] == region
        ].copy()

        for fold in EXPECTED_FOLDS:
            train_data = region_data[
                region_data["fold"] != fold
            ]

            test_data = region_data[
                region_data["fold"] == fold
            ]

            if train_data.empty or test_data.empty:
                raise ValueError(
                    f"Empty within-region data: "
                    f"region={region}, fold={fold}"
                )

            model = create_model()

            model.fit(
                train_data[features],
                train_data["damage_lev"],
            )

            y_pred = model.predict(
                test_data[features]
            )

            append_predictions(
                prediction_records,
                test_data,
                y_pred,
                feature_set_name,
                "within_region",
            )

            fold_predictions = pd.DataFrame({
                "region": test_data["region_key"].to_numpy(),
                "actual": test_data["damage_lev"].to_numpy(),
                "predicted": y_pred,
            })

            append_fold_metrics(
                fold_metric_records,
                fold_predictions,
                feature_set_name,
                "within_region",
                fold,
            )


# ============================================================
# 8. PREDICTION INTEGRITY CHECKS
# ============================================================

def validate_predictions(predictions):
    print_section("PREDICTION INTEGRITY CHECKS")

    expected_configurations = (
        len(FEATURE_SETS) * len(MODEL_SCOPES)
    )

    expected_rows = (
        EXPECTED_BUILDINGS * expected_configurations
    )

    if len(predictions) != expected_rows:
        raise ValueError(
            f"Expected {expected_rows:,} prediction rows; "
            f"found {len(predictions):,}"
        )

    duplicate_mask = predictions.duplicated(
        subset=[
            "feature_set",
            "model_scope",
            "building_id",
        ]
    )

    if duplicate_mask.any():
        raise ValueError(
            "Duplicate building predictions found"
        )

    for feature_set in FEATURE_SETS:
        for scope in MODEL_SCOPES:
            subset = predictions[
                (predictions["feature_set"] == feature_set)
                & (predictions["model_scope"] == scope)
            ]

            if len(subset) != EXPECTED_BUILDINGS:
                raise ValueError(
                    f"Incorrect prediction count for "
                    f"{feature_set}/{scope}"
                )

            if subset["building_id"].nunique() != EXPECTED_BUILDINGS:
                raise ValueError(
                    f"Building coverage failure for "
                    f"{feature_set}/{scope}"
                )

            if set(subset["fold"].unique()) != set(EXPECTED_FOLDS):
                raise ValueError(
                    f"Fold coverage failure for "
                    f"{feature_set}/{scope}"
                )

    if not predictions["predicted"].isin(CLASSES).all():
        raise ValueError(
            "Predictions contain unexpected class values"
        )

    print(f"Prediction rows: {len(predictions):,}")
    print("All feature sets cover all buildings exactly once.")
    print("Prediction integrity checks: PASSED")


# ============================================================
# 9. AGGREGATE OUT-OF-FOLD METRICS
# ============================================================

def build_aggregate_oof_metrics(predictions):
    records = []

    for feature_set in FEATURE_SETS:
        for scope in MODEL_SCOPES:
            subset = predictions[
                (predictions["feature_set"] == feature_set)
                & (predictions["model_scope"] == scope)
            ]

            groups = [
                ("all_regions", subset),
            ]

            for region in EXPECTED_REGIONS:
                groups.append((
                    region,
                    subset[subset["region"] == region],
                ))

            for region_name, group in groups:
                if group.empty:
                    continue

                metrics = calculate_metrics(
                    group["actual"],
                    group["predicted"],
                )

                record = {
                    "feature_set": feature_set,
                    "model_scope": scope,
                    "region": region_name,
                    "support": int(len(group)),
                }

                record.update(metrics)

                records.append(record)

    return pd.DataFrame(records)


# ============================================================
# 10. CONFUSION MATRICES
# ============================================================

def build_confusion_matrices(predictions):
    records = []

    for (feature_set, scope), subset in predictions.groupby(
        ["feature_set", "model_scope"]
    ):
        groups = [
            ("all_regions", subset),
        ]

        for region in EXPECTED_REGIONS:
            groups.append((
                region,
                subset[subset["region"] == region],
            ))

        for region_name, group in groups:
            if group.empty:
                continue

            matrix = confusion_matrix(
                group["actual"],
                group["predicted"],
                labels=CLASSES,
            )

            for actual_index, actual_class in enumerate(CLASSES):
                for predicted_index, predicted_class in enumerate(CLASSES):
                    records.append({
                        "feature_set": feature_set,
                        "model_scope": scope,
                        "region": region_name,
                        "actual": actual_class,
                        "predicted": predicted_class,
                        "count": int(
                            matrix[actual_index, predicted_index]
                        ),
                    })

    return pd.DataFrame(records)


# ============================================================
# 11. PAIRED FOLD COMPARISONS
# ============================================================

def build_paired_comparisons(fold_metrics):
    print_section("BUILDING PAIRED FOLD COMPARISONS")

    baseline = fold_metrics[
        fold_metrics["feature_set"] == "all_five"
    ].copy()

    alternatives = fold_metrics[
        fold_metrics["feature_set"] != "all_five"
    ].copy()

    join_keys = [
        "model_scope",
        "region",
        "fold",
    ]

    if baseline.duplicated(join_keys).any():
        raise ValueError(
            "Baseline fold metrics are not unique by scope, region and fold"
        )

    if alternatives.duplicated(
        ["feature_set"] + join_keys
    ).any():
        raise ValueError(
            "Alternative fold metrics contain duplicate comparison keys"
        )

    baseline_columns = join_keys + METRIC_COLUMNS

    baseline = baseline[baseline_columns].rename(
        columns={
            metric: f"{metric}_all_five"
            for metric in METRIC_COLUMNS
        }
    )

    merged = alternatives.merge(
        baseline,
        on=join_keys,
        how="left",
        validate="many_to_one",
        indicator=True,
    )

    if not (merged["_merge"] == "both").all():
        missing = merged[
            merged["_merge"] != "both"
        ][join_keys + ["feature_set"]]

        raise ValueError(
            "Some alternative folds have no matching all_five baseline:\n"
            f"{missing.head(20).to_string(index=False)}"
        )

    merged = merged.drop(columns=["_merge"])

    # Keep the alternative feature-set name explicit.
    # This avoids feature_set_x / feature_set_y merge collisions.
    merged = merged.rename(
        columns={
            "feature_set": "alternative_feature_set"
        }
    )

    records = []

    for row in merged.to_dict(orient="records"):
        for metric in METRIC_COLUMNS:
            alternative_value = float(row[metric])
            baseline_value = float(
                row[f"{metric}_all_five"]
            )

            records.append({
                "feature_set": row["alternative_feature_set"],
                "baseline_feature_set": "all_five",
                "model_scope": row["model_scope"],
                "region": row["region"],
                "fold": int(row["fold"]),
                "metric": metric,
                "alternative_value": alternative_value,
                "baseline_value": baseline_value,
                "difference_alternative_minus_baseline": (
                    alternative_value - baseline_value
                ),
            })

    paired_df = pd.DataFrame(records)

    summary_records = []

    grouping_columns = [
        "feature_set",
        "baseline_feature_set",
        "model_scope",
        "region",
        "metric",
    ]

    for keys, group in paired_df.groupby(
        grouping_columns,
        sort=True,
    ):
        differences = group[
            "difference_alternative_minus_baseline"
        ].to_numpy(dtype=float)

        summary_records.append({
            "feature_set": keys[0],
            "baseline_feature_set": keys[1],
            "model_scope": keys[2],
            "region": keys[3],
            "metric": keys[4],
            "paired_folds": int(len(differences)),
            "mean_difference": float(np.mean(differences)),
            "std_difference": (
                float(np.std(differences, ddof=1))
                if len(differences) > 1
                else 0.0
            ),
            "positive_fold_count": int(
                np.sum(differences > 0)
            ),
            "negative_fold_count": int(
                np.sum(differences < 0)
            ),
            "tied_fold_count": int(
                np.sum(differences == 0)
            ),
        })

    paired_summary_df = pd.DataFrame(summary_records)

    print(f"Paired comparison rows: {len(paired_df):,}")
    print(
        "Paired comparison groups: "
        f"{len(paired_summary_df):,}"
    )
    print("Paired comparison construction: PASSED")

    return paired_df, paired_summary_df


# ============================================================
# 12. SAVE EXPERIMENT CONFIGURATION
# ============================================================

def save_config():
    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    config = {
        "project": "SeismoTwin",
        "experiment": "spatial_feature_ablation",
        "model": "RandomForestClassifier",
        "model_parameters": RF_PARAMETERS,
        "random_state": RANDOM_STATE,
        "expected_buildings": EXPECTED_BUILDINGS,
        "spatial_folds": EXPECTED_FOLDS,
        "regions": EXPECTED_REGIONS,
        "classes": CLASSES,
        "feature_sets": FEATURE_SETS,
        "model_scopes": MODEL_SCOPES,
        "inputs": {
            "modeling_data": str(DATA_PATH),
            "spatial_folds": str(FOLD_PATH),
        },
        "outputs": {
            "oof_predictions": "feature_ablation_oof_predictions.csv",
            "fold_metrics": "feature_ablation_fold_metrics.csv",
            "aggregate_metrics": "feature_ablation_summary.csv",
            "confusion_matrices": "feature_ablation_confusion_matrices.csv",
            "paired_differences": "feature_ablation_paired_fold_differences.csv",
            "paired_summary": "feature_ablation_paired_summary.csv",
        },
        "methodological_notes": [
            "All feature sets use the same existing spatial folds.",
            "Each building receives one out-of-fold prediction per configuration.",
            "Pooled models train across all regions.",
            "Within-region models train and test separately within each region.",
            "Aggregate metrics are calculated from concatenated out-of-fold predictions.",
            "Fold comparisons are descriptive paired comparisons, not independent significance tests.",
            "The four numeric damage labels are treated as nominal classes.",
            "No semantic interpretation of damage_lev values is assumed.",
        ],
    }

    config_path = OUTPUT_DIR / "feature_ablation_config.json"

    with open(config_path, "w", encoding="utf-8") as file:
        json.dump(
            config,
            file,
            indent=4,
        )

    return config_path


# ============================================================
# 13. MAIN EXPERIMENT
# ============================================================

def main():
    print_section(
        "SEISMOTWIN SPATIAL FEATURE-ABLATION EXPERIMENT"
    )

    warnings.filterwarnings(
        "ignore",
        category=UserWarning,
    )

    data = load_and_validate_data()

    prediction_records = []
    fold_metric_records = []

    total_configurations = (
        len(FEATURE_SETS) * len(MODEL_SCOPES)
    )

    configuration_number = 0

    for feature_set_name, features in FEATURE_SETS.items():
        for scope in MODEL_SCOPES:
            configuration_number += 1

            print()
            print(
                f"[{configuration_number}/{total_configurations}] "
                f"Feature set: {feature_set_name} | "
                f"Scope: {scope}"
            )

            print(f"Features: {features}")

            if scope == "pooled":
                evaluate_pooled_model(
                    data,
                    feature_set_name,
                    features,
                    prediction_records,
                    fold_metric_records,
                )

            elif scope == "within_region":
                evaluate_within_region_models(
                    data,
                    feature_set_name,
                    features,
                    prediction_records,
                    fold_metric_records,
                )

            print("Completed.")

    predictions_df = pd.DataFrame(
        prediction_records
    )

    fold_metrics_df = pd.DataFrame(
        fold_metric_records
    )

    validate_predictions(predictions_df)

    aggregate_metrics_df = build_aggregate_oof_metrics(
        predictions_df
    )

    confusion_df = build_confusion_matrices(
        predictions_df
    )

    paired_df, paired_summary_df = build_paired_comparisons(
        fold_metrics_df
    )

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    predictions_df.to_csv(
        OUTPUT_DIR / "feature_ablation_oof_predictions.csv",
        index=False,
    )

    fold_metrics_df.to_csv(
        OUTPUT_DIR / "feature_ablation_fold_metrics.csv",
        index=False,
    )

    aggregate_metrics_df.to_csv(
        OUTPUT_DIR / "feature_ablation_summary.csv",
        index=False,
    )

    confusion_df.to_csv(
        OUTPUT_DIR / "feature_ablation_confusion_matrices.csv",
        index=False,
    )

    paired_df.to_csv(
        OUTPUT_DIR / "feature_ablation_paired_fold_differences.csv",
        index=False,
    )

    paired_summary_df.to_csv(
        OUTPUT_DIR / "feature_ablation_paired_summary.csv",
        index=False,
    )

    config_path = save_config()

    print_section("AGGREGATE OUT-OF-FOLD RESULTS")

    display_columns = [
        "feature_set",
        "model_scope",
        "region",
        "support",
        "accuracy",
        "balanced_accuracy",
        "macro_f1",
        "weighted_f1",
    ]

    print(
        aggregate_metrics_df[display_columns]
        .round(4)
        .to_string(index=False)
    )

    print_section("PAIRED FOLD COMPARISONS AGAINST ALL FIVE")

    summary_display_columns = [
        "feature_set",
        "model_scope",
        "region",
        "metric",
        "paired_folds",
        "mean_difference",
        "positive_fold_count",
        "negative_fold_count",
    ]

    print(
        paired_summary_df[summary_display_columns]
        .round(5)
        .to_string(index=False)
    )

    print_section("EXPERIMENT COMPLETED")

    print(f"Output directory: {OUTPUT_DIR}")
    print(f"Configuration: {config_path}")
    print("All output files saved successfully.")


if __name__ == "__main__":
    main()
