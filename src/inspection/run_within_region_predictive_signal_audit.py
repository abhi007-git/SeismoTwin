
from __future__ import annotations

import json
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_selection import mutual_info_classif
from sklearn.inspection import permutation_importance
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    f1_score,
    confusion_matrix,
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_PATH = PROJECT_ROOT / "data/processed/buildings_modeling.parquet"
FOLD_PATH = (
    PROJECT_ROOT
    / "experiments/spatial_mlp_50m/mlp_predictions_with_ids.csv"
)

OUTPUT_DIR = (
    PROJECT_ROOT
    / "experiments/within_region_predictive_signal"
)

FEATURES = [
    "dem_raw",
    "epicenter_raw",
    "fault_raw",
    "lithology_raw",
    "pgv_raw",
]

CLASSES = [1, 2, 3, 4]
REGIONS = ["antakya", "jindires", "nurdagi"]

RANDOM_STATE = 20261130
N_TREES = 300
PERMUTATION_REPEATS = 10

warnings.filterwarnings("ignore", category=UserWarning)


def normalize_region(series: pd.Series) -> pd.Series:
    return series.astype(str).str.strip().str.lower()


def calculate_metrics(
    y_true: np.ndarray,
    y_pred: np.ndarray,
) -> dict:
    return {
        "support": int(len(y_true)),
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
    }


def make_model(seed: int) -> RandomForestClassifier:
    return RandomForestClassifier(
        n_estimators=N_TREES,
        max_features="sqrt",
        min_samples_leaf=2,
        class_weight="balanced_subsample",
        random_state=seed,
        n_jobs=-1,
    )


def validate_inputs() -> tuple[pd.DataFrame, pd.DataFrame]:
    if not DATA_PATH.exists():
        raise FileNotFoundError(DATA_PATH)

    if not FOLD_PATH.exists():
        raise FileNotFoundError(FOLD_PATH)

    data = pd.read_parquet(DATA_PATH)
    folds = pd.read_csv(FOLD_PATH)

    required_data = {
        "building_id",
        "region",
        "damage_lev",
        *FEATURES,
    }

    required_folds = {
        "building_id",
        "region",
        "fold",
    }

    missing_data = required_data - set(data.columns)
    missing_folds = required_folds - set(folds.columns)

    if missing_data:
        raise ValueError(
            f"Modeling dataset missing columns: {sorted(missing_data)}"
        )

    if missing_folds:
        raise ValueError(
            f"MLP prediction file missing columns: {sorted(missing_folds)}"
        )

    if data["building_id"].duplicated().any():
        raise ValueError("Duplicate building IDs in modeling dataset.")

    if folds["building_id"].duplicated().any():
        raise ValueError("Duplicate building IDs in fold file.")

    data["region_key"] = normalize_region(data["region"])
    folds["region_key"] = normalize_region(folds["region"])

    if set(data["region_key"].unique()) != set(REGIONS):
        raise ValueError(
            f"Unexpected regions: {sorted(data['region_key'].unique())}"
        )

    if set(folds["region_key"].unique()) != set(REGIONS):
        raise ValueError("Fold file region set does not match dataset.")

    data["damage_lev"] = pd.to_numeric(
        data["damage_lev"], errors="raise"
    ).astype(int)

    if set(data["damage_lev"].unique()) != set(CLASSES):
        raise ValueError("Unexpected damage label values.")

    for feature in FEATURES:
        data[feature] = pd.to_numeric(
            data[feature], errors="raise"
        )

    if not np.isfinite(data[FEATURES].to_numpy(dtype=float)).all():
        raise ValueError("Non-finite feature values detected.")

    if len(data) != 30122:
        raise ValueError(
            f"Expected 30,122 buildings; found {len(data)}."
        )

    if len(folds) != len(data):
        raise ValueError(
            f"Fold rows ({len(folds)}) do not match dataset rows ({len(data)})."
        )

    merged_ids = data[
        ["building_id", "region_key"]
    ].merge(
        folds[["building_id", "region_key", "fold"]],
        on="building_id",
        how="outer",
        suffixes=("_data", "_fold"),
        indicator=True,
        validate="one_to_one",
    )

    if not (merged_ids["_merge"] == "both").all():
        raise ValueError("Building IDs do not align between data and folds.")

    if not (
        merged_ids["region_key_data"]
        == merged_ids["region_key_fold"]
    ).all():
        raise ValueError("Region mismatch between data and fold file.")

    fold_values = pd.to_numeric(
        folds["fold"], errors="raise"
    ).astype(int)

    if set(fold_values.unique()) != {1, 2, 3, 4, 5}:
       raise ValueError(
        f"Expected folds 1–5; found {sorted(fold_values.unique())}"
    )

    folds = folds[["building_id", "fold"]].copy()
    folds["fold"] = fold_values.to_numpy()

    data = data.merge(
        folds,
        on="building_id",
        how="inner",
        validate="one_to_one",
    )

    if len(data) != 30122:
        raise ValueError("Unexpected row count after fold merge.")

    return data, folds


def calculate_within_region_mi(
    data: pd.DataFrame,
) -> pd.DataFrame:
    rows = []

    discrete_mask = [
        feature == "lithology_raw"
        for feature in FEATURES
    ]

    for region in REGIONS:
        subset = data[data["region_key"] == region]

        X = subset[FEATURES].to_numpy(dtype=float)
        y = subset["damage_lev"].to_numpy(dtype=int)

        for index, feature in enumerate(FEATURES):
            unique_count = int(
                subset[feature].nunique(dropna=False)
            )

            if unique_count <= 1:
                score = 0.0
                status = "constant_within_region"
            else:
                scores = mutual_info_classif(
                    X,
                    y,
                    discrete_features=discrete_mask,
                    random_state=RANDOM_STATE,
                    n_neighbors=3,
                )
                score = float(scores[index])
                status = "estimated"

            rows.append({
                "region": region,
                "feature": feature,
                "support": int(len(subset)),
                "unique_values": unique_count,
                "mutual_information": score,
                "status": status,
            })

    # Also calculate pooled MI for comparison.
    X = data[FEATURES].to_numpy(dtype=float)
    y = data["damage_lev"].to_numpy(dtype=int)

    pooled_scores = mutual_info_classif(
        X,
        y,
        discrete_features=discrete_mask,
        random_state=RANDOM_STATE,
        n_neighbors=3,
    )

    for index, feature in enumerate(FEATURES):
        rows.append({
            "region": "all_regions",
            "feature": feature,
            "support": int(len(data)),
            "unique_values": int(data[feature].nunique()),
            "mutual_information": float(pooled_scores[index]),
            "status": "estimated",
        })

    return pd.DataFrame(rows)


def run_majority_baseline(
    data: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    predictions = []
    metrics = []

    for fold in sorted(data["fold"].unique()):
        train = data[data["fold"] != fold]
        test = data[data["fold"] == fold]

        for region in REGIONS:
            train_region = train[
                train["region_key"] == region
            ]
            test_region = test[
                test["region_key"] == region
            ]

            if len(test_region) == 0:
                continue

            majority_class = int(
                train_region["damage_lev"].mode().iloc[0]
            )

            for _, row in test_region.iterrows():
                predictions.append({
                    "building_id": row["building_id"],
                    "region": region,
                    "fold": int(fold),
                    "actual": int(row["damage_lev"]),
                    "predicted": majority_class,
                    "model": "region_conditional_majority",
                })

    pred_df = pd.DataFrame(predictions)

    for region in REGIONS:
        part = pred_df[pred_df["region"] == region]
        result = calculate_metrics(
            part["actual"].to_numpy(),
            part["predicted"].to_numpy(),
        )
        metrics.append({
            "model": "region_conditional_majority",
            "region": region,
            **result,
        })

    result = calculate_metrics(
        pred_df["actual"].to_numpy(),
        pred_df["predicted"].to_numpy(),
    )
    metrics.append({
        "model": "region_conditional_majority",
        "region": "all_regions",
        **result,
    })

    return pred_df, pd.DataFrame(metrics)


def run_pooled_models(
    data: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    predictions = []
    metrics = []
    importance_rows = []

    for fold in sorted(data["fold"].unique()):
        train = data[data["fold"] != fold].copy()
        test = data[data["fold"] == fold].copy()

        X_train = train[FEATURES]
        X_test = test[FEATURES]

        y_train = train["damage_lev"].to_numpy(dtype=int)
        y_test = test["damage_lev"].to_numpy(dtype=int)

        # Model A: pooled features without region identity.
        model_a = make_model(RANDOM_STATE + fold)
        model_a.fit(X_train, y_train)
        pred_a = model_a.predict(X_test)

        for index, (_, row) in enumerate(test.iterrows()):
            predictions.append({
                "building_id": row["building_id"],
                "region": row["region_key"],
                "fold": int(fold),
                "actual": int(y_test[index]),
                "predicted": int(pred_a[index]),
                "model": "pooled_features_only",
            })

        metrics.append({
            "model": "pooled_features_only",
            "region": "all_regions",
            **calculate_metrics(y_test, pred_a),
        })

        perm_a = permutation_importance(
            model_a,
            X_test,
            y_test,
            scoring="f1_macro",
            n_repeats=PERMUTATION_REPEATS,
            random_state=RANDOM_STATE + fold,
            n_jobs=-1,
        )

        for index, feature in enumerate(FEATURES):
            importance_rows.append({
                "model": "pooled_features_only",
                "region": "all_regions",
                "fold": int(fold),
                "feature": feature,
                "permutation_importance_mean": float(
                    perm_a.importances_mean[index]
                ),
                "permutation_importance_std": float(
                    perm_a.importances_std[index]
                ),
            })

        # Model B: same features plus one-hot region identity.
        train_region = pd.get_dummies(
            train["region_key"],
            prefix="region",
            dtype=float,
        )
        test_region = pd.get_dummies(
            test["region_key"],
            prefix="region",
            dtype=float,
        )

        region_columns = [
            f"region_{region}"
            for region in REGIONS
        ]

        train_region = train_region.reindex(
            columns=region_columns,
            fill_value=0,
        )
        test_region = test_region.reindex(
            columns=region_columns,
            fill_value=0,
        )

        X_train_b = pd.concat(
            [X_train.reset_index(drop=True),
             train_region.reset_index(drop=True)],
            axis=1,
        )

        X_test_b = pd.concat(
            [X_test.reset_index(drop=True),
             test_region.reset_index(drop=True)],
            axis=1,
        )

        model_b = make_model(RANDOM_STATE + 100 + fold)
        model_b.fit(X_train_b, y_train)
        pred_b = model_b.predict(X_test_b)

        for index, (_, row) in enumerate(test.iterrows()):
            predictions.append({
                "building_id": row["building_id"],
                "region": row["region_key"],
                "fold": int(fold),
                "actual": int(y_test[index]),
                "predicted": int(pred_b[index]),
                "model": "pooled_features_plus_region",
            })

        metrics.append({
            "model": "pooled_features_plus_region",
            "region": "all_regions",
            **calculate_metrics(y_test, pred_b),
        })

        perm_b = permutation_importance(
            model_b,
            X_test_b,
            y_test,
            scoring="f1_macro",
            n_repeats=PERMUTATION_REPEATS,
            random_state=RANDOM_STATE + 100 + fold,
            n_jobs=-1,
        )

        for index, feature in enumerate(X_test_b.columns):
            importance_rows.append({
                "model": "pooled_features_plus_region",
                "region": "all_regions",
                "fold": int(fold),
                "feature": feature,
                "permutation_importance_mean": float(
                    perm_b.importances_mean[index]
                ),
                "permutation_importance_std": float(
                    perm_b.importances_std[index]
                ),
            })

    pred_df = pd.DataFrame(predictions)

    for model_name in [
        "pooled_features_only",
        "pooled_features_plus_region",
    ]:
        part = pred_df[pred_df["model"] == model_name]

        for region in REGIONS:
            regional = part[part["region"] == region]
            result = calculate_metrics(
                regional["actual"].to_numpy(),
                regional["predicted"].to_numpy(),
            )

            metrics.append({
                "model": model_name,
                "region": region,
                **result,
            })

    return (
        pred_df,
        pd.DataFrame(metrics),
        pd.DataFrame(importance_rows),
    )


def run_within_region_models(
    data: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    predictions = []
    metrics = []
    importance_rows = []

    for region in REGIONS:
        regional = data[
            data["region_key"] == region
        ].copy()

        for fold in sorted(regional["fold"].unique()):
            train = regional[
                regional["fold"] != fold
            ].copy()

            test = regional[
                regional["fold"] == fold
            ].copy()

            X_train = train[FEATURES]
            X_test = test[FEATURES]

            y_train = train["damage_lev"].to_numpy(dtype=int)
            y_test = test["damage_lev"].to_numpy(dtype=int)

            model = make_model(
                RANDOM_STATE + 1000 + fold + REGIONS.index(region) * 10
            )
            model.fit(X_train, y_train)

            pred = model.predict(X_test)

            for index, (_, row) in enumerate(test.iterrows()):
                predictions.append({
                    "building_id": row["building_id"],
                    "region": region,
                    "fold": int(fold),
                    "actual": int(y_test[index]),
                    "predicted": int(pred[index]),
                    "model": "within_region_features_only",
                })

            perm = permutation_importance(
                model,
                X_test,
                y_test,
                scoring="f1_macro",
                n_repeats=PERMUTATION_REPEATS,
                random_state=RANDOM_STATE + fold,
                n_jobs=-1,
            )

            for index, feature in enumerate(FEATURES):
                importance_rows.append({
                    "model": "within_region_features_only",
                    "region": region,
                    "fold": int(fold),
                    "feature": feature,
                    "permutation_importance_mean": float(
                        perm.importances_mean[index]
                    ),
                    "permutation_importance_std": float(
                        perm.importances_std[index]
                    ),
                })

        region_predictions = [
            row for row in predictions
            if row["region"] == region
            and row["model"] == "within_region_features_only"
        ]

        region_pred_df = pd.DataFrame(region_predictions)

        metrics.append({
            "model": "within_region_features_only",
            "region": region,
            **calculate_metrics(
                region_pred_df["actual"].to_numpy(),
                region_pred_df["predicted"].to_numpy(),
            ),
        })

    pred_df = pd.DataFrame(predictions)

    metrics.append({
        "model": "within_region_features_only",
        "region": "all_regions",
        **calculate_metrics(
            pred_df["actual"].to_numpy(),
            pred_df["predicted"].to_numpy(),
        ),
    })

    return (
        pred_df,
        pd.DataFrame(metrics),
        pd.DataFrame(importance_rows),
    )


def build_confusion_tables(
    predictions: pd.DataFrame,
) -> pd.DataFrame:
    rows = []

    for model_name in predictions["model"].unique():
        model_data = predictions[
            predictions["model"] == model_name
        ]

        for region in REGIONS + ["all_regions"]:
            subset = model_data

            if region != "all_regions":
                subset = subset[
                    subset["region"] == region
                ]

            if subset.empty:
                continue

            matrix = confusion_matrix(
                subset["actual"],
                subset["predicted"],
                labels=CLASSES,
            )

            for actual_index, actual_class in enumerate(CLASSES):
                for predicted_index, predicted_class in enumerate(CLASSES):
                    rows.append({
                        "model": model_name,
                        "region": region,
                        "actual_class": actual_class,
                        "predicted_class": predicted_class,
                        "count": int(
                            matrix[actual_index, predicted_index]
                        ),
                    })

    return pd.DataFrame(rows)


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    print("=" * 78)
    print("SEISMOTWIN WITHIN-REGION PREDICTIVE-SIGNAL AUDIT")
    print("=" * 78)

    data, _ = validate_inputs()

    print(f"Buildings validated: {len(data):,}")
    print(f"Regions: {sorted(data['region_key'].unique())}")
    print(f"Spatial folds: {sorted(data['fold'].unique())}")
    print("Input alignment: PASSED")

    # 1. Feature information within each region.
    mi = calculate_within_region_mi(data)
    mi.to_csv(
        OUTPUT_DIR / "within_region_mutual_information.csv",
        index=False,
    )

    # 2. Region-conditional majority baseline.
    majority_pred, majority_metrics = run_majority_baseline(data)

    # 3. Pooled models, with and without region identity.
    pooled_pred, pooled_metrics, pooled_importance = run_pooled_models(data)

    # 4. Independent model inside each region.
    local_pred, local_metrics, local_importance = (
        run_within_region_models(data)
    )

    all_predictions = pd.concat(
        [majority_pred, pooled_pred, local_pred],
        ignore_index=True,
    )

    all_metrics = pd.concat(
        [majority_metrics, pooled_metrics, local_metrics],
        ignore_index=True,
    )

    all_importance = pd.concat(
        [pooled_importance, local_importance],
        ignore_index=True,
    )

    # Validate that each model predicts each building exactly once.
    for model_name, subset in all_predictions.groupby("model"):
        if len(subset) != len(data):
            raise AssertionError(
                f"{model_name}: expected {len(data)} predictions, "
                f"found {len(subset)}"
            )

        if subset["building_id"].duplicated().any():
            raise AssertionError(
                f"{model_name}: duplicate building predictions."
            )

    all_predictions.to_csv(
        OUTPUT_DIR / "predictive_signal_oof_predictions.csv",
        index=False,
    )

    all_metrics.to_csv(
        OUTPUT_DIR / "predictive_signal_metrics.csv",
        index=False,
    )

    all_importance.to_csv(
        OUTPUT_DIR / "predictive_signal_permutation_importance.csv",
        index=False,
    )

    build_confusion_tables(all_predictions).to_csv(
        OUTPUT_DIR / "predictive_signal_confusion_matrices.csv",
        index=False,
    )

    # Fold-level metrics are useful for stability inspection.
    fold_metrics = []

    for (model_name, region, fold), subset in all_predictions.groupby(
        ["model", "region", "fold"]
    ):
        fold_metrics.append({
            "model": model_name,
            "region": region,
            "fold": int(fold),
            **calculate_metrics(
                subset["actual"].to_numpy(),
                subset["predicted"].to_numpy(),
            ),
        })

    pd.DataFrame(fold_metrics).to_csv(
        OUTPUT_DIR / "predictive_signal_fold_metrics.csv",
        index=False,
    )

    # Summarize permutation importance across folds.
    importance_summary = (
        all_importance
        .groupby(["model", "region", "feature"], as_index=False)
        .agg(
            mean_permutation_importance=(
                "permutation_importance_mean", "mean"
            ),
            std_across_folds=(
                "permutation_importance_mean", "std"
            ),
            mean_repeat_std=(
                "permutation_importance_std", "mean"
            ),
            folds=("fold", "nunique"),
        )
    )

    importance_summary.to_csv(
        OUTPUT_DIR / "predictive_signal_importance_summary.csv",
        index=False,
    )

    config = {
        "project": "SeismoTwin",
        "experiment": "within_region_predictive_signal_audit",
        "building_count": int(len(data)),
        "regions": REGIONS,
        "features": FEATURES,
        "labels": CLASSES,
        "fold_source": str(FOLD_PATH.relative_to(PROJECT_ROOT)),
        "folds": sorted(data["fold"].unique().tolist()),
        "random_forest": {
            "n_estimators": N_TREES,
            "max_features": "sqrt",
            "min_samples_leaf": 2,
            "class_weight": "balanced_subsample",
        },
        "permutation_repeats": PERMUTATION_REPEATS,
        "limitations": [
            "Uses source-provided damage_lev labels without semantic remapping.",
            "Within-region folds are inherited from the existing spatial MLP folds.",
            "The audit does not establish generalization to unseen earthquake regions.",
            "Permutation importance is conditional on the fitted Random Forest.",
            "Correlated features can divide or mask permutation importance.",
            "The region-augmented pooled model is diagnostic, not a proposed final model.",
            "The region-conditional majority baseline measures regional class-prior information.",
            "Results are not independent external validation.",
        ],
    }

    with open(
        OUTPUT_DIR / "predictive_signal_config.json",
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(config, file, indent=2)

    print("\nMODEL METRICS")
    print(
        all_metrics.to_string(
            index=False,
            float_format=lambda value: f"{value:.4f}",
        )
    )

    print("\nWITHIN-REGION MUTUAL INFORMATION")
    print(
        mi.to_string(
            index=False,
            float_format=lambda value: f"{value:.5f}",
        )
    )

    print("\nOUTPUT DIRECTORY")
    print(OUTPUT_DIR)

    print("\nPREDICTIVE-SIGNAL AUDIT: PASSED")


if __name__ == "__main__":
    main()
