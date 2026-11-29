
from pathlib import Path

import pandas as pd


# ---------------------------------------------------------
# PATHS
# ---------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"

RASTER_PATH = PROCESSED_DIR / "buildings_raster_samples_raw.parquet"
EVIDENCE_PATH = PROCESSED_DIR / "buildings_external_evidence.parquet"

OUTPUT_PARQUET = PROCESSED_DIR / "buildings_modeling.parquet"
OUTPUT_CSV = PROCESSED_DIR / "buildings_modeling.csv"


# ---------------------------------------------------------
# LOAD DATASETS
# ---------------------------------------------------------

print("=" * 70)
print("BUILDING SEISMOTWIN MODELLING DATASET")
print("=" * 70)

raster_df = pd.read_parquet(RASTER_PATH)
evidence_df = pd.read_parquet(EVIDENCE_PATH)

print("\nLoaded raster records:", len(raster_df))
print("Loaded evidence records:", len(evidence_df))


# ---------------------------------------------------------
# VERIFY BUILDING IDENTIFIERS
# ---------------------------------------------------------

if raster_df["building_id"].duplicated().any():
    raise ValueError("Duplicate building IDs in raster dataset.")

if evidence_df["building_id"].duplicated().any():
    raise ValueError("Duplicate building IDs in evidence dataset.")

raster_ids = set(raster_df["building_id"])
evidence_ids = set(evidence_df["building_id"])

if raster_ids != evidence_ids:
    raise ValueError("Building IDs do not match between datasets.")

print("\nBuilding ID consistency: PASSED")


# ---------------------------------------------------------
# SELECT MODELLING COLUMNS
# ---------------------------------------------------------

feature_columns = [
    "dem_raw",
    "epicenter_raw",
    "fault_raw",
    "lithology_raw",
    "pgv_raw",
]

required_columns = [
    "building_id",
    "region",
    "damage_lev",
    "latitude",
    "longitude",
] + feature_columns

missing_columns = [
    col for col in required_columns
    if col not in raster_df.columns
]

if missing_columns:
    raise ValueError(
        f"Missing required columns: {missing_columns}"
    )

model_df = raster_df[required_columns].copy()


# ---------------------------------------------------------
# VALIDATE TARGET AND FEATURES
# ---------------------------------------------------------

if model_df["damage_lev"].isna().any():
    raise ValueError("Missing target labels detected.")

valid_labels = {1, 2, 3, 4}

if set(model_df["damage_lev"].unique()) != valid_labels:
    raise ValueError("Unexpected damage label values.")

if model_df[feature_columns].isna().any().any():
    raise ValueError("Missing feature values detected.")

if not model_df[feature_columns].apply(
    lambda column: pd.api.types.is_numeric_dtype(column)
).all():
    raise TypeError("All model features must be numeric.")

print("Target validation: PASSED")
print("Feature validation: PASSED")


# ---------------------------------------------------------
# SAVE DATASETS
# ---------------------------------------------------------

model_df.to_parquet(OUTPUT_PARQUET, index=False)
model_df.to_csv(OUTPUT_CSV, index=False)


# ---------------------------------------------------------
# FINAL REPORT
# ---------------------------------------------------------

print("\n" + "=" * 70)
print("MODELLING DATASET CREATED")
print("=" * 70)

print("\nShape:", model_df.shape)

print("\nColumns:")
print(model_df.columns.tolist())

print("\nDamage label distribution:")
print(model_df["damage_lev"].value_counts().sort_index())

print("\nRegion distribution:")
print(model_df["region"].value_counts())

print("\nFeature statistics:")
print(model_df[feature_columns].describe().to_string())

print("\nMissing values:")
print(model_df.isna().sum().to_string())

print("\nSaved files:")
print(OUTPUT_PARQUET)
print(OUTPUT_CSV)

print("\nALL MODELLING DATASET CHECKS PASSED.")
