
from pathlib import Path

import numpy as np
import pandas as pd

from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_selection import mutual_info_classif
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    f1_score,
)
from sklearn.preprocessing import OneHotEncoder


ROOT = Path(__file__).resolve().parents[2]

DATA_PATH = ROOT / "data/processed/buildings_modeling.parquet"
FOLD_PATH = ROOT / "experiments/spatial_gcn_50m/gcn_predictions.csv"

OUTPUT = ROOT / "experiments/regional_feature_separability"
OUTPUT.mkdir(parents=True, exist_ok=True)

FEATURES = [
    "dem_raw",
    "epicenter_raw",
    "fault_raw",
    "lithology_raw",
    "pgv_raw",
]

CATEGORICAL_FEATURES = ["lithology_raw"]
CLASSES = [1, 2, 3, 4]
REGIONS = ["antakya", "jindires", "nurdagi"]

N_ESTIMATORS = 150
RANDOM_STATE = 42


def load_data():
    print("[1/5] Loading master dataset and spatial fold assignments...")

    master = pd.read_parquet(
        ROOT / "data" / "processed" / "buildings_modeling.parquet"
    )

    predictions = pd.read_csv(
        ROOT / "experiments" / "spatial_gcn_50m" / "gcn_predictions.csv"
    )

    required_master = {
        "building_id",
        "region",
        "damage_lev",
        "dem_raw",
        "epicenter_raw",
        "fault_raw",
        "lithology_raw",
        "pgv_raw",
    }

    missing = required_master - set(master.columns)
    if missing:
        raise ValueError(f"Missing master columns: {sorted(missing)}")

    required_predictions = {
        "building_id",
        "region",
        "fold",
        "actual",
    }

    missing = required_predictions - set(predictions.columns)
    if missing:
        raise ValueError(f"Missing prediction columns: {sorted(missing)}")

    df = master.merge(
        predictions[
            ["building_id", "region", "fold", "actual"]
        ],
        on="building_id",
        how="inner",
        suffixes=("_master", "_prediction"),
        validate="one_to_one",
    )

    if len(df) != len(master) or len(df) != len(predictions):
        raise ValueError(
            f"Row alignment failed: master={len(master)}, "
            f"predictions={len(predictions)}, merged={len(df)}"
        )

    master_regions = (
        df["region_master"].astype(str).str.strip().str.lower()
    )

    prediction_regions = (
        df["region_prediction"].astype(str).str.strip().str.lower()
    )

    if not master_regions.equals(prediction_regions):
        raise ValueError("Region metadata does not match after normalization")

    if not (df["damage_lev"].to_numpy() == df["actual"].to_numpy()).all():
        raise ValueError("Actual labels do not match master damage labels")

    df["region"] = master_regions

    print("    Building alignment: PASSED")
    print("    Region alignment: PASSED (normalized)")
    print("    Damage-label alignment: PASSED")
    print(f"    Aligned buildings: {len(df):,}")

    return df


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

    model = RandomForestClassifier(
        n_estimators=N_ESTIMATORS,
        max_features="sqrt",
        min_samples_leaf=2,
        class_weight="balanced_subsample",
        random_state=RANDOM_STATE,
        n_jobs=-1,
    )

    from sklearn.pipeline import Pipeline

    return Pipeline([
        ("preprocessing", preprocessing),
        ("classifier", model),
    ])


def calculate_metrics(y_true, y_pred):
    return {
        "accuracy": accuracy_score(y_true, y_pred),
        "balanced_accuracy": balanced_accuracy_score(
            y_true, y_pred
        ),
        "macro_f1": f1_score(
            y_true,
            y_pred,
            labels=CLASSES,
            average="macro",
            zero_division=0,
        ),
    }


def calculate_mutual_information(train_df, region, fold):
    X = train_df[FEATURES].copy()
    y = train_df["damage_lev"].to_numpy(dtype=int)

    # Low-cardinality raster variables are treated as discrete
    # for MI estimation. This includes lithology, epicentre
    # distance and fault distance in this dataset.
    discrete_mask = [
        X[col].nunique() <= 15
        for col in FEATURES
    ]

    values = mutual_info_classif(
        X,
        y,
        discrete_features=discrete_mask,
        random_state=RANDOM_STATE,
    )

    return [
        {
            "region": region,
            "fold": fold,
            "feature": feature,
            "mutual_information": float(value),
            "treated_as_discrete": discrete,
            "unique_values": int(X[feature].nunique()),
            "training_rows": len(train_df),
        }
        for feature, value, discrete in zip(
            FEATURES,
            values,
            discrete_mask,
        )
    ]


def evaluate_split(df, region_name, fold):
    train = df[df["fold"] != fold].copy()
    test = df[df["fold"] == fold].copy()

    if train.empty or test.empty:
        raise ValueError(
            f"Empty train/test split: {region_name}, fold {fold}"
        )

    if set(train["building_id"]) & set(test["building_id"]):
        raise ValueError("Train/test building overlap detected")

    y_train = train["damage_lev"].to_numpy(dtype=int)
    y_test = test["damage_lev"].to_numpy(dtype=int)

    if not set(CLASSES).issubset(set(y_train)):
        raise ValueError(
            f"Training split missing one or more classes: "
            f"{region_name}, fold {fold}"
        )

    rows = []

    # Majority-class baseline
    majority_class = (
        train["damage_lev"].value_counts().idxmax()
    )

    majority_predictions = np.full(
        len(test),
        majority_class,
        dtype=int,
    )

    baseline_metrics = calculate_metrics(
        y_test,
        majority_predictions,
    )

    rows.append({
        "region": region_name,
        "fold": fold,
        "feature_set": "majority_baseline",
        "train_rows": len(train),
        "test_rows": len(test),
        "majority_class": int(majority_class),
        **baseline_metrics,
    })

    # Evaluate each individual feature and all features together.
    feature_sets = {
        feature: [feature]
        for feature in FEATURES
    }

    feature_sets["all_five_features"] = FEATURES

    for name, selected_features in feature_sets.items():
        pipeline = make_pipeline(selected_features)

        pipeline.fit(
            train[selected_features],
            y_train,
        )

        predictions = pipeline.predict(
            test[selected_features]
        )

        metrics = calculate_metrics(
            y_test,
            predictions,
        )

        rows.append({
            "region": region_name,
            "fold": fold,
            "feature_set": name,
            "train_rows": len(train),
            "test_rows": len(test),
            "majority_class": int(majority_class),
            **metrics,
        })

        del pipeline

    mi_rows = calculate_mutual_information(
        train,
        region_name,
        fold,
    )

    return rows, mi_rows


def main():
    df = load_data()

    print("\n[2/5] Checking spatial folds...")

    print(
        df.groupby(["region", "fold"])
        .size()
        .unstack(fill_value=0)
        .to_string()
    )

    result_rows = []
    mi_rows = []

    print("\n[3/5] Running regional experiments...")

    for region in REGIONS:
        region_df = df[df["region"] == region].copy()

        print(
            f"\nRegion: {region.upper()} | "
            f"Buildings: {len(region_df)}"
        )

        for fold in sorted(region_df["fold"].unique()):
            print(f"  Fold {fold}/5")

            rows, mi = evaluate_split(
                region_df,
                region,
                int(fold),
            )

            result_rows.extend(rows)
            mi_rows.extend(mi)

    print("\n[4/5] Running pooled experiments...")

    for fold in sorted(df["fold"].unique()):
        print(f"  Pooled fold {fold}/5")

        rows, mi = evaluate_split(
            df,
            "ALL_REGIONS",
            int(fold),
        )

        result_rows.extend(rows)
        mi_rows.extend(mi)

    results = pd.DataFrame(result_rows)
    mutual_info = pd.DataFrame(mi_rows)

    results.to_csv(
        OUTPUT / "fold_metrics.csv",
        index=False,
    )

    mutual_info.to_csv(
        OUTPUT / "fold_mutual_information.csv",
        index=False,
    )

    print("\n[5/5] Creating summary tables...")

    summary = (
        results
        .groupby(["region", "feature_set"])
        .agg(
            accuracy_mean=("accuracy", "mean"),
            accuracy_std=("accuracy", "std"),
            balanced_accuracy_mean=(
                "balanced_accuracy", "mean"
            ),
            balanced_accuracy_std=(
                "balanced_accuracy", "std"
            ),
            macro_f1_mean=("macro_f1", "mean"),
            macro_f1_std=("macro_f1", "std"),
        )
        .reset_index()
    )

    summary.to_csv(
        OUTPUT / "feature_separability_summary.csv",
        index=False,
    )

    mi_summary = (
        mutual_info
        .groupby(["region", "feature"])
        .agg(
            mean_mutual_information=(
                "mutual_information", "mean"
            ),
            std_mutual_information=(
                "mutual_information", "std"
            ),
            unique_values=("unique_values", "mean"),
            treated_as_discrete=(
                "treated_as_discrete", "first"
            ),
        )
        .reset_index()
    )

    mi_summary.to_csv(
        OUTPUT / "mutual_information_summary.csv",
        index=False,
    )

    print("\n" + "=" * 90)
    print("FEATURE SEPARABILITY SUMMARY")
    print("=" * 90)

    print(
        summary.round(4).to_string(index=False)
    )

    print("\n" + "=" * 90)
    print("REGIONAL MUTUAL INFORMATION SUMMARY")
    print("=" * 90)

    print(
        mi_summary.round(5).to_string(index=False)
    )

    print("\nSaved results to:")
    print(OUTPUT)


if __name__ == "__main__":
    main()
