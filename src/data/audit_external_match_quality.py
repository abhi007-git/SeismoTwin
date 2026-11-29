
from pathlib import Path

import numpy as np
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data" / "processed" / "external_matching"

microsoft_all = pd.read_csv(
    DATA_DIR / "microsoft_nurdagi_all_intersections.csv"
)

microsoft_strong = pd.read_csv(
    DATA_DIR / "microsoft_nurdagi_strong_matches.csv"
)

unosat = pd.read_csv(
    DATA_DIR / "unosat_jindires_point_matches.csv"
)


def heading(title):
    print("\n" + "=" * 75)
    print(title)
    print("=" * 75)


# ---------------------------------------------------------
# 1. MICROSOFT MATCH QUALITY
# ---------------------------------------------------------

heading("1. MICROSOFT MATCH QUALITY")

print("All intersection pairs:", len(microsoft_all))
print("Strong intersection pairs:", len(microsoft_strong))

print(
    "Unique Microsoft polygons in strong matches:",
    microsoft_strong["microsoft_id"].nunique()
)

print(
    "Unique master buildings in strong matches:",
    microsoft_strong["building_id"].nunique()
)

# Find Microsoft polygons matched to multiple buildings.
microsoft_duplicate_buildings = (
    microsoft_strong.groupby("microsoft_id")["building_id"]
    .nunique()
)

microsoft_duplicate_buildings = (
    microsoft_duplicate_buildings[
        microsoft_duplicate_buildings > 1
    ]
)

# Find master buildings matched to multiple Microsoft polygons.
building_duplicate_microsoft = (
    microsoft_strong.groupby("building_id")["microsoft_id"]
    .nunique()
)

building_duplicate_microsoft = (
    building_duplicate_microsoft[
        building_duplicate_microsoft > 1
    ]
)

print(
    "\nMicrosoft polygons with multiple strong building matches:",
    len(microsoft_duplicate_buildings)
)

print(
    "Master buildings with multiple strong Microsoft matches:",
    len(building_duplicate_microsoft)
)


# ---------------------------------------------------------
# 2. FIND MUTUAL BEST MATCHES
# ---------------------------------------------------------

heading("2. MUTUAL BEST MATCH ANALYSIS")

df = microsoft_all.copy()

# Highest overlap for each Microsoft polygon.
df["microsoft_best_overlap"] = (
    df.groupby("microsoft_id")["overlap_ratio"]
    .transform("max")
)

# Highest overlap for each master building.
df["building_best_overlap"] = (
    df.groupby("building_id")["overlap_ratio"]
    .transform("max")
)

# Is this pair the best match from both directions?
df["is_microsoft_best"] = np.isclose(
    df["overlap_ratio"],
    df["microsoft_best_overlap"],
    atol=1e-9
)

df["is_building_best"] = np.isclose(
    df["overlap_ratio"],
    df["building_best_overlap"],
    atol=1e-9
)

mutual_best = df[
    df["is_microsoft_best"] & df["is_building_best"]
].copy()

# Keep strong mutual matches only.
mutual_best_strong = mutual_best[
    mutual_best["overlap_ratio"] >= 0.80
].copy()

print("Mutual best candidate pairs:", len(mutual_best))
print("Mutual best pairs with overlap >= 80%:", len(mutual_best_strong))

print(
    "Unique Microsoft polygons in strong mutual matches:",
    mutual_best_strong["microsoft_id"].nunique()
)

print(
    "Unique master buildings in strong mutual matches:",
    mutual_best_strong["building_id"].nunique()
)

# Check whether ties still create multiple mutual-best pairs.
print(
    "Microsoft polygons with multiple mutual-best candidates:",
    (
        mutual_best_strong.groupby("microsoft_id")["building_id"]
        .nunique()
        .gt(1)
        .sum()
    )
)

print(
    "Master buildings with multiple mutual-best candidates:",
    (
        mutual_best_strong.groupby("building_id")["microsoft_id"]
        .nunique()
        .gt(1)
        .sum()
    )
)

# Save candidate matches for later review.
mutual_best_strong.to_csv(
    DATA_DIR / "microsoft_nurdagi_mutual_best_candidates.csv",
    index=False
)

print(
    "\nSaved:",
    DATA_DIR / "microsoft_nurdagi_mutual_best_candidates.csv"
)


# ---------------------------------------------------------
# 3. UNOSAT MATCH QUALITY
# ---------------------------------------------------------

heading("3. UNOSAT MATCH QUALITY")

print("Matched UNOSAT points:", len(unosat))

print(
    "Unique UNOSAT points:",
    unosat["unosat_id"].nunique()
)

print(
    "Unique master buildings:",
    unosat["building_id"].nunique()
)

points_per_building = (
    unosat.groupby("building_id")["unosat_id"]
    .nunique()
)

multiple_points = points_per_building[
    points_per_building > 1
]

print(
    "Buildings containing multiple UNOSAT points:",
    len(multiple_points)
)

print("\nUNOSAT assessment categories:")
print(unosat["main_damage"].value_counts(dropna=False))

print("\nExisting master damage labels:")
print(unosat["damage_lev"].value_counts(dropna=False))


# ---------------------------------------------------------
# 4. EXPLORATORY CATEGORY CROSS-TABULATION
# ---------------------------------------------------------

heading("4. UNOSAT CATEGORY VS MASTER LABEL")

cross_tab = pd.crosstab(
    unosat["main_damage"],
    unosat["damage_lev"],
    dropna=False
)

print(cross_tab)

cross_tab.to_csv(
    DATA_DIR / "unosat_vs_master_damage_crosstab.csv"
)

print(
    "\nSaved:",
    DATA_DIR / "unosat_vs_master_damage_crosstab.csv"
)


# ---------------------------------------------------------
# 5. COMPLETION
# ---------------------------------------------------------

heading("AUDIT COMPLETE")

print("No labels have been modified.")
print("No external damage categories have been transferred.")
print("All outputs preserve the original source information.")
