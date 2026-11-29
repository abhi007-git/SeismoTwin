
from pathlib import Path

import pandas as pd
from sklearn.feature_selection import mutual_info_classif
from sklearn.preprocessing import StandardScaler


ROOT = Path(r"C:\Projects\SeismoTwin")

DATA_PATH = ROOT / "data/processed/buildings_modeling.parquet"

OUTPUT_DIR = ROOT / "experiments/regional_feature_separability"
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
    print("SEISMOTWIN: REGIONAL FEATURE SEPARABILITY")
    print("=" * 75)

    results = []

    for region, group in df.groupby("region"):

        X = group[FEATURES].to_numpy()
        y = group[TARGET].to_numpy()

        scaler = StandardScaler()
        X_scaled = scaler.fit_transform(X)

        mi = mutual_info_classif(
            X_scaled,
            y,
            random_state=42,
            n_neighbors=5,
        )

        print("\n" + "=" * 75)
        print(f"REGION: {region}")
        print("=" * 75)

        print("Buildings:", len(group))
        print("\nClass counts:")
        print(group[TARGET].value_counts().sort_index())

        region_results = pd.DataFrame({
            "region": region,
            "feature": FEATURES,
            "mutual_information": mi,
            "building_count": len(group),
        }).sort_values(
            "mutual_information",
            ascending=False,
        )

        print("\nRegional feature ranking:")
        print(
            region_results[
                ["feature", "mutual_information"]
            ].round(6).to_string(index=False)
        )

        results.append(region_results)

    final = pd.concat(results, ignore_index=True)

    final.to_csv(
        OUTPUT_DIR / "regional_mutual_information.csv",
        index=False,
    )

    pivot = final.pivot(
        index="feature",
        columns="region",
        values="mutual_information",
    )

    print("\n" + "=" * 75)
    print("CROSS-REGION FEATURE COMPARISON")
    print("=" * 75)
    print(pivot.round(6).to_string())

    pivot.to_csv(
        OUTPUT_DIR / "cross_region_feature_comparison.csv"
    )

    print("\nAudit completed.")
    print("Results saved to:", OUTPUT_DIR)


if __name__ == "__main__":
    main()
