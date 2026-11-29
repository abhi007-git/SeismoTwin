
from pathlib import Path

import pandas as pd

from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    f1_score,
    classification_report,
)


ROOT = Path(__file__).resolve().parents[2]

RF_PATH = (
    ROOT / "experiments" / "spatial_block"
    / "spatial_block_predictions.csv"
)

GCN_PATH = (
    ROOT / "experiments" / "spatial_gcn_50m"
    / "gcn_predictions.csv"
)

OUTPUT_DIR = (
    ROOT / "experiments" / "model_comparison"
)

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

CLASSES = [1, 2, 3, 4]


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


def load_and_validate():

    print("Loading prediction files...")

    rf = pd.read_csv(RF_PATH)
    gcn = pd.read_csv(GCN_PATH)

    print("\nRandom Forest columns:", rf.columns.tolist())
    print("GCN columns:", gcn.columns.tolist())

    print("\nRandom Forest model names:")
    print(rf["model"].unique())

    # Keep only Random Forest predictions.
    rf = rf[
        rf["model"].astype(str).str.contains(
            "random", case=False, regex=False
        )
    ].copy()

    required_rf = {
        "building_id", "region", "fold", "actual", "predicted"
    }

    required_gcn = {
        "building_id", "region", "fold", "actual", "predicted"
    }

    assert required_rf.issubset(rf.columns)
    assert required_gcn.issubset(gcn.columns)

    # Standardize region names to avoid capitalization mismatches.
    rf["region"] = rf["region"].astype(str).str.strip().str.lower()
    gcn["region"] = gcn["region"].astype(str).str.strip().str.lower()

    # Ensure fold numbers use the same data type.
    rf["fold"] = rf["fold"].astype(int)
    gcn["fold"] = gcn["fold"].astype(int)

    assert not rf["building_id"].duplicated().any(), (
        "Duplicate building IDs in Random Forest predictions"
    )

    assert not gcn["building_id"].duplicated().any(), (
        "Duplicate building IDs in GCN predictions"
    )

    assert len(rf) == 30122, (
        f"Expected 30122 RF predictions, found {len(rf)}"
    )

    assert len(gcn) == 30122, (
        f"Expected 30122 GCN predictions, found {len(gcn)}"
    )

    # Merge by building ID to guarantee identical test samples.
    merged = rf[
        ["building_id", "region", "fold", "actual", "predicted"]
    ].rename(columns={
        "predicted": "rf_predicted"
    })

    merged = merged.merge(
        gcn[
            ["building_id", "region", "fold", "actual", "predicted"]
        ].rename(columns={
            "predicted": "gcn_predicted",
            "actual": "gcn_actual",
            "fold": "gcn_fold",
            "region": "gcn_region",
        }),
        on="building_id",
        how="outer",
        indicator=True
    )

    assert (merged["_merge"] == "both").all(), (
        "The models do not predict exactly the same buildings"
    )

    assert (merged["actual"] == merged["gcn_actual"]).all(), (
        "Actual labels differ between models"
    )

    assert (merged["region"] == merged["gcn_region"]).all(), (
        "Region assignments differ"
    )

    assert (merged["fold"] == merged["gcn_fold"]).all(), (
        "Fold assignments differ"
    )

    merged.drop(
        columns=[
            "_merge", "gcn_actual",
            "gcn_fold", "gcn_region"
        ],
        inplace=True
    )

    print("\nPrediction alignment: PASSED")
    print("Matched buildings:", len(merged))
    print("Random Forest predictions:", len(rf))
    print("GCN predictions:", len(gcn))

    return merged


def main():

    print("=" * 75)
    print("SEISMOTWIN: GCN VS RANDOM FOREST")
    print("=" * 75)

    data = load_and_validate()

    # --------------------------------------------------------
    # 1. Fold-level comparison
    # --------------------------------------------------------

    fold_records = []

    for region in sorted(data["region"].unique()):

        for fold in sorted(
            data[data["region"] == region]["fold"].unique()
        ):

            subset = data[
                (data["region"] == region) &
                (data["fold"] == fold)
            ]

            for model_name, prediction_column in [
                ("RandomForest", "rf_predicted"),
                ("GCN", "gcn_predicted"),
            ]:

                metrics = calculate_metrics(
                    subset["actual"],
                    subset[prediction_column]
                )

                metrics.update({
                    "region": region,
                    "fold": fold,
                    "model": model_name,
                    "test_nodes": len(subset),
                })

                fold_records.append(metrics)

    fold_df = pd.DataFrame(fold_records)

    # --------------------------------------------------------
    # 2. Pooled regional and overall metrics
    # --------------------------------------------------------

    pooled_records = []

    groups = [
        ("OVERALL", data)
    ]

    for region in sorted(data["region"].unique()):

        groups.append((
            region,
            data[data["region"] == region]
        ))

    for group_name, subset in groups:

        for model_name, prediction_column in [
            ("RandomForest", "rf_predicted"),
            ("GCN", "gcn_predicted"),
        ]:

            metrics = calculate_metrics(
                subset["actual"],
                subset[prediction_column]
            )

            metrics.update({
                "region": group_name,
                "model": model_name,
                "test_nodes": len(subset),
            })

            pooled_records.append(metrics)

    pooled_df = pd.DataFrame(pooled_records)

    # --------------------------------------------------------
    # 3. Mean and standard deviation across folds
    # --------------------------------------------------------

    fold_summary = (
        fold_df
        .groupby(["region", "model"])
        .agg({
            "accuracy": ["mean", "std"],
            "balanced_accuracy": ["mean", "std"],
            "macro_f1": ["mean", "std"],
            "weighted_f1": ["mean", "std"],
        })
        .reset_index()
    )

    fold_summary.columns = [
        "_".join(
            str(part) for part in column if str(part)
        )
        if isinstance(column, tuple)
        else column
        for column in fold_summary.columns
    ]

    # --------------------------------------------------------
    # 4. Per-class performance
    # --------------------------------------------------------

    class_records = []

    for group_name, subset in groups:

        for model_name, prediction_column in [
            ("RandomForest", "rf_predicted"),
            ("GCN", "gcn_predicted"),
        ]:

            report = classification_report(
                subset["actual"],
                subset[prediction_column],
                labels=CLASSES,
                output_dict=True,
                zero_division=0
            )

            for class_label in CLASSES:

                class_metrics = report[str(class_label)]

                class_records.append({

                    "region": group_name,

                    "model": model_name,

                    "damage_class": class_label,

                    "precision": class_metrics["precision"],

                    "recall": class_metrics["recall"],

                    "f1_score": class_metrics["f1-score"],

                    "support": class_metrics["support"],

                })

    class_df = pd.DataFrame(class_records)

    # --------------------------------------------------------
    # 5. Prediction agreement
    # --------------------------------------------------------

    agreement_records = []

    for group_name, subset in groups:

        agreement = (
            subset["rf_predicted"] ==
            subset["gcn_predicted"]
        ).mean()

        agreement_records.append({

            "region": group_name,

            "prediction_agreement": agreement,

            "building_count": len(subset),

        })

    agreement_df = pd.DataFrame(agreement_records)

    # --------------------------------------------------------
    # 6. Save outputs
    # --------------------------------------------------------

    fold_path = OUTPUT_DIR / "fold_comparison.csv"

    pooled_path = OUTPUT_DIR / "pooled_comparison.csv"

    summary_path = OUTPUT_DIR / "fold_mean_std_comparison.csv"

    class_path = OUTPUT_DIR / "classwise_comparison.csv"

    agreement_path = OUTPUT_DIR / "prediction_agreement.csv"

    aligned_path = OUTPUT_DIR / "aligned_model_predictions.csv"

    fold_df.to_csv(fold_path, index=False)
    pooled_df.to_csv(pooled_path, index=False)
    fold_summary.to_csv(summary_path, index=False)
    class_df.to_csv(class_path, index=False)
    agreement_df.to_csv(agreement_path, index=False)
    data.to_csv(aligned_path, index=False)

    # --------------------------------------------------------
    # 7. Print results
    # --------------------------------------------------------

    print("\n" + "=" * 75)
    print("POOLED METRICS: SAME BUILDINGS")
    print("=" * 75)

    print(
        pooled_df[
            [
                "region",
                "model",
                "test_nodes",
                "accuracy",
                "balanced_accuracy",
                "macro_f1",
                "weighted_f1",
            ]
        ].to_string(index=False)
    )

    print("\n" + "=" * 75)
    print("FIVE-FOLD MEAN AND STANDARD DEVIATION")
    print("=" * 75)

    print(fold_summary.to_string(index=False))

    print("\n" + "=" * 75)
    print("CLASS-WISE F1 SCORES")
    print("=" * 75)

    print(
        class_df[
            ["region", "model", "damage_class", "f1_score", "support"]
        ].to_string(index=False)
    )

    print("\n" + "=" * 75)
    print("PREDICTION AGREEMENT")
    print("=" * 75)

    print(agreement_df.to_string(index=False))

    print("\nSaved comparison files:")
    print(fold_path)
    print(pooled_path)
    print(summary_path)
    print(class_path)
    print(agreement_path)
    print(aligned_path)

    print("\nMODEL COMPARISON COMPLETED.")


if __name__ == "__main__":
    main()
