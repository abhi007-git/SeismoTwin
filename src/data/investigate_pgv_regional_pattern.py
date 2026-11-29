
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
from rasterio.windows import from_bounds


# ---------------------------------------------------------
# PATHS
# ---------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = PROJECT_ROOT / "data" / "processed"

MODEL_PATH = DATA_DIR / "buildings_modeling.parquet"

RASTER_PATH = (
    PROJECT_ROOT
    / "data"
    / "raw"
    / "2023Turkey_earthquake_data"
    / "2023Turkey_earthquake_data"
    / "Influencing_factors"
    / "PGV.tif"
)

REPORT_PATH = DATA_DIR / "pgv_regional_investigation.txt"


# ---------------------------------------------------------
# LOAD DATA
# ---------------------------------------------------------

print("=" * 75)
print("PGV REGIONAL PATTERN INVESTIGATION")
print("=" * 75)

df = pd.read_parquet(MODEL_PATH)

if not RASTER_PATH.exists():
    raise FileNotFoundError(f"PGV raster not found: {RASTER_PATH}")

report = []


def log(message=""):
    print(message)
    report.append(str(message))


# ---------------------------------------------------------
# OPEN ORIGINAL RASTER
# ---------------------------------------------------------

with rasterio.open(RASTER_PATH) as src:

    log("\n1. ORIGINAL PGV RASTER METADATA")
    log("-" * 60)

    log(f"CRS: {src.crs}")
    log(f"Dimensions: {src.width} x {src.height}")
    log(f"Resolution: {src.res}")
    log(f"Data type: {src.dtypes[0]}")
    log(f"NoData value: {src.nodata}")
    log(f"Bounds: {src.bounds}")
    log(f"Band tags: {src.tags(1)}")

    # -----------------------------------------------------
    # VERIFY ALL BUILDING SAMPLES AGAINST ORIGINAL RASTER
    # -----------------------------------------------------

    log("\n2. VERIFY SAVED BUILDING SAMPLES")
    log("-" * 60)

    coordinates = list(zip(df["longitude"], df["latitude"]))

    original_samples = np.array(
        [value[0] for value in src.sample(coordinates, masked=True)]
    )

    saved_samples = df["pgv_raw"].to_numpy()

    valid = ~np.ma.getmaskarray(original_samples)

    original_values = np.asarray(
        np.ma.filled(original_samples, np.nan),
        dtype=float
    )

    mismatches = np.sum(
        ~np.isclose(
            original_values[valid],
            saved_samples[valid],
            equal_nan=True
        )
    )

    log(f"Buildings checked: {len(df)}")
    log(f"Valid original raster samples: {valid.sum()}")
    log(f"Sample mismatches: {mismatches}")

    # -----------------------------------------------------
    # REGION-WISE ANALYSIS
    # -----------------------------------------------------

    log("\n3. REGION-WISE BUILDING SAMPLE DISTRIBUTION")
    log("-" * 60)

    for region, group in df.groupby("region"):

        values = group["pgv_raw"]

        log(f"\nREGION: {region}")
        log(f"Building count: {len(group)}")
        log(f"Minimum: {values.min()}")
        log(f"Maximum: {values.max()}")
        log(f"Mean: {values.mean():.3f}")
        log(f"Median: {values.median():.3f}")
        log(f"Standard deviation: {values.std():.3f}")

        log("\nBuilding sample value counts:")
        counts = values.value_counts().sort_index()

        log(counts.to_string())

    # -----------------------------------------------------
    # ANALYSE ORIGINAL RASTER PIXELS IN EACH REGION
    # -----------------------------------------------------

    log("\n4. ORIGINAL RASTER PIXEL DISTRIBUTION BY REGION")
    log("-" * 60)

    for region, group in df.groupby("region"):

        min_lon = group["longitude"].min()
        max_lon = group["longitude"].max()
        min_lat = group["latitude"].min()
        max_lat = group["latitude"].max()

        # Read a small raster window around the region's
        # building-centroid bounding box.

        window = from_bounds(
            min_lon,
            min_lat,
            max_lon,
            max_lat,
            transform=src.transform
        )

        window = window.round_offsets().round_lengths()

        data = src.read(
            1,
            window=window,
            masked=True
        )

        valid_pixels = data.compressed()

        log(f"\nREGION: {region}")
        log(f"Raster window shape: {data.shape}")
        log(f"Valid raster pixels: {len(valid_pixels)}")

        if len(valid_pixels) == 0:
            log("WARNING: No valid pixels found.")
            continue

        log(f"Pixel minimum: {valid_pixels.min()}")
        log(f"Pixel maximum: {valid_pixels.max()}")
        log(f"Pixel mean: {valid_pixels.mean():.3f}")
        log(f"Pixel median: {np.median(valid_pixels):.3f}")
        log(f"Pixel standard deviation: {valid_pixels.std():.3f}")

        unique_values, value_counts = np.unique(
            valid_pixels,
            return_counts=True
        )

        log("\nMost common original raster values:")

        order = np.argsort(value_counts)[::-1][:20]

        for index in order:
            log(
                f"Value {unique_values[index]}: "
                f"{value_counts[index]} pixels"
            )


# ---------------------------------------------------------
# SAVE REPORT
# ---------------------------------------------------------

REPORT_PATH.write_text(
    "\n".join(report),
    encoding="utf-8"
)

log("\n" + "=" * 75)
log("PGV INVESTIGATION COMPLETED")
log("=" * 75)

print(f"\nReport saved to:\n{REPORT_PATH}")
