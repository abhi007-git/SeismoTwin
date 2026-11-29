
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import chi2_contingency

ROOT = Path(__file__).resolve().parents[2]

MATCH_DIR = ROOT / "experiments" / "external_validation_spatial"
OUTPUT_DIR = ROOT / "experiments" / "external_building_level"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def association(data, external_column):

    table = pd.crosstab(
        data[external_column],
        data["damage_lev"]
    )

    values = table.to_numpy()

    if values.shape[0] < 2 or values.shape[1] < 2:
        return table, np.nan, np.nan

    chi2, p, dof, expected = chi2_contingency(
        values,
        correction=False
    )

    n = values.sum()

    v = np.sqrt(
        chi2 / (
            n * min(values.shape[0] - 1, values.shape[1] - 1)
        )
    )

    return table, v, p


# =========================================================
# 1. MICROSOFT: ONE RECORD PER BUILDING
# =========================================================

print("\n" + "=" * 70)
print("MICROSOFT BUILDING-LEVEL ANALYSIS")
print("=" * 70)

microsoft = pd.read_csv(
    OUTPUT_DIR.parent /
    "external_validation" /
    "microsoft_overlap_90_unambiguous.csv"
)

print("Input records:", len(microsoft))
print("Unique buildings:", microsoft["building_row"].nunique())

print("\nDuplicate building assignments:")
print(
    microsoft["building_row"]
    .value_counts()
    .loc[lambda x: x > 1]
)

# Keep the record with the highest external overlap.
microsoft_building = (
    microsoft.sort_values(
        "external_overlap_ratio",
        ascending=False
    )
    .drop_duplicates("building_row")
    .copy()
)

print("\nBuilding-level records:", len(microsoft_building))

table, v, p = association(
    microsoft_building,
    "damaged"
)

print("\nMicrosoft building-level cross-tabulation:")
print(table)

print("Cramer's V:", v)
print("Chi-square p-value:", p)

microsoft_building.to_csv(
    OUTPUT_DIR / "microsoft_building_level.csv",
    index=False
)


# =========================================================
# 2. UNOSAT: EXACT MATCHES
# =========================================================

print("\n" + "=" * 70)
print("UNOSAT EXACT BUILDING-LEVEL ANALYSIS")
print("=" * 70)

unosat = pd.read_csv(
    MATCH_DIR / "unosat_jindires_point_in_building.csv"
)

print("Input records:", len(unosat))
print("Unique buildings:", unosat["building_row"].nunique())

duplicate_counts = (
    unosat.groupby("building_row")
    .size()
    .rename("assessment_count")
)

print("\nBuildings with multiple assessments:")
print((duplicate_counts > 1).sum())

print("\nAssessment count distribution:")
print(duplicate_counts.value_counts().sort_index())



# =========================================================
# CORRECTED UNOSAT BUILDING-LEVEL AGGREGATION
# =========================================================

# First verify that the primary damage label is consistent
# across all assessment records for each building.

primary_label_counts = (
    unosat.groupby("building_row")["damage_lev"]
    .nunique()
)

inconsistent_primary = primary_label_counts[
    primary_label_counts > 1
]

print(
    "\nBuildings with inconsistent primary damage labels:",
    len(inconsistent_primary)
)

if len(inconsistent_primary) > 0:
    print(inconsistent_primary)
    raise ValueError(
        "Primary damage labels differ within buildings. "
        "Investigate before aggregation."
    )


# Aggregate only the external assessment label.
# Preserve ties rather than silently choosing a category.

def aggregate_external_assessments(group):

    counts = group["Main_Dmg"].value_counts()

    maximum = counts.max()

    winners = sorted(
        counts[counts == maximum].index.astype(str)
    )

    if len(winners) == 1:
        aggregated_label = winners[0]
        has_tie = False
    else:
        aggregated_label = "Conflicting"
        has_tie = True

    return pd.Series({
        "Main_Dmg": aggregated_label,
        "damage_lev": group["damage_lev"].iloc[0],
        "assessment_count": len(group),
        "has_external_label_conflict": has_tie,
        "original_external_labels": " | ".join(
            sorted(group["Main_Dmg"].astype(str).unique())
        )
    })


unosat_building = (
    unosat.groupby("building_row")
    .apply(aggregate_external_assessments)
    .reset_index()
)

print("\nBuilding-level records:", len(unosat_building))

print("\nExternal label conflict count:")
print(
    unosat_building[
        "has_external_label_conflict"
    ].value_counts()
)

# Main analysis excludes tied assessments.
unosat_clean = unosat_building[
    ~unosat_building["has_external_label_conflict"]
].copy()

print(
    "\nUnambiguous building-level records:",
    len(unosat_clean)
)

table, v, p = association(
    unosat_clean,
    "Main_Dmg"
)

print("\nCorrected UNOSAT building-level cross-tabulation:")
print(table)

print("Cramer's V:", v)
print("Chi-square p-value:", p)

unosat_building.to_csv(
    OUTPUT_DIR / "unosat_building_level_all.csv",
    index=False
)

unosat_clean.to_csv(
    OUTPUT_DIR / "unosat_building_level_unambiguous.csv",
    index=False
)




# =========================================================
# 3. SAVE COMPARISON SUMMARY
# =========================================================

microsoft_v = association(
    microsoft_building,
    "damaged"
)[1]

microsoft_p = association(
    microsoft_building,
    "damaged"
)[2]

unosat_v = association(
    unosat_clean,
    "Main_Dmg"
)[1]

unosat_p = association(
    unosat_clean,
    "Main_Dmg"
)[2]

summary = pd.DataFrame([
    {
        "dataset": "Microsoft_Nurdagi",
        "record_level_n": len(microsoft),
        "building_level_n": len(microsoft_building),
        "building_level_cramers_v": microsoft_v,
        "building_level_p_value": microsoft_p
    },
    {
        "dataset": "UNOSAT_Jindires_Exact_Unambiguous",
        "record_level_n": len(unosat),
        "building_level_n": len(unosat_clean),
        "building_level_cramers_v": unosat_v,
        "building_level_p_value": unosat_p
    }
])

summary.to_csv(
    OUTPUT_DIR / "building_level_association_summary.csv",
    index=False
)

print("\n" + "=" * 70)
print("BUILDING-LEVEL AUDIT COMPLETED")
print("=" * 70)

print(summary.to_string(index=False))

print("\nReports saved to:", OUTPUT_DIR)
