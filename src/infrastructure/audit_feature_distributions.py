
from pathlib import Path

import pandas as pd

ROOT = Path(r"C:\Projects\SeismoTwin")

DATA_PATH = ROOT / "data/processed/buildings_modeling.parquet"

OUTPUT_DIR = ROOT / "experiments/feature_distributions"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

FEATURES = [
    "dem_raw",
    "epicenter_raw",
    "fault_raw",
    "lithology_raw",
    "pgv_raw",
]


def main():

    df = pd.read_parquet(DATA_PATH)

    print("=" * 75)
    print("SEISMOTWIN: FEATURE TYPE AND DISTRIBUTION AUDIT")
    print("=" * 75)

    # 1. Overall feature characteristics
    print("\nOVERALL FEATURE CHARACTERISTICS")

    summary = df[FEATURES].describe().T

    summary["unique_values"] = [
        df[col].nunique() for col in FEATURES
    ]

    summary["dtype"] = [
        str(df[col].dtype) for col in FEATURES
    ]

    print(summary.to_string())

    summary.to_csv(
        OUTPUT_DIR / "overall_feature_summary.csv"
    )

    # 2. Unique values and frequencies
    print("\n" + "=" * 75)
    print("FEATURE VALUE COUNTS")
    print("=" * 75)

    for feature in FEATURES:

        print(f"\n{feature}")
        print("Unique values:", df[feature].nunique())

        print(
            df[feature]
            .value_counts()
            .head(15)
            .to_string()
        )

    # 3. Regional feature distributions by damage class
    for region, group in df.groupby("region"):

        print("\n" + "=" * 75)
        print(f"REGION: {region}")
        print("=" * 75)

        records = []

        for damage_class, class_group in group.groupby("damage_lev"):

            for feature in FEATURES:

                values = class_group[feature]

                records.append({
                    "region": region,
                    "damage_class": damage_class,
                    "feature": feature,
                    "count": len(values),
                    "mean": values.mean(),
                    "std": values.std(),
                    "q25": values.quantile(0.25),
                    "median": values.median(),
                    "q75": values.quantile(0.75),
                })

        regional_summary = pd.DataFrame(records)

        print(
            regional_summary.round(4).to_string(index=False)
        )

        regional_summary.to_csv(
            OUTPUT_DIR / f"{region.lower()}_class_feature_summary.csv",
            index=False,
        )

    print("\n" + "=" * 75)
    print("AUDIT COMPLETED")
    print("=" * 75)
    print("Results saved to:", OUTPUT_DIR)


if __name__ == "__main__":
    main()
