
from pathlib import Path

import geopandas as gpd
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[2]

PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
EXTERNAL_DIR = PROCESSED_DIR / "external_matching"


def heading(title):
    print("\n" + "=" * 75)
    print(title)
    print("=" * 75)


# ---------------------------------------------------------
# 1. LOAD SOURCE DATA
# ---------------------------------------------------------

heading("1. LOADING SOURCE DATA")

master = gpd.read_parquet(
    PROCESSED_DIR / "buildings_master.parquet"
)

microsoft = pd.read_csv(
    EXTERNAL_DIR / "microsoft_nurdagi_mutual_best_candidates.csv"
)

unosat = pd.read_csv(
    EXTERNAL_DIR / "unosat_jindires_point_matches.csv"
)

print("Master buildings:", len(master))
print("Microsoft candidate matches:", len(microsoft))
print("UNOSAT matched points:", len(unosat))


# ---------------------------------------------------------
# 2. VALIDATE IDENTIFIERS
# ---------------------------------------------------------

heading("2. VALIDATING IDENTIFIERS")

assert master["building_id"].is_unique, (
    "Master building IDs are not unique."
)

assert microsoft["building_id"].is_unique, (
    "Microsoft candidate building IDs are not unique."
)

assert microsoft["microsoft_id"].is_unique, (
    "Microsoft polygon IDs are not unique."
)

assert unosat["unosat_id"].is_unique, (
    "UNOSAT point IDs are not unique."
)

assert set(microsoft["building_id"]).issubset(
    set(master["building_id"])
), "Microsoft contains unknown building IDs."

assert set(unosat["building_id"]).issubset(
    set(master["building_id"])
), "UNOSAT contains unknown building IDs."

print("All identifier checks passed.")


# ---------------------------------------------------------
# 3. PREPARE MICROSOFT BUILDING-LEVEL EVIDENCE
# ---------------------------------------------------------

heading("3. PREPARING MICROSOFT EVIDENCE")

microsoft_evidence = microsoft[
    [
        "building_id",
        "microsoft_id",
        "microsoft_dmg",
        "microsoft_damaged",
        "overlap_ratio",
        "intersection_area_m2",
    ]
].copy()

microsoft_evidence["microsoft_matched"] = True

print("Microsoft evidence records:", len(microsoft_evidence))
print(
    "Unique Microsoft buildings:",
    microsoft_evidence["building_id"].nunique()
)


# ---------------------------------------------------------
# 4. AGGREGATE UNOSAT POINTS BY BUILDING
# ---------------------------------------------------------

heading("4. AGGREGATING UNOSAT EVIDENCE")

unosat["is_damage"] = (
    unosat["main_damage"] == "Damage"
).astype(int)

unosat["is_possible_damage"] = (
    unosat["main_damage"] == "Possible Damage"
).astype(int)

unosat_evidence = (
    unosat.groupby("building_id")
    .agg(
        unosat_point_count=("unosat_id", "nunique"),
        unosat_damage_points=("is_damage", "sum"),
        unosat_possible_damage_points=(
            "is_possible_damage",
            "sum"
        ),
        unosat_assessment_categories=(
            "main_damage",
            lambda values: "; ".join(sorted(set(values)))
        ),
        unosat_field_validation=(
            "field_valid",
            lambda values: "; ".join(sorted(set(values)))
        ),
    )
    .reset_index()
)

unosat_evidence["unosat_matched"] = True

print("UNOSAT matched buildings:", len(unosat_evidence))

print("\nAggregated UNOSAT evidence:")
print(
    unosat_evidence[
        [
            "unosat_point_count",
            "unosat_damage_points",
            "unosat_possible_damage_points",
        ]
    ].sum()
)


# ---------------------------------------------------------
# 5. MERGE EXTERNAL EVIDENCE WITH MASTER BUILDINGS
# ---------------------------------------------------------

heading("5. BUILDING CONSOLIDATED EVIDENCE DATASET")

evidence = master.merge(
    microsoft_evidence,
    on="building_id",
    how="left",
    validate="one_to_one"
)

evidence = evidence.merge(
    unosat_evidence,
    on="building_id",
    how="left",
    validate="one_to_one"
)

evidence["microsoft_matched"] = (
    evidence["microsoft_matched"]
    .fillna(False)
    .astype(bool)
)

evidence["unosat_matched"] = (
    evidence["unosat_matched"]
    .fillna(False)
    .astype(bool)
)

# Keep unmatched external evidence as missing.
# Do not convert missing evidence into a zero-damage assessment.

# Restore GeoDataFrame structure explicitly.
evidence = gpd.GeoDataFrame(
    evidence,
    geometry="geometry",
    crs=master.crs
)


# ---------------------------------------------------------
# 6. VALIDATE FINAL DATASET
# ---------------------------------------------------------

heading("6. VALIDATING FINAL DATASET")

print("Total buildings:", len(evidence))
print("Unique building IDs:", evidence["building_id"].nunique())

print(
    "Microsoft matched buildings:",
    evidence["microsoft_matched"].sum()
)

print(
    "UNOSAT matched buildings:",
    evidence["unosat_matched"].sum()
)

print(
    "Buildings matched by both sources:",
    (
        evidence["microsoft_matched"]
        & evidence["unosat_matched"]
    ).sum()
)

print(
    "Buildings with neither external match:",
    (
        ~evidence["microsoft_matched"]
        & ~evidence["unosat_matched"]
    ).sum()
)

assert len(evidence) == len(master)
assert evidence["building_id"].is_unique
assert evidence["damage_lev"].equals(master["damage_lev"])

assert evidence["microsoft_matched"].sum() == len(microsoft_evidence)
assert evidence["unosat_matched"].sum() == len(unosat_evidence)

print("\nOriginal damage labels preserved.")
print("No missing external evidence converted to zero damage.")


# ---------------------------------------------------------
# 7. SAVE OUTPUTS
# ---------------------------------------------------------

heading("7. SAVING CONSOLIDATED DATASET")

parquet_path = (
    PROCESSED_DIR / "buildings_external_evidence.parquet"
)

csv_path = (
    PROCESSED_DIR / "buildings_external_evidence.csv"
)

evidence.to_parquet(parquet_path, index=False)

# CSV stores geometry as WKT text.
csv_evidence = evidence.copy()
csv_evidence["geometry"] = csv_evidence.geometry.to_wkt()
csv_evidence.to_csv(csv_path, index=False)

print("Saved Parquet:", parquet_path)
print("Saved CSV:", csv_path)


# ---------------------------------------------------------
# 8. FINAL SUMMARY
# ---------------------------------------------------------

heading("EXTERNAL EVIDENCE DATASET COMPLETE")

print("Total records:", len(evidence))
print("Total columns:", len(evidence.columns))
print("CRS:", evidence.crs)

print("\nColumns:")
print(evidence.columns.tolist())

print("\nExternal evidence coverage:")
print(
    evidence[
        ["microsoft_matched", "unosat_matched"]
    ].sum()
)

print("\nDataset construction completed successfully.")
