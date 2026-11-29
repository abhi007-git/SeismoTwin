
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[2]
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
EXTERNAL_DIR = PROCESSED_DIR / "external_matching"

# Load all Nurdagi buildings.
master = pd.read_parquet(
    PROCESSED_DIR / "buildings_master.parquet"
)

nurdagi = master[
    master["region"] == "Nurdagi"
].copy()

# Load the conservative Microsoft candidate matches.
microsoft = pd.read_csv(
    EXTERNAL_DIR / "microsoft_nurdagi_mutual_best_candidates.csv"
)

matched_ids = set(microsoft["building_id"])

nurdagi["match_status"] = nurdagi["building_id"].isin(
    matched_ids
).map({
    True: "Matched",
    False: "Unmatched"
})


def heading(title):
    print("\n" + "=" * 75)
    print(title)
    print("=" * 75)


# ---------------------------------------------------------
# 1. MATCHED VS UNMATCHED BUILDING COUNTS
# ---------------------------------------------------------

heading("1. MATCHED VS UNMATCHED BUILDINGS")

print("Total Nurdagi buildings:", len(nurdagi))
print("Matched buildings:", (nurdagi["match_status"] == "Matched").sum())
print("Unmatched buildings:", (nurdagi["match_status"] == "Unmatched").sum())

print(
    "Matching coverage:",
    round(100 * len(matched_ids) / len(nurdagi), 2),
    "%"
)


# ---------------------------------------------------------
# 2. DAMAGE LABEL DISTRIBUTION
# ---------------------------------------------------------

heading("2. DAMAGE LABEL DISTRIBUTION")

label_counts = pd.crosstab(
    nurdagi["match_status"],
    nurdagi["damage_lev"]
)

print("Counts:")
print(label_counts)

label_percentages = pd.crosstab(
    nurdagi["match_status"],
    nurdagi["damage_lev"],
    normalize="index"
) * 100

print("\nPercentages within each matching group:")
print(label_percentages.round(2))

label_counts.to_csv(
    EXTERNAL_DIR / "microsoft_matched_unmatched_label_counts.csv"
)

label_percentages.round(2).to_csv(
    EXTERNAL_DIR / "microsoft_matched_unmatched_label_percentages.csv"
)


# ---------------------------------------------------------
# 3. MATCHING COVERAGE FOR EACH DAMAGE LABEL
# ---------------------------------------------------------

heading("3. MATCHING COVERAGE BY DAMAGE LABEL")

coverage = (
    nurdagi.groupby("damage_lev")
    .agg(
        total_buildings=("building_id", "count"),
        matched_buildings=(
            "match_status",
            lambda x: (x == "Matched").sum()
        )
    )
)

coverage["unmatched_buildings"] = (
    coverage["total_buildings"] - coverage["matched_buildings"]
)

coverage["matching_coverage_percent"] = (
    coverage["matched_buildings"] /
    coverage["total_buildings"] * 100
).round(2)

print(coverage)

coverage.to_csv(
    EXTERNAL_DIR / "microsoft_matching_coverage_by_label.csv"
)


# ---------------------------------------------------------
# 4. MICROSOFT SCORE VS BINARY FLAG
# ---------------------------------------------------------

heading("4. MICROSOFT SCORE VS BINARY DAMAGE FLAG")

print("Binary flag counts:")
print(microsoft["microsoft_damaged"].value_counts(dropna=False))

print("\nScore summary by binary flag:")
score_by_flag = (
    microsoft.groupby("microsoft_damaged")["microsoft_dmg"]
    .agg(["count", "min", "median", "mean", "max"])
    .round(4)
)

print(score_by_flag)

print("\nScore values by binary flag:")
score_flag_table = pd.crosstab(
    microsoft["microsoft_dmg"],
    microsoft["microsoft_damaged"]
)

print(score_flag_table.to_string())

score_flag_table.to_csv(
    EXTERNAL_DIR / "microsoft_score_vs_binary_flag.csv"
)


# ---------------------------------------------------------
# 5. COMPLETION
# ---------------------------------------------------------

heading("AUDIT COMPLETE")

print("No master labels were modified.")
print("No external labels were transferred.")
print("Matched and unmatched buildings remain identifiable.")
