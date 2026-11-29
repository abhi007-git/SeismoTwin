
from pathlib import Path
from collections import Counter

import numpy as np
import pandas as pd
import rasterio


# ---------------------------------------------------------
# PROJECT PATHS
# ---------------------------------------------------------

ROOT = Path(__file__).resolve().parents[2]

RAW_ROOT = ROOT / "data" / "raw"
OUTPUT_DIR = ROOT / "experiments" / "raster_metadata"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

RASTER_NAMES = [
    "DEM.tif",
    "Epicenter.tif",
    "Fault.tif",
    "Lithology.tif",
    "PGV.tif",
]

print("=" * 75)
print("SEISMOTWIN: ORIGINAL RASTER METADATA AUDIT")
print("=" * 75)


# ---------------------------------------------------------
# FIND AND INSPECT RASTERS
# ---------------------------------------------------------

summary_rows = []

for raster_name in RASTER_NAMES:

    matches = list(RAW_ROOT.rglob(raster_name))

    if not matches:
        print(f"\nERROR: Could not find {raster_name}")
        continue

    if len(matches) > 1:
        print(f"\nWARNING: Multiple files found for {raster_name}")
        for match in matches:
            print(match)

    raster_path = matches[0]

    print("\n" + "=" * 75)
    print(f"RASTER: {raster_name}")
    print("=" * 75)

    with rasterio.open(raster_path) as src:

        print("Path:", raster_path)
        print("Driver:", src.driver)
        print("Width:", src.width)
        print("Height:", src.height)
        print("Band count:", src.count)
        print("Data type:", src.dtypes)
        print("CRS:", src.crs)
        print("Bounds:", src.bounds)
        print("Transform:", src.transform)
        print("Resolution:", src.res)
        print("NoData:", src.nodata)
        print("Descriptions:", src.descriptions)
        print("Units:", src.units)

        print("\nDataset tags:")
        print(src.tags())

        print("\nBand 1 tags:")
        print(src.tags(1))

        # -------------------------------------------------
        # FULL-RASTER VALID VALUE AUDIT
        # -------------------------------------------------

        valid_count = 0
        minimum = np.inf
        maximum = -np.inf

        value_counts = Counter()
        too_many_unique = False
        unique_limit = 256

        for _, window in src.block_windows(1):

            block = src.read(1, window=window, masked=True)

            values = np.asarray(block.compressed())

            if values.size == 0:
                continue

            values = values[np.isfinite(values)]

            if values.size == 0:
                continue

            valid_count += values.size

            minimum = min(minimum, float(values.min()))
            maximum = max(maximum, float(values.max()))

            if not too_many_unique:

                unique_values, counts = np.unique(
                    values,
                    return_counts=True
                )

                for value, count in zip(unique_values, counts):

                    value_counts[float(value)] += int(count)

                if len(value_counts) > unique_limit:
                    too_many_unique = True
                    value_counts.clear()

        if valid_count == 0:
            print("\nNo valid raster pixels found.")
            continue

        print("\nFULL RASTER VALUE SUMMARY")
        print("Valid pixels:", valid_count)
        print("Minimum:", minimum)
        print("Maximum:", maximum)

        if too_many_unique:
            unique_count = "More than 256"
            print("Unique values: More than 256")
        else:
            unique_count = len(value_counts)

            print("Unique values:", unique_count)

            print("\nMost frequent raster values:")

            for value, count in value_counts.most_common(20):
                percentage = count / valid_count * 100

                print(
                    f"Value: {value:12.4f} | "
                    f"Count: {count:12,} | "
                    f"Percentage: {percentage:8.3f}%"
                )

        summary_rows.append({
            "raster": raster_name,
            "width": src.width,
            "height": src.height,
            "bands": src.count,
            "dtype": str(src.dtypes),
            "crs": str(src.crs),
            "resolution_x": src.res[0],
            "resolution_y": src.res[1],
            "nodata": src.nodata,
            "valid_pixels": valid_count,
            "minimum": minimum,
            "maximum": maximum,
            "unique_values": unique_count,
            "units": str(src.units),
            "descriptions": str(src.descriptions),
        })


# ---------------------------------------------------------
# SAVE SUMMARY
# ---------------------------------------------------------

if summary_rows:

    summary = pd.DataFrame(summary_rows)

    output_path = OUTPUT_DIR / "original_raster_summary.csv"

    summary.to_csv(output_path, index=False)

    print("\n" + "=" * 75)
    print("RASTER AUDIT SUMMARY")
    print("=" * 75)

    print(summary.to_string(index=False))

    print("\nSaved:", output_path)

print("\n" + "=" * 75)
print("RASTER METADATA AUDIT COMPLETED")
print("=" * 75)
