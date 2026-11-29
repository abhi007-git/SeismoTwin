
from pathlib import Path

import geopandas as gpd
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[2]
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"


def inspect_dataset(name, path):
    print("\n" + "=" * 80)
    print(name)
    print("=" * 80)

    df = pd.read_parquet(path)

    print("\nShape:")
    print(df.shape)

    print("\nColumns:")
    print(df.columns.tolist())

    print("\nData types:")
    print(df.dtypes.to_string())

    print("\nFirst 5 records:")
    print(df.head().to_string(index=False))

    print("\nMissing values:")
    print(df.isna().sum().to_string())

    print("\nUnique building IDs:", df["building_id"].nunique())

    if "region" in df.columns:
        print("\nRegion distribution:")
        print(df["region"].value_counts().to_string())

    if "damage_lev" in df.columns:
        print("\nDamage label distribution:")
        print(df["damage_lev"].value_counts().sort_index().to_string())

    return df


# ---------------------------------------------------------
# 1. RAW RASTER SAMPLE DATASET
# ---------------------------------------------------------

raster_df = inspect_dataset(
    "RAW RASTER SAMPLE DATASET",
    PROCESSED_DIR / "buildings_raster_samples_raw.parquet"
)


# ---------------------------------------------------------
# 2. CONSOLIDATED EXTERNAL EVIDENCE DATASET
# ---------------------------------------------------------

evidence_df = inspect_dataset(
    "CONSOLIDATED EXTERNAL EVIDENCE DATASET",
    PROCESSED_DIR / "buildings_external_evidence.parquet"
)


# ---------------------------------------------------------
# 3. BUILDING ID CONSISTENCY
# ---------------------------------------------------------

print("\n" + "=" * 80)
print("BUILDING ID CONSISTENCY")
print("=" * 80)

raster_ids = set(raster_df["building_id"])
evidence_ids = set(evidence_df["building_id"])

print("Raster dataset IDs:", len(raster_ids))
print("Evidence dataset IDs:", len(evidence_ids))
print("IDs in both datasets:", len(raster_ids & evidence_ids))
print("Only in raster dataset:", len(raster_ids - evidence_ids))
print("Only in evidence dataset:", len(evidence_ids - raster_ids))

print("\nAll inspections completed.")
