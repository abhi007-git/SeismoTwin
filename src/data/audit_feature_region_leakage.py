
from pathlib import Path

import numpy as np
import pandas as pd

# =========================================================
# 1. PATHS AND CONFIGURATION
# =========================================================

PROJECT_ROOT = Path(r"C:\Projects\SeismoTwin")

INPUT_FILE = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "buildings_raster_samples_raw.parquet"
)

OUTPUT_DIR = (
    PROJECT_ROOT
    / "data"
    / "processed"
)

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

FEATURES = [
    "dem_raw",
    "epicenter_raw",
    "fault_raw",
    "lithology_raw",
    "pgv_raw",
]

TARGET = "damage_lev"
REGION = "region"

# =========================================================
# 2. LOAD AND VALIDATE DATA
# =========================================================

print("\n" + "=" * 70)
print("SEISMOTWIN - FEATURE AND REGION LEAKAGE AUDIT")
print("=" * 70)

if not INPUT_FILE.exists():
    raise FileNotFoundError(
        f"Input dataset not found: {INPUT_FILE}"
    )

df = pd.read_parquet(INPUT_FILE)

required_columns = FEATURES + [TARGET, REGION, "building_id"]

missing = [
    col for col in required_columns
    if col not in df.columns
]

if missing:
    raise ValueError(
        f"Missing required columns: {missing}"
    )

print(f"\nTotal records: {len(df):,}")
print(f"Regions: {df[REGION].nunique()}")
print(f"Features: {len(FEATURES)}")

print("\nRegion counts:")
print(df[REGION].value_counts().to_string())

print("\nDamage label counts:")
print(df[TARGET].value_counts().sort_index().to_string())

# =========================================================
# 3. DAMAGE DISTRIBUTION BY REGION
# =========================================================

print("\n" + "=" * 70)
print("DAMAGE DISTRIBUTION BY REGION")
print("=" * 70)

damage_counts = pd.crosstab(
    df[REGION],
    df[TARGET],
)

damage_percentages = pd.crosstab(
    df[REGION],
    df[TARGET],
    normalize="index",
) * 100

print("\nDamage counts:")
print(damage_counts.to_string())

print("\nDamage percentages within each region:")
print(damage_percentages.round(2).to_string())

damage_counts.to_csv(
    OUTPUT_DIR / "damage_counts_by_region.csv"
)

damage_percentages.to_csv(
    OUTPUT_DIR / "damage_percentages_by_region.csv"
)

# =========================================================
# 4. FEATURE VARIATION WITHIN EACH REGION
# =========================================================

print("\n" + "=" * 70)
print("FEATURE VARIATION BY REGION")
print("=" * 70)

variation_rows = []

for feature in FEATURES:

    print(f"\nFEATURE: {feature}")

    for region_name, group in df.groupby(REGION):

        values = group[feature].dropna()

        unique_count = values.nunique()

        row = {
            "feature": feature,
            "region": region_name,
            "count": len(values),
            "unique_values": unique_count,
            "mean": values.mean(),
            "std": values.std(),
            "minimum": values.min(),
            "median": values.median(),
            "maximum": values.max(),
            "coefficient_of_variation": (
                values.std() / abs(values.mean())
                if values.mean() != 0
                else np.nan
            ),
        }

        variation_rows.append(row)

        print(
            f"{region_name:12s} | "
            f"unique={unique_count:5d} | "
            f"mean={values.mean():10.4f} | "
            f"std={values.std():10.4f} | "
            f"range={values.min():.4f} to {values.max():.4f}"
        )

variation_df = pd.DataFrame(variation_rows)

variation_df.to_csv(
    OUTPUT_DIR / "feature_variation_by_region.csv",
    index=False,
)

# =========================================================
# 5. DETECT FEATURES WITH VERY LOW WITHIN-REGION VARIATION
# =========================================================

print("\n" + "=" * 70)
print("LOW VARIATION FEATURE DETECTION")
print("=" * 70)

low_variation_rows = []

for feature in FEATURES:

    region_results = []

    for region_name, group in df.groupby(REGION):

        values = group[feature].dropna()

        unique_count = values.nunique()
        unique_ratio = unique_count / len(values)

        is_constant = unique_count <= 1

        region_results.append({
            "region": region_name,
            "unique_values": unique_count,
            "unique_ratio": unique_ratio,
            "constant": is_constant,
        })

    constant_regions = [
        item["region"]
        for item in region_results
        if item["constant"]
    ]

    print(f"\n{feature}")

    if constant_regions:
        print(
            "Constant within: "
            + ", ".join(constant_regions)
        )
    else:
        print("Not constant within any region.")

    low_variation_rows.append({
        "feature": feature,
        "constant_regions": ", ".join(constant_regions),
        "number_of_constant_regions": len(constant_regions),
        "constant_in_all_regions": (
            len(constant_regions) == df[REGION].nunique()
        ),
    })

low_variation_df = pd.DataFrame(low_variation_rows)

low_variation_df.to_csv(
    OUTPUT_DIR / "low_variation_features.csv",
    index=False,
)

# =========================================================
# 6. FEATURE ASSOCIATION WITH DAMAGE LEVEL
# =========================================================

print("\n" + "=" * 70)
print("FEATURE VALUES BY DAMAGE LEVEL")
print("=" * 70)

damage_feature_rows = []

for feature in FEATURES:

    print(f"\nFEATURE: {feature}")

    grouped = df.groupby(TARGET)[feature].agg(
        ["count", "mean", "std", "median", "min", "max"]
    )

    print(grouped.round(4).to_string())

    for damage_level, row in grouped.iterrows():

        damage_feature_rows.append({
            "feature": feature,
            "damage_level": damage_level,
            "count": row["count"],
            "mean": row["mean"],
            "std": row["std"],
            "median": row["median"],
            "minimum": row["min"],
            "maximum": row["max"],
        })

damage_feature_df = pd.DataFrame(damage_feature_rows)

damage_feature_df.to_csv(
    OUTPUT_DIR / "feature_statistics_by_damage.csv",
    index=False,
)

# =========================================================
# 7. FEATURE-DAMAGE CORRELATION
# =========================================================

print("\n" + "=" * 70)
print("FEATURE-DAMAGE CORRELATION")
print("=" * 70)

correlation_rows = []

for feature in FEATURES:

    overall_corr = df[feature].corr(
        df[TARGET],
        method="spearman",
    )

    print(
        f"{feature:18s}: "
        f"overall Spearman correlation = {overall_corr:.4f}"
    )

    correlation_rows.append({
        "feature": feature,
        "overall_spearman_correlation": overall_corr,
    })

correlation_df = pd.DataFrame(correlation_rows)

correlation_df.to_csv(
    OUTPUT_DIR / "feature_damage_correlations.csv",
    index=False,
)

# =========================================================
# 8. WITHIN-REGION DAMAGE CORRELATIONS
# =========================================================

print("\n" + "=" * 70)
print("WITHIN-REGION SPEARMAN CORRELATIONS")
print("=" * 70)

within_region_rows = []

for region_name, group in df.groupby(REGION):

    print(f"\nREGION: {region_name}")

    for feature in FEATURES:

        correlation = group[feature].corr(
            group[TARGET],
            method="spearman",
        )

        print(
            f"{feature:18s}: {correlation:.4f}"
        )

        within_region_rows.append({
            "region": region_name,
            "feature": feature,
            "spearman_correlation": correlation,
        })

within_region_df = pd.DataFrame(
    within_region_rows
)

within_region_df.to_csv(
    OUTPUT_DIR / "within_region_correlations.csv",
    index=False,
)

# =========================================================
# 9. FEATURE CORRELATION MATRIX
# =========================================================

print("\n" + "=" * 70)
print("FEATURE-TO-FEATURE CORRELATION MATRIX")
print("=" * 70)

feature_correlation = df[FEATURES].corr(
    method="spearman"
)

print(feature_correlation.round(4).to_string())

feature_correlation.to_csv(
    OUTPUT_DIR / "feature_correlation_matrix.csv"
)

# =========================================================
# 10. REGION IDENTIFICATION TEST
# =========================================================

print("\n" + "=" * 70)
print("REGION IDENTIFICATION AUDIT")
print("=" * 70)

print(
    "\nHow much does each feature vary between regions?"
)

for feature in FEATURES:

    regional_means = df.groupby(REGION)[feature].mean()

    overall_mean = df[feature].mean()

    between_region_range = (
        regional_means.max() - regional_means.min()
    )

    print(
        f"{feature:18s}: "
        f"regional mean range = {between_region_range:.4f}"
    )

    print(
        " " * 20
        + str(regional_means.round(4).to_dict())
    )

# =========================================================
# 11. SAVE A COMBINED AUDIT SUMMARY
# =========================================================

summary_file = (
    OUTPUT_DIR / "feature_region_audit_summary.txt"
)

with open(
    summary_file,
    "w",
    encoding="utf-8",
) as file:

    file.write("SEISMOTWIN FEATURE AND REGION AUDIT\n")
    file.write("=" * 65 + "\n\n")

    file.write(f"Total records: {len(df):,}\n\n")

    file.write("DAMAGE DISTRIBUTION BY REGION\n")
    file.write(damage_percentages.round(2).to_string())
    file.write("\n\n")

    file.write("FEATURE VARIATION BY REGION\n")
    file.write(variation_df.round(4).to_string(index=False))
    file.write("\n\n")

    file.write("LOW VARIATION FEATURES\n")
    file.write(low_variation_df.to_string(index=False))
    file.write("\n\n")

    file.write("FEATURE-DAMAGE CORRELATIONS\n")
    file.write(correlation_df.round(4).to_string(index=False))
    file.write("\n\n")

    file.write("WITHIN-REGION CORRELATIONS\n")
    file.write(within_region_df.round(4).to_string(index=False))
    file.write("\n\n")

    file.write("FEATURE CORRELATION MATRIX\n")
    file.write(feature_correlation.round(4).to_string())
    file.write("\n")

# =========================================================
# 12. COMPLETION
# =========================================================

print("\n" + "=" * 70)
print("FEATURE AND REGION LEAKAGE AUDIT COMPLETED")
print("=" * 70)

print("\nGenerated reports:")

print("feature_region_audit_summary.txt")
print("damage_counts_by_region.csv")
print("damage_percentages_by_region.csv")
print("feature_variation_by_region.csv")
print("low_variation_features.csv")
print("feature_statistics_by_damage.csv")
print("feature_damage_correlations.csv")
print("within_region_correlations.csv")
print("feature_correlation_matrix.csv")

print("\nNo original dataset was modified.")