
from pathlib import Path
import pandas as pd
import numpy as np

ROOT = Path(__file__).resolve().parents[2]

BASE = ROOT / "experiments" / "external_validation_spatial"

microsoft = pd.read_csv(
    BASE / "microsoft_nurdagi_best_matches.csv"
)

unosat_inside = pd.read_csv(
    BASE / "unosat_jindires_point_in_building.csv"
)

unosat_nearest = pd.read_csv(
    BASE / "unosat_jindires_nearest_buildings_50m.csv"
)

OUTPUT = ROOT / "experiments" / "external_validation_confidence"
OUTPUT.mkdir(parents=True, exist_ok=True)


# --------------------------------------------------
# 1. MICROSOFT MATCH CONFIDENCE
# --------------------------------------------------

print("\n" + "=" * 70)
print("MICROSOFT MATCH CONFIDENCE")
print("=" * 70)

overlap = microsoft["external_overlap_ratio"]

threshold_results = []

for threshold in [0.50, 0.75, 0.90, 0.95, 0.99]:
    selected = microsoft[overlap >= threshold]

    threshold_results.append({
        "threshold": threshold,
        "matched_polygons": len(selected),
        "percentage": len(selected) / len(microsoft) * 100
    })

threshold_df = pd.DataFrame(threshold_results)

print("\nExternal overlap thresholds:")
print(threshold_df.to_string(index=False))

threshold_df.to_csv(
    OUTPUT / "microsoft_overlap_thresholds.csv",
    index=False
)


# Multiple-match information
print("\nMicrosoft match columns:")
print(microsoft.columns.tolist())

if "intersection_count" in microsoft.columns:
    print("\nIntersection count distribution:")
    print(microsoft["intersection_count"].value_counts().sort_index())

# Save high-confidence Microsoft matches
high_confidence = microsoft[
    microsoft["external_overlap_ratio"] >= 0.90
].copy()

high_confidence.to_csv(
    OUTPUT / "microsoft_high_confidence_matches.csv",
    index=False
)

print(
    "\nMicrosoft high-confidence matches:",
    len(high_confidence)
)


# --------------------------------------------------
# 2. UNOSAT EXACT MATCHES
# --------------------------------------------------

print("\n" + "=" * 70)
print("UNOSAT EXACT MATCH AUDIT")
print("=" * 70)

print("\nExact point-in-building records:", len(unosat_inside))

print("\nExact-match columns:")
print(unosat_inside.columns.tolist())


# --------------------------------------------------
# 3. UNOSAT NEAREST-BUILDING DISTANCES
# --------------------------------------------------

print("\n" + "=" * 70)
print("UNOSAT NEAREST-BUILDING DISTANCES")
print("=" * 70)

distance_column = "nearest_distance_m"

if distance_column not in unosat_nearest.columns:
    raise ValueError(
        f"Missing distance column: {distance_column}"
    )

distances = unosat_nearest[distance_column]

distance_bins = pd.cut(
    distances,
    bins=[-0.001, 0.001, 1, 3, 5, 10, 20, 50],
    labels=[
        "0 m",
        "(0, 1] m",
        "(1, 3] m",
        "(3, 5] m",
        "(5, 10] m",
        "(10, 20] m",
        "(20, 50] m"
    ]
)

distance_distribution = (
    distance_bins.value_counts(sort=False)
    .rename_axis("distance_range")
    .reset_index(name="count")
)

print("\nDistance distribution:")
print(distance_distribution.to_string(index=False))

distance_distribution.to_csv(
    OUTPUT / "unosat_distance_distribution.csv",
    index=False
)

print("\nDistance summary:")
print(distances.describe())


# --------------------------------------------------
# 4. UNOSAT MATCH TYPE
# --------------------------------------------------

print("\n" + "=" * 70)
print("UNOSAT MATCH TYPE")
print("=" * 70)

if "nearest_distance_m" in unosat_nearest.columns:
    exact_or_near = unosat_nearest[
        unosat_nearest["nearest_distance_m"] <= 0.001
    ]

    print("Zero-distance nearest matches:", len(exact_or_near))
    print("Non-zero-distance nearest matches:",
          len(unosat_nearest) - len(exact_or_near))


# --------------------------------------------------
# 5. SAVE SUMMARY
# --------------------------------------------------

summary = {
    "microsoft_total": len(microsoft),
    "microsoft_overlap_90_percent": int(
        (overlap >= 0.90).sum()
    ),
    "microsoft_overlap_75_percent": int(
        (overlap >= 0.75).sum()
    ),
    "unosat_total": len(unosat_nearest),
    "unosat_exact_point_matches": len(unosat_inside),
    "unosat_nearest_matches": len(unosat_nearest),
    "unosat_mean_distance_m": float(distances.mean()),
    "unosat_max_distance_m": float(distances.max())
}

pd.DataFrame([summary]).to_csv(
    OUTPUT / "external_matching_confidence_summary.csv",
    index=False
)

print("\n" + "=" * 70)
print("EXTERNAL MATCH CONFIDENCE AUDIT COMPLETED")
print("=" * 70)

print("Reports saved to:", OUTPUT)
