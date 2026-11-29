
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import chi2_contingency


# ============================================================
# CONFIGURATION
# ============================================================

ROOT = Path(__file__).resolve().parents[2]

MATCH_DIR = ROOT / "experiments" / "external_validation_spatial"
OUTPUT_DIR = ROOT / "experiments" / "external_validation"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


# ============================================================
# STATISTICAL HELPER
# ============================================================

def calculate_association(table):
    """
    Calculate chi-square association and Cramer's V.

    These are nominal association measures.
    They do not assume that damage_lev is ordinal.
    """

    table = table.copy()

    if table.empty:
        return {
            "chi2": np.nan,
            "p_value": np.nan,
            "cramers_v": np.nan,
            "degrees_of_freedom": np.nan
        }

    values = table.to_numpy()

    # Remove completely empty rows and columns.
    values = values[
        values.sum(axis=1) > 0
    ]

    values = values[
        :, values.sum(axis=0) > 0
    ]

    if values.shape[0] < 2 or values.shape[1] < 2:
        return {
            "chi2": np.nan,
            "p_value": np.nan,
            "cramers_v": np.nan,
            "degrees_of_freedom": np.nan
        }

    chi2, p_value, dof, expected = chi2_contingency(
        values,
        correction=False
    )

    n = values.sum()

    denominator = min(
        values.shape[0] - 1,
        values.shape[1] - 1
    )

    cramers_v = np.sqrt(
        chi2 / (n * denominator)
    )

    return {
        "chi2": chi2,
        "p_value": p_value,
        "cramers_v": cramers_v,
        "degrees_of_freedom": dof
    }


def save_crosstab(data, external_column, filename):
    """
    Generate and save an external-label vs primary-label
    cross-tabulation.
    """

    table = pd.crosstab(
        data[external_column],
        data["damage_lev"],
        margins=True
    )

    table.to_csv(OUTPUT_DIR / filename)

    return table


def append_association(
    results,
    dataset,
    confidence_group,
    data,
    external_column
):
    table = pd.crosstab(
        data[external_column],
        data["damage_lev"]
    )

    stats = calculate_association(table)

    results.append({
        "dataset": dataset,
        "confidence_group": confidence_group,
        "records": len(data),
        "unique_buildings": data["building_row"].nunique(),
        **stats
    })


# ============================================================
# LOAD DATA
# ============================================================

print("\nLoading external validation datasets...")

microsoft_best = pd.read_csv(
    MATCH_DIR / "microsoft_nurdagi_best_matches.csv"
)

microsoft_pairs = pd.read_csv(
    MATCH_DIR / "microsoft_nurdagi_intersections.csv"
)

unosat_exact = pd.read_csv(
    MATCH_DIR / "unosat_jindires_point_in_building.csv"
)

unosat_nearest = pd.read_csv(
    MATCH_DIR / "unosat_jindires_nearest_buildings_50m.csv"
)

print("Microsoft best matches:", len(microsoft_best))
print("Microsoft intersection pairs:", len(microsoft_pairs))
print("UNOSAT exact matches:", len(unosat_exact))
print("UNOSAT nearest matches:", len(unosat_nearest))


# ============================================================
# 1. MICROSOFT: MULTIPLE INTERSECTION AUDIT
# ============================================================

print("\n" + "=" * 75)
print("1. MICROSOFT MULTIPLE-INTERSECTION AUDIT")
print("=" * 75)

intersection_counts = (
    microsoft_pairs.groupby("external_id")["building_row"]
    .nunique()
    .rename("intersecting_building_count")
    .reset_index()
)

print("\nIntersection count distribution:")
print(
    intersection_counts["intersecting_building_count"]
    .value_counts()
    .sort_index()
)

print(
    "\nExternal polygons intersecting multiple buildings:",
    (intersection_counts["intersecting_building_count"] > 1).sum()
)

intersection_counts.to_csv(
    OUTPUT_DIR / "microsoft_intersection_counts.csv",
    index=False
)

# Add multiple-intersection information to the best matches.
microsoft = microsoft_best.merge(
    intersection_counts,
    on="external_id",
    how="left",
    validate="one_to_one"
)

microsoft["intersecting_building_count"] = (
    microsoft["intersecting_building_count"].fillna(0).astype(int)
)

# The selected best match is still a single building.
# This flag identifies external polygons with competing
# spatial intersections.
microsoft["ambiguous_intersection"] = (
    microsoft["intersecting_building_count"] > 1
)


# ============================================================
# 2. MICROSOFT: CONFIDENCE-BASED EVALUATION
# ============================================================

print("\n" + "=" * 75)
print("2. MICROSOFT CONFIDENCE-BASED EVALUATION")
print("=" * 75)

microsoft_thresholds = [0.75, 0.90, 0.95]

microsoft_results = []
association_results = []

for threshold in microsoft_thresholds:

    # Filter using the external polygon overlap ratio.
    selected = microsoft[
        microsoft["external_overlap_ratio"] >= threshold
    ].copy()

    # Primary analysis excludes polygons intersecting
    # more than one building.
    unambiguous = selected[
        ~selected["ambiguous_intersection"]
    ].copy()

    # Save all selected matches and unambiguous matches.
    selected.to_csv(
        OUTPUT_DIR /
        f"microsoft_overlap_{int(threshold * 100)}_all.csv",
        index=False
    )

    unambiguous.to_csv(
        OUTPUT_DIR /
        f"microsoft_overlap_{int(threshold * 100)}_unambiguous.csv",
        index=False
    )

    print(f"\nOverlap threshold: {threshold:.0%}")

    print("All selected records:", len(selected))

    print(
        "Multiple-intersection records:",
        int(selected["ambiguous_intersection"].sum())
    )

    print("Unambiguous records:", len(unambiguous))

    print(
        "Unique buildings in unambiguous set:",
        unambiguous["building_row"].nunique()
    )

    # Cross-tabulation for all selected records.
    all_table = save_crosstab(
        selected,
        "damaged",
        f"microsoft_{int(threshold * 100)}_all_crosstab.csv"
    )

    # Cross-tabulation excluding ambiguous intersections.
    clean_table = save_crosstab(
        unambiguous,
        "damaged",
        f"microsoft_{int(threshold * 100)}_unambiguous_crosstab.csv"
    )

    print("\nUnambiguous cross-tabulation:")
    print(clean_table)

    stats = calculate_association(
        pd.crosstab(
            unambiguous["damaged"],
            unambiguous["damage_lev"]
        )
    )

    microsoft_results.append({
        "overlap_threshold": threshold,
        "all_records": len(selected),
        "ambiguous_records": int(
            selected["ambiguous_intersection"].sum()
        ),
        "unambiguous_records": len(unambiguous),
        "unique_buildings": unambiguous["building_row"].nunique(),
        **stats
    })

    append_association(
        association_results,
        "Microsoft_Nurdagi",
        f"overlap_{int(threshold * 100)}_unambiguous",
        unambiguous,
        "damaged"
    )


# Save Microsoft results.
pd.DataFrame(microsoft_results).to_csv(
    OUTPUT_DIR / "microsoft_confidence_results.csv",
    index=False
)


# ============================================================
# 3. UNOSAT: MATCH CONFIDENCE GROUPS
# ============================================================

print("\n" + "=" * 75)
print("3. UNOSAT CONFIDENCE-BASED EVALUATION")
print("=" * 75)

distance_column = "nearest_distance_m"

required_columns = [
    distance_column,
    "Main_Dmg",
    "damage_lev",
    "building_row"
]

for column in required_columns:
    if column not in unosat_nearest.columns:
        raise ValueError(
            f"Required UNOSAT column missing: {column}"
        )

# Make three mutually exclusive groups.
unosat_nearest["match_confidence"] = np.select(
    [
        unosat_nearest[distance_column] <= 0.001,
        unosat_nearest[distance_column] <= 3.0,
    ],
    [
        "exact",
        "near_0_to_3m"
    ],
    default="lower_confidence"
)

unosat_groups = {
    "exact": unosat_nearest[
        unosat_nearest["match_confidence"] == "exact"
    ].copy(),

    "near_0_to_3m": unosat_nearest[
        unosat_nearest["match_confidence"] == "near_0_to_3m"
    ].copy(),

    "lower_confidence": unosat_nearest[
        unosat_nearest["match_confidence"] == "lower_confidence"
    ].copy()
}

unosat_results = []

for group_name, data in unosat_groups.items():

    print(f"\nUNOSAT group: {group_name}")

    print("Records:", len(data))
    print("Unique buildings:", data["building_row"].nunique())

    print(
        "Mean distance:",
        round(data[distance_column].mean(), 4)
        if len(data) else np.nan
    )

    table = save_crosstab(
        data,
        "Main_Dmg",
        f"unosat_{group_name}_crosstab.csv"
    )

    print("\nCross-tabulation:")
    print(table)

    stats = calculate_association(
        pd.crosstab(
            data["Main_Dmg"],
            data["damage_lev"]
        )
    )

    unosat_results.append({
        "confidence_group": group_name,
        "records": len(data),
        "unique_buildings": data["building_row"].nunique(),
        "mean_distance_m": data[distance_column].mean(),
        "max_distance_m": data[distance_column].max(),
        **stats
    })

    append_association(
        association_results,
        "UNOSAT_Jindires",
        group_name,
        data,
        "Main_Dmg"
    )


pd.DataFrame(unosat_results).to_csv(
    OUTPUT_DIR / "unosat_confidence_results.csv",
    index=False
)


# ============================================================
# 4. UNOSAT: SAVE COMBINED MATCHED RECORDS
# ============================================================

unosat_nearest.to_csv(
    OUTPUT_DIR / "unosat_all_confidence_groups.csv",
    index=False
)


# ============================================================
# 5. COMBINED ASSOCIATION REPORT
# ============================================================

association_df = pd.DataFrame(association_results)

association_df.to_csv(
    OUTPUT_DIR / "external_label_association_results.csv",
    index=False
)


# ============================================================
# 6. FINAL SUMMARY
# ============================================================

print("\n" + "=" * 75)
print("FINAL EXTERNAL VALIDATION SUMMARY")
print("=" * 75)

print("\nMicrosoft results:")
print(pd.DataFrame(microsoft_results).to_string(index=False))

print("\nUNOSAT results:")
print(pd.DataFrame(unosat_results).to_string(index=False))

print("\nAssociation results:")
print(association_df.to_string(index=False))

print("\n" + "=" * 75)
print("EXTERNAL VALIDATION EXPERIMENT COMPLETED")
print("=" * 75)

print("\nReports saved to:")
print(OUTPUT_DIR)
