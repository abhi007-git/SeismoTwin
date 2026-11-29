
from pathlib import Path

import pandas as pd

from sklearn.metrics import (
    precision_recall_fscore_support,
)


ROOT = Path(__file__).resolve().parents[2]

RF_PATH = (
    ROOT / "experiments" / "spatial_block"
    / "spatial_block_predictions.csv"
)

MLP_PATH = (
    ROOT / "experiments" / "spatial_mlp_50m"
    / "mlp_predictions.csv"
)

GCN_PATH = (
    ROOT / "experiments" / "spatial_gcn_50m"
    / "gcn_predictions.csv"
)

OUTPUT_DIR = ROOT / "experiments" / "model_comparison"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

CLASSES = [1, 2, 3, 4]


def load_predictions():

    rf = pd.read_csv(RF_PATH)
    mlp = pd.read_csv(MLP_PATH)
    gcn = pd.read_csv(GCN_PATH)

    # Keep only Random Forest predictions.
    rf = rf[
        rf["model"].astype(str).str.contains(
            "random", case=False, na=False
        )
    ].copy()

    rf["model_name"] = "RandomForest"

    mlp["model_name"] = "MLP"
    gcn["model_name"] = "GCN"

    datasets = []

    for df in [rf, mlp, gcn]:

        df["region"] = (
            df["region"].astype(str).str.strip().str.lower()
        )

        df["actual"] = df["actual"].astype(int)
        df["predicted"] = df["predicted"].astype(int)

        if len(df) != 30122:
            raise ValueError(
                f"{df['model_name'].iloc[0]} has "
                f"{len(df)} predictions instead of 30122"
            )

        datasets.append(df)

    return datasets


def audit_dataset(df):

    model_name = df["model_name"].iloc[0]

    records = []

    for region in ["OVERALL"] + sorted(
        df["region"].unique()
    ):

        if region == "OVERALL":
            subset = df
        else:
            subset = df[df["region"] == region]

        actual = subset["actual"].to_numpy()
        predicted = subset["predicted"].to_numpy()

        precision, recall, f1, support = (
            precision_recall_fscore_support(
                actual,
                predicted,
                labels=CLASSES,
                zero_division=0
            )
        )

        for i, damage_class in enumerate(CLASSES):

            actual_count = int(
                (actual == damage_class).sum()
            )

            predicted_count = int(
                (predicted == damage_class).sum()
            )

            records.append({

                "model": model_name,
                "region": region,

                "damage_class": damage_class,

                "actual_count": actual_count,
                "predicted_count": predicted_count,

                "actual_percentage": (
                    actual_count / len(subset) * 100
                ),

                "predicted_percentage": (
                    predicted_count / len(subset) * 100
                ),

                "precision": precision[i],
                "recall": recall[i],
                "f1_score": f1[i],

                "support": int(support[i])
            })

    return records


def main():

    print("=" * 76)
    print("SEISMOTWIN: THREE-MODEL CLASS PREDICTION AUDIT")
    print("=" * 76)

    datasets = load_predictions()

    print("\nAll three models contain 30,122 predictions.")

    all_records = []

    for df in datasets:

        records = audit_dataset(df)
        all_records.extend(records)

    results = pd.DataFrame(all_records)

    output_path = (
        OUTPUT_DIR / "three_model_prediction_audit.csv"
    )

    results.to_csv(output_path, index=False)

    # --------------------------------------------------------
    # OVERALL CLASS DISTRIBUTION
    # --------------------------------------------------------

    overall = results[
        results["region"] == "OVERALL"
    ]

    print("\n" + "=" * 76)
    print("OVERALL CLASS PREDICTION DISTRIBUTION")
    print("=" * 76)

    print(
        overall[
            [
                "model",
                "damage_class",
                "actual_count",
                "predicted_count",
                "actual_percentage",
                "predicted_percentage",
                "precision",
                "recall",
                "f1_score"
            ]
        ].to_string(index=False)
    )

    # --------------------------------------------------------
    # REGIONAL PREDICTION DISTRIBUTION
    # --------------------------------------------------------

    print("\n" + "=" * 76)
    print("REGIONAL CLASS PREDICTION DISTRIBUTION")
    print("=" * 76)

    regional = results[
        results["region"] != "OVERALL"
    ]

    print(
        regional[
            [
                "model",
                "region",
                "damage_class",
                "actual_count",
                "predicted_count",
                "recall",
                "f1_score"
            ]
        ].to_string(index=False)
    )

    print("\n" + "=" * 76)
    print("SAVED AUDIT")
    print("=" * 76)

    print(output_path)

    print("\nTHREE-MODEL PREDICTION AUDIT COMPLETED.")


if __name__ == "__main__":
    main()
