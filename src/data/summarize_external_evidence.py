
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data" / "processed" / "external_matching"

microsoft = pd.read_csv(
    DATA_DIR / "microsoft_nurdagi_mutual_best_candidates.csv"
)

unosat = pd.read_csv(
    DATA_DIR / "unosat_jindires_point_matches.csv"
)


def heading(title):
    print("\n" + "=" * 75)
    print(title)
    print("=" * 75)


def save_and_print(table, filename):
    print(table.to_string())
    table.to_csv(DATA_DIR / filename)
    print("\nSaved:", DATA_DIR / filename)


# ---------------------------------------------------------
# 1. MICROSOFT: BINARY DAMAGE FLAG VS MASTER LABEL
# ---------------------------------------------------------

heading("1. MICROSOFT BINARY DAMAGE FLAG VS MASTER LABEL")

print("Candidate matches:", len(microsoft))
print("Unique buildings:", microsoft["building_id"].nunique())

binary_counts = pd.crosstab(
    microsoft["microsoft_damaged"],
    microsoft["master_damage_lev"]
)

save_and_print(
    binary_counts,
    "microsoft_binary_damage_vs_master.csv"
)

print("\nRow percentages:")
binary_percentages = pd.crosstab(
    microsoft["microsoft_damaged"],
    microsoft["master_damage_lev"],
    normalize="index"
) * 100

save_and_print(
    binary_percentages.round(2),
    "microsoft_binary_damage_percentages.csv"
)


# ---------------------------------------------------------
# 2. MICROSOFT: NUMERICAL SCORE VS MASTER LABEL
# ---------------------------------------------------------

heading("2. MICROSOFT NUMERICAL SCORE VS MASTER LABEL")

score_summary = (
    microsoft.groupby("master_damage_lev")["microsoft_dmg"]
    .agg(["count", "mean", "median", "std", "min", "max"])
    .round(4)
)

save_and_print(
    score_summary,
    "microsoft_score_by_master_label.csv"
)

print("\nMicrosoft score distribution:")
print(microsoft["microsoft_dmg"].describe().round(4))


# ---------------------------------------------------------
# 3. UNOSAT: CATEGORY VS MASTER LABEL
# ---------------------------------------------------------

heading("3. UNOSAT CATEGORY VS MASTER LABEL")

print("Matched UNOSAT points:", len(unosat))
print("Unique buildings:", unosat["building_id"].nunique())

unosat_counts = pd.crosstab(
    unosat["main_damage"],
    unosat["damage_lev"]
)

save_and_print(
    unosat_counts,
    "unosat_category_vs_master_counts.csv"
)

print("\nRow percentages:")
unosat_percentages = pd.crosstab(
    unosat["main_damage"],
    unosat["damage_lev"],
    normalize="index"
) * 100

save_and_print(
    unosat_percentages.round(2),
    "unosat_category_vs_master_percentages.csv"
)


# ---------------------------------------------------------
# 4. UNOSAT: BUILDING-LEVEL DUPLICATE CHECK
# ---------------------------------------------------------

heading("4. UNOSAT BUILDING-LEVEL DUPLICATE CHECK")

points_per_building = (
    unosat.groupby("building_id")["unosat_id"]
    .nunique()
)

print("Unique matched buildings:", len(points_per_building))
print("Buildings with multiple points:", (points_per_building > 1).sum())
print("Maximum points in one building:", points_per_building.max())

print("\nPoints per building distribution:")
print(points_per_building.value_counts().sort_index())


# ---------------------------------------------------------
# 5. FINAL SUMMARY
# ---------------------------------------------------------

heading("5. EXTERNAL EVIDENCE SUMMARY")

print("Microsoft one-to-one candidate matches:", len(microsoft))
print("Microsoft unique master buildings:", microsoft["building_id"].nunique())
print("UNOSAT matched points:", len(unosat))
print("UNOSAT unique master buildings:", unosat["building_id"].nunique())

print("\nNo labels were modified.")
print("No source categories were mapped to damage_lev.")
print("This analysis is exploratory, not a validation study.")
