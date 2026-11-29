
from pathlib import Path
import json

import numpy as np
import pandas as pd

from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    f1_score,
    precision_score,
    recall_score,
    confusion_matrix,
)
from sklearn.preprocessing import OneHotEncoder
from sklearn.pipeline import Pipeline


# ============================================================
# CONFIGURATION
# ============================================================

ROOT = Path(__file__).resolve().parents[2]

DATA_PATH = ROOT / "data/processed/buildings_modeling.parquet"
PREDICTION_PATH = (
    ROOT / "experiments/spatial_gcn_50m/gcn_predictions.csv"
)

OUTPUT = ROOT / "experiments/regional_feature_combinations"
OUTPUT.mkdir(parents=True, exist_ok=True)

CLASSES = [1, 2, 3, 4]

REGIONS = [
    "antakya",
    "jindires",
    "nurdagi",
]

CATEGORICAL_FEATURES = [
    "lithology_raw",
]

N_ESTIMATORS = 150
RANDOM_STATE = 42


# ============================================================
# FEATURE COMBINATIONS
# ============================================================

FEATURE_SETS = {
    "dem_only": [
        "dem_raw",
    ],

    "pgv_only": [
        "pgv_raw",
    ],

    "dem_pgv": [
        "dem_raw",
        "pgv_raw",
    ],

    "dem_pgv_epicenter": [
        "dem_raw",
        "pgv_raw",
        "epicenter_raw",
    ],

    "dem_pgv_fault": [
        "dem_raw",
        "pgv_raw",
        "fault_raw",
    ],

    "dem_pgv_lithology": [
        "dem_raw",
        "pgv_raw",
        "lithology_raw",
    ],

    "all_five_features": [
        "dem_raw",
        "epicenter_raw",
        "fault_raw",
        "lithology_raw",
        "pgv_raw",
    ],
}


# ============================================================
# DATA LOADING AND VALIDATION
# ============================================================

def load_data():

    print("[1/6] Loading data and checking alignment...")

    master = pd.read_parquet(DATA_PATH)

    predictions = pd.read_csv(
        PREDICTION_PATH,
        usecols=[
            "building_id",
            "region",
            "fold",
            "actual",
        ],
    )

    required_columns = {
        "building_id",
        "region",
        "damage_lev",
        "dem_raw",
        "epicenter_raw",
        "fault_raw",
        "lithology_raw",
        "pgv_raw",
    }

    missing = required_columns - set(master.columns)

    if missing:
        raise ValueError(
            f"Missing master columns: {sorted(missing)}"
        )

    df = master.merge(
        predictions,
        on="building_id",
        how="inner",
        suffixes=("_master", "_prediction"),
        validate="one_to_one",
    )

    if len(df) != len(master) or len(df) != len(predictions):
        raise ValueError(
            "Building alignment failed: "
            f"master={len(master)}, "
            f"predictions={len(predictions)}, "
            f"merged={len(df)}"
        )

    master_region = (
        df["region_master"]
        .astype(str)
        .str.strip()
        .str.lower()
    )

    prediction_region = (
        df["region_prediction"]
        .astype(str)
        .str.strip()
        .str.lower()
    )

    if not master_region.equals(prediction_region):
        raise ValueError(
            "Region alignment failed after normalization"
        )

    if not np.array_equal(
        df["damage_lev"].to_numpy(),
        df["actual"].to_numpy(),
    ):
        raise ValueError("Damage-label alignment failed")

    df["region"] = master_region

    if df["fold"].isna().any():
        raise ValueError("Missing fold assignments")

    if df["building_id"].duplicated().any():
        raise ValueError("Duplicate building IDs detected")

    feature_columns = sorted({
        feature
        for features in FEATURE_SETS.values()
        for feature in features
    })

    if df[feature_columns].isna().any().any():
        raise ValueError("Missing feature values detected")

    if not set(df["region"].unique()).issubset(set(REGIONS)):
        raise ValueError("Unexpected region found")

    print("    Building alignment: PASSED")
    print("    Region alignment: PASSED")
    print("    Damage-label alignment: PASSED")
    print(f"    Total buildings: {len(df):,}")

    return df


# ============================================================
# MODEL PIPELINE
# ============================================================

def make_pipeline(features):

    categorical = [
        feature
        for feature in features
        if feature in CATEGORICAL_FEATURES
    ]

    numeric = [
        feature
        for feature in features
        if feature not in CATEGORICAL_FEATURES
    ]

    transformers = []

    if numeric:
        transformers.append(
            ("numeric", "passthrough", numeric)
        )

    if categorical:
        transformers.append(
            (
                "categorical",
                OneHotEncoder(handle_unknown="ignore"),
                categorical,
            )
        )

    preprocessing = ColumnTransformer(
        transformers=transformers,
        remainder="drop",
    )

    classifier = RandomForestClassifier(
        n_estimators=N_ESTIMATORS,
        max_features="sqrt",
        min_samples_leaf=2,
        class_weight="balanced_subsample",
        random_state=RANDOM_STATE,
        n_jobs=-1,
    )

    return Pipeline([
        ("preprocessing", preprocessing),
        ("classifier", classifier),
    ])


# ============================================================
# METRICS
# ============================================================

def calculate_metrics(y_true, y_pred):

    return {
        "accuracy": accuracy_score(
            y_true,
            y_pred,
        ),

        "balanced_accuracy": balanced_accuracy_score(
            y_true,
            y_pred,
        ),

        "macro_f1": f1_score(
            y_true,
            y_pred,
            labels=CLASSES,
            average="macro",
            zero_division=0,
        ),

        "weighted_f1": f1_score(
            y_true,
            y_pred,
            labels=CLASSES,
            average="weighted",
            zero_division=0,
        ),
    }


def calculate_classwise_metrics(
    y_true,
    y_pred,
    region,
    fold,
    feature_set,
):

    precision = precision_score(
        y_true,
        y_pred,
        labels=CLASSES,
        average=None,
        zero_division=0,
    )

    recall = recall_score(
        y_true,
        y_pred,
        labels=CLASSES,
        average=None,
        zero_division=0,
    )

    f1 = f1_score(
        y_true,
        y_pred,
        labels=CLASSES,
        average=None,
        zero_division=0,
    )

    matrix = confusion_matrix(
        y_true,
        y_pred,
        labels=CLASSES,
    )

    rows = []

    for index, class_label in enumerate(CLASSES):

        rows.append({
            "region": region,
            "fold": fold,
            "feature_set": feature_set,
            "damage_level": class_label,
            "precision": precision[index],
            "recall": recall[index],
            "f1": f1[index],
            "support": int(
                np.sum(np.asarray(y_true) == class_label)
            ),
        })

    return rows, matrix


# ============================================================
# SINGLE FOLD EVALUATION
# ============================================================

def evaluate_split(
    df,
    region_name,
    fold,
):

    train = df[df["fold"] != fold].copy()
    test = df[df["fold"] == fold].copy()

    if train.empty or test.empty:
        raise ValueError(
            f"Empty split: {region_name}, fold {fold}"
        )

    train_ids = set(train["building_id"])
    test_ids = set(test["building_id"])

    if train_ids.intersection(test_ids):
        raise ValueError(
            f"Train/test overlap: {region_name}, fold {fold}"
        )

    y_train = train["damage_lev"].to_numpy(dtype=int)
    y_test = test["damage_lev"].to_numpy(dtype=int)

    if set(CLASSES) - set(y_train):
        raise ValueError(
            f"Training split missing classes: "
            f"{region_name}, fold {fold}"
        )

    metric_rows = []
    classwise_rows = []
    confusion_rows = []

    # --------------------------------------------------------
    # Majority-class reference baseline
    # --------------------------------------------------------

    majority_class = int(
        train["damage_lev"].value_counts().idxmax()
    )

    baseline_predictions = np.full(
        len(test),
        majority_class,
        dtype=int,
    )

    baseline_metrics = calculate_metrics(
        y_test,
        baseline_predictions,
    )

    metric_rows.append({
        "region": region_name,
        "fold": fold,
        "feature_set": "majority_baseline",
        "train_rows": len(train),
        "test_rows": len(test),
        "majority_class": majority_class,
        **baseline_metrics,
    })

    baseline_classwise, baseline_matrix = (
        calculate_classwise_metrics(
            y_test,
            baseline_predictions,
            region_name,
            fold,
            "majority_baseline",
        )
    )

    classwise_rows.extend(baseline_classwise)

    for actual_index, actual_class in enumerate(CLASSES):

        for predicted_index, predicted_class in enumerate(CLASSES):

            confusion_rows.append({
                "region": region_name,
                "fold": fold,
                "feature_set": "majority_baseline",
                "actual_class": actual_class,
                "predicted_class": predicted_class,
                "count": int(
                    baseline_matrix[
                        actual_index,
                        predicted_index,
                    ]
                ),
            })

    # --------------------------------------------------------
    # Feature-combination experiments
    # --------------------------------------------------------

    for name, selected_features in FEATURE_SETS.items():

        model = make_pipeline(selected_features)

        model.fit(
            train[selected_features],
            y_train,
        )

        y_pred = model.predict(
            test[selected_features]
        )

        metrics = calculate_metrics(
            y_test,
            y_pred,
        )

        metric_rows.append({
            "region": region_name,
            "fold": fold,
            "feature_set": name,
            "train_rows": len(train),
            "test_rows": len(test),
            "majority_class": majority_class,
            **metrics,
        })

        classwise, matrix = calculate_classwise_metrics(
            y_test,
            y_pred,
            region_name,
            fold,
            name,
        )

        classwise_rows.extend(classwise)

        for actual_index, actual_class in enumerate(CLASSES):

            for predicted_index, predicted_class in enumerate(CLASSES):

                confusion_rows.append({
                    "region": region_name,
                    "fold": fold,
                    "feature_set": name,
                    "actual_class": actual_class,
                    "predicted_class": predicted_class,
                    "count": int(
                        matrix[
                            actual_index,
                            predicted_index,
                        ]
                    ),
                })

        del model

    return metric_rows, classwise_rows, confusion_rows


# ============================================================
# MAIN EXPERIMENT
# ============================================================

def main():

    df = load_data()

    print("\n[2/6] Validating spatial fold assignments...")

    fold_table = (
        df.groupby(["region", "fold"])
        .size()
        .unstack(fill_value=0)
    )

    print(fold_table.to_string())

    if sorted(df["fold"].unique()) != [1, 2, 3, 4, 5]:
        raise ValueError(
            "Expected exactly five folds numbered 1 through 5"
        )

    metric_rows = []
    classwise_rows = []
    confusion_rows = []

    # --------------------------------------------------------
    # Regional experiments
    # --------------------------------------------------------

    print("\n[3/6] Running regional feature combinations...")

    for region in REGIONS:

        region_df = df[
            df["region"] == region
        ].copy()

        print(
            f"\nRegion: {region.upper()} "
            f"| Buildings: {len(region_df):,}"
        )

        for fold in range(1, 6):

            print(f"    Fold {fold}/5")

            metrics, classwise, confusion = evaluate_split(
                region_df,
                region,
                fold,
            )

            metric_rows.extend(metrics)
            classwise_rows.extend(classwise)
            confusion_rows.extend(confusion)

    # --------------------------------------------------------
    # Pooled experiments
    # --------------------------------------------------------

    print("\n[4/6] Running pooled feature combinations...")

    for fold in range(1, 6):

        print(f"    Pooled fold {fold}/5")

        metrics, classwise, confusion = evaluate_split(
            df,
            "ALL_REGIONS",
            fold,
        )

        metric_rows.extend(metrics)
        classwise_rows.extend(classwise)
        confusion_rows.extend(confusion)

    # --------------------------------------------------------
    # Save fold-level outputs
    # --------------------------------------------------------

    print("\n[5/6] Saving detailed experiment results...")

    fold_metrics = pd.DataFrame(metric_rows)
    classwise_metrics = pd.DataFrame(classwise_rows)
    confusion_matrices = pd.DataFrame(confusion_rows)

    fold_metrics.to_csv(
        OUTPUT / "fold_metrics.csv",
        index=False,
    )

    classwise_metrics.to_csv(
        OUTPUT / "classwise_metrics.csv",
        index=False,
    )

    confusion_matrices.to_csv(
        OUTPUT / "confusion_matrices.csv",
        index=False,
    )

    # --------------------------------------------------------
    # Summary metrics
    # --------------------------------------------------------

    summary = (
        fold_metrics
        .groupby(["region", "feature_set"])
        .agg(
            accuracy_mean=("accuracy", "mean"),
            accuracy_std=("accuracy", "std"),

            balanced_accuracy_mean=(
                "balanced_accuracy",
                "mean",
            ),

            balanced_accuracy_std=(
                "balanced_accuracy",
                "std",
            ),

            macro_f1_mean=("macro_f1", "mean"),
            macro_f1_std=("macro_f1", "std"),

            weighted_f1_mean=("weighted_f1", "mean"),
            weighted_f1_std=("weighted_f1", "std"),
        )
        .reset_index()
    )

    summary.to_csv(
        OUTPUT / "feature_combination_summary.csv",
        index=False,
    )

    # --------------------------------------------------------
    # Classwise summary
    # --------------------------------------------------------

    classwise_summary = (
        classwise_metrics
        .groupby([
            "region",
            "feature_set",
            "damage_level",
        ])
        .agg(
            precision_mean=("precision", "mean"),
            recall_mean=("recall", "mean"),
            f1_mean=("f1", "mean"),
            support_mean=("support", "mean"),
        )
        .reset_index()
    )

    classwise_summary.to_csv(
        OUTPUT / "classwise_summary.csv",
        index=False,
    )

    # --------------------------------------------------------
    # Experiment configuration
    # --------------------------------------------------------

    config = {
        "experiment": "regional_feature_combination_ablation",
        "dataset": str(DATA_PATH),
        "fold_source": str(PREDICTION_PATH),
        "total_buildings": int(len(df)),
        "regions": REGIONS,
        "classes": CLASSES,
        "feature_sets": FEATURE_SETS,
        "model": "RandomForestClassifier",
        "n_estimators": N_ESTIMATORS,
        "max_features": "sqrt",
        "min_samples_leaf": 2,
        "class_weight": "balanced_subsample",
        "random_state": RANDOM_STATE,
        "folds": 5,
        "evaluation": "spatial_block_group_folds",
    }

    with open(
        OUTPUT / "experiment_config.json",
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            config,
            file,
            indent=4,
        )

    # --------------------------------------------------------
    # Display results
    # --------------------------------------------------------

    print("\n[6/6] Experiment completed.")

    print("\n" + "=" * 100)
    print("FEATURE COMBINATION SUMMARY")
    print("=" * 100)

    print(
        summary.round(4).to_string(index=False)
    )

    print("\n" + "=" * 100)
    print("CLASSWISE SUMMARY")
    print("=" * 100)

    print(
        classwise_summary.round(4).to_string(index=False)
    )

    print("\nSaved experiment outputs to:")
    print(OUTPUT)


if __name__ == "__main__":
    main()

