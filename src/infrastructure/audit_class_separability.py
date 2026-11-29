
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.feature_selection import mutual_info_classif
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import pairwise_distances


ROOT = Path(r"C:\Projects\SeismoTwin")

DATA_PATH = ROOT / "data/processed/buildings_modeling.parquet"

OUTPUT_DIR = ROOT / "experiments/class_separability"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

FEATURES = [
    "dem_raw",
    "epicenter_raw",
    "fault_raw",
    "lithology_raw",
    "pgv_raw",
]

TARGET = "damage_lev"


def main():

    df = pd.read_parquet(DATA_PATH)

    print("=" * 75)
    print("SEISMOTWIN: CLASS SEPARABILITY AUDIT")
    print("=" * 75)

    # --------------------------------------------------
    # 1. DATA VALIDATION
    # --------------------------------------------------

    print("\nDataset shape:", df.shape)

    if df[FEATURES + [TARGET]].isnull().any().any():
        raise ValueError("Missing values detected!")

    print("\nClass distribution:")
    print(df[TARGET].value_counts().sort_index())

    # --------------------------------------------------
    # 2. FEATURE STATISTICS BY CLASS
    # --------------------------------------------------

    print("\n" + "=" * 75)
    print("FEATURE MEANS BY DAMAGE CLASS")
    print("=" * 75)

    means = df.groupby(TARGET)[FEATURES].mean()
    print(means.round(4).to_string())

    means.to_csv(OUTPUT_DIR / "feature_means_by_class.csv")

    print("\n" + "=" * 75)
    print("FEATURE MEDIANS BY DAMAGE CLASS")
    print("=" * 75)

    medians = df.groupby(TARGET)[FEATURES].median()
    print(medians.round(4).to_string())

    medians.to_csv(OUTPUT_DIR / "feature_medians_by_class.csv")

    # --------------------------------------------------
    # 3. CLASS-WISE FEATURE SPREAD
    # --------------------------------------------------

    spread = df.groupby(TARGET)[FEATURES].agg(
        ["mean", "std", "median", "min", "max"]
    )

    spread.to_csv(OUTPUT_DIR / "feature_spread_by_class.csv")

    # --------------------------------------------------
    # 4. MUTUAL INFORMATION
    # --------------------------------------------------

    X = df[FEATURES].to_numpy()
    y = df[TARGET].to_numpy()

    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    mi = mutual_info_classif(
        X_scaled,
        y,
        random_state=42,
        n_neighbors=5,
    )

    mi_df = pd.DataFrame({
        "feature": FEATURES,
        "mutual_information": mi,
    }).sort_values(
        "mutual_information",
        ascending=False,
    )

    print("\n" + "=" * 75)
    print("FEATURE MUTUAL INFORMATION")
    print("=" * 75)

    print(mi_df.round(6).to_string(index=False))

    mi_df.to_csv(
        OUTPUT_DIR / "feature_mutual_information.csv",
        index=False,
    )

    # --------------------------------------------------
    # 5. REGION-WISE CLASS DISTRIBUTION
    # --------------------------------------------------

    regional = pd.crosstab(
        df["region"],
        df[TARGET],
        normalize="index",
    ) * 100

    print("\n" + "=" * 75)
    print("REGIONAL CLASS DISTRIBUTION (%)")
    print("=" * 75)

    print(regional.round(2).to_string())

    regional.to_csv(
        OUTPUT_DIR / "regional_class_distribution.csv"
    )

    # --------------------------------------------------
    # 6. OUTPUT SUMMARY
    # --------------------------------------------------

    print("\n" + "=" * 75)
    print("AUDIT COMPLETED")
    print("=" * 75)

    print("Mutual information ranking:")
    print(mi_df.to_string(index=False))

    print("\nSaved results to:")
    print(OUTPUT_DIR)


if __name__ == "__main__":
    main()
