
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio


ROOT = Path(__file__).resolve().parents[2]

DATA_PATH = ROOT / "data" / "processed" / "buildings_modeling.parquet"

RAW_ROOT = ROOT / "data" / "raw"

OUTPUT_DIR = ROOT / "experiments" / "raster_sample_verification"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


RASTER_MAPPING = {
    "dem_raw": "DEM.tif",
    "epicenter_raw": "Epicenter.tif",
    "fault_raw": "Fault.tif",
    "lithology_raw": "Lithology.tif",
    "pgv_raw": "PGV.tif",
}


print("=" * 75)
print("SEISMOTWIN: FULL BUILDING-TO-RASTER SAMPLE VERIFICATION")
print("=" * 75)


# ---------------------------------------------------------
# LOAD BUILDINGS
# ---------------------------------------------------------

df = pd.read_parquet(DATA_PATH)

print("\nBuildings loaded:", len(df))

required_columns = [
    "building_id",
    "region",
    "latitude",
    "longitude",
    *RASTER_MAPPING.keys(),
]

missing = [c for c in required_columns if c not in df.columns]

if missing:
    raise ValueError(f"Missing required columns: {missing}")


coordinates = list(zip(df["longitude"], df["latitude"]))


# ---------------------------------------------------------
# VERIFY EACH RASTER
# ---------------------------------------------------------

summary_rows = []
detail_frames = []

for feature_name, raster_name in RASTER_MAPPING.items():

    matches = list(RAW_ROOT.rglob(raster_name))

    if not matches:
        raise FileNotFoundError(raster_name)

    raster_path = matches[0]

    print("\n" + "=" * 75)
    print("FEATURE:", feature_name)
    print("RASTER:", raster_name)
    print("=" * 75)

    with rasterio.open(raster_path) as src:

        if src.crs is None:
            raise ValueError(f"{raster_name} has no CRS")

        if not src.crs.is_geographic:
            raise ValueError(
                f"{raster_name} is not geographic. "
                "Coordinate transformation is required."
            )

        sampled = list(
            src.sample(coordinates, indexes=1, masked=True)
        )

        raster_values = []
        valid_mask = []

        for value in sampled:

            if np.ma.is_masked(value[0]):
                raster_values.append(np.nan)
                valid_mask.append(False)
            else:
                raster_values.append(float(value[0]))
                valid_mask.append(True)

    raster_values = np.asarray(raster_values, dtype=float)
    valid_mask = np.asarray(valid_mask, dtype=bool)

    saved_values = df[feature_name].to_numpy(dtype=float)

    comparable = (
        valid_mask
        & np.isfinite(saved_values)
        & np.isfinite(raster_values)
    )

    matches_mask = np.zeros(len(df), dtype=bool)

    matches_mask[comparable] = np.isclose(
        raster_values[comparable],
        saved_values[comparable],
        rtol=0,
        atol=1e-5,
    )

    mismatch_mask = comparable & ~matches_mask

    mismatch_count = int(mismatch_mask.sum())
    valid_count = int(valid_mask.sum())
    outside_count = int((~valid_mask).sum())

    print("Raster CRS:", src.crs)
    print("Raster resolution:", src.res)
    print("Valid samples:", valid_count)
    print("Outside / masked samples:", outside_count)
    print("Matching samples:", int(matches_mask.sum()))
    print("Mismatches:", mismatch_count)

    if valid_count:
        print(
            "Match percentage:",
            round(matches_mask.sum() / valid_count * 100, 4),
            "%",
        )

    if mismatch_count:

        mismatch_details = df.loc[
            mismatch_mask,
            ["building_id", "region", "latitude", "longitude"]
        ].copy()

        mismatch_details["feature"] = feature_name

        mismatch_details["saved_value"] = saved_values[mismatch_mask]

        mismatch_details["raster_value"] = raster_values[mismatch_mask]

        detail_frames.append(mismatch_details)

        print("\nFirst 10 mismatches:")

        print(mismatch_details.head(10).to_string(index=False))

    print("\nSaved building-level unique values:")
    print(df[feature_name].value_counts().sort_index().to_string())

    print("\nRe-sampled raster unique values:")

    valid_values = raster_values[valid_mask]

    unique_values, counts = np.unique(
        valid_values,
        return_counts=True,
    )

    for value, count in zip(unique_values, counts):
        print(f"{value:12.4f}: {count:8,}")

    summary_rows.append({
        "feature": feature_name,
        "raster": raster_name,
        "total_buildings": len(df),
        "valid_samples": valid_count,
        "outside_or_masked": outside_count,
        "matches": int(matches_mask.sum()),
        "mismatches": mismatch_count,
        "match_percentage": (
            matches_mask.sum() / valid_count * 100
            if valid_count else np.nan
        ),
        "unique_sampled_values": len(unique_values),
    })


# ---------------------------------------------------------
# SAVE RESULTS
# ---------------------------------------------------------

summary = pd.DataFrame(summary_rows)

summary_path = OUTPUT_DIR / "full_sample_verification_summary.csv"

summary.to_csv(summary_path, index=False)

if detail_frames:

    mismatch_df = pd.concat(detail_frames, ignore_index=True)

else:

    mismatch_df = pd.DataFrame(
        columns=[
            "building_id",
            "region",
            "latitude",
            "longitude",
            "feature",
            "saved_value",
            "raster_value",
        ]
    )

mismatch_path = OUTPUT_DIR / "raster_sample_mismatches.csv"

mismatch_df.to_csv(mismatch_path, index=False)


print("\n" + "=" * 75)
print("FINAL VERIFICATION SUMMARY")
print("=" * 75)

print(summary.to_string(index=False))

print("\nTotal mismatches:", len(mismatch_df))

print("\nSaved:", summary_path)
print("Saved:", mismatch_path)

if len(mismatch_df) == 0 and (summary["outside_or_masked"] == 0).all():

    print("\nRESULT: ALL BUILDING SAMPLES MATCH THEIR ORIGINAL RASTERS.")

else:

    print("\nRESULT: INVESTIGATION REQUIRED.")

print("\nAUDIT COMPLETED")
