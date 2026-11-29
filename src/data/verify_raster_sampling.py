
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
from rasterio.windows import Window
from pyproj import Transformer


# =========================================================
# 1. PATHS
# =========================================================

ROOT = Path(r"C:\Projects\SeismoTwin")

DATA_FILE = (
    ROOT / "data" / "processed"
    / "buildings_raster_samples_raw.parquet"
)

RASTER_DIR = (
    ROOT / "data" / "raw"
    / "2023Turkey_earthquake_data"
    / "2023Turkey_earthquake_data"
    / "Influencing_factors"
)

RASTERS = {
    "DEM.tif": "dem_raw",
    "Epicenter.tif": "epicenter_raw",
    "Fault.tif": "fault_raw",
    "Lithology.tif": "lithology_raw",
    "PGV.tif": "pgv_raw",
}

OUTPUT = (
    ROOT / "data" / "processed"
    / "raster_sampling_verification.txt"
)

# Fixed random seed makes the test reproducible.
RANDOM_SEED = 42
SAMPLE_SIZE = 100


# =========================================================
# 2. LOAD DATA
# =========================================================

print("\n" + "=" * 65)
print("SEISMOTWIN - RASTER SAMPLING VERIFICATION")
print("=" * 65)

df = pd.read_parquet(DATA_FILE)

print(f"\nLoaded records: {len(df):,}")

rng = np.random.default_rng(RANDOM_SEED)

sample_indices = rng.choice(
    len(df),
    size=min(SAMPLE_SIZE, len(df)),
    replace=False,
)

test_df = df.iloc[sample_indices].copy()

print(f"Independent test points: {len(test_df)}")


# =========================================================
# 3. VERIFY EACH RASTER
# =========================================================

report = []

for filename, feature in RASTERS.items():

    print("\n" + "-" * 65)
    print(f"VERIFYING {filename}")
    print("-" * 65)

    path = RASTER_DIR / filename

    with rasterio.open(path) as src:

        print(f"CRS: {src.crs}")
        print(f"Bounds: {src.bounds}")
        print(f"Resolution: {src.res}")
        print(f"Dimensions: {src.width} x {src.height}")

        if src.crs is None:
            raise ValueError(
                f"Missing CRS: {filename}"
            )

        # Transform coordinates when required.
        if src.crs.to_epsg() == 4326:

            xs = test_df["longitude"].to_numpy()
            ys = test_df["latitude"].to_numpy()

        else:

            transformer = Transformer.from_crs(
                "EPSG:4326",
                src.crs,
                always_xy=True,
            )

            xs, ys = transformer.transform(
                test_df["longitude"].to_numpy(),
                test_df["latitude"].to_numpy(),
            )

        # Check whether points lie inside raster bounds.
        inside = [
            src.bounds.left <= x < src.bounds.right
            and src.bounds.bottom < y <= src.bounds.top
            for x, y in zip(xs, ys)
        ]

        print(
            f"Points inside raster bounds: "
            f"{sum(inside)}/{len(inside)}"
        )

        if not all(inside):
            raise ValueError(
                f"Some test points fall outside {filename}"
            )

        # Sample using Rasterio's sampling method.
        raster_samples = list(
            src.sample(
                list(zip(xs, ys)),
                indexes=1,
                masked=True,
            )
        )

        sampled_values = np.ma.asarray(
            raster_samples
        ).reshape(-1)

        # Independently retrieve individual pixels
        # using raster row/column indices and 1x1 windows.
        independent_values = []

        pixel_indices = []

        for x, y in zip(xs, ys):

            row, col = src.index(x, y)

            pixel_indices.append((row, col))

            pixel = src.read(
                1,
                window=Window(col, row, 1, 1),
                masked=True,
            )

            independent_values.append(pixel[0, 0])

        independent_values = np.ma.asarray(
            independent_values
        )

        # Compare both extraction methods.
        mismatch_count = 0

        for a, b in zip(
            sampled_values,
            independent_values,
        ):

            if np.ma.is_masked(a) or np.ma.is_masked(b):

                if not (
                    np.ma.is_masked(a)
                    and np.ma.is_masked(b)
                ):
                    mismatch_count += 1

            elif not np.isclose(
                float(a),
                float(b),
                equal_nan=True,
            ):
                mismatch_count += 1

        # Compare with the previously saved dataset.
        saved_values = test_df[feature].to_numpy(
            dtype=float
        )

        current_values = np.asarray(
            sampled_values.filled(np.nan),
            dtype=float,
        )

        saved_mismatches = int(
            np.sum(
                ~np.isclose(
                    saved_values,
                    current_values,
                    equal_nan=True,
                )
            )
        )

        unique_pixels = len(set(pixel_indices))

        print(
            f"Unique raster pixels among test points: "
            f"{unique_pixels}"
        )

        print(
            f"Sampling vs independent pixel mismatches: "
            f"{mismatch_count}"
        )

        print(
            f"Saved dataset vs current raster mismatches: "
            f"{saved_mismatches}"
        )

        status = (
            mismatch_count == 0
            and saved_mismatches == 0
        )

        print(
            "STATUS:",
            "PASS" if status else "FAIL",
        )

        report.append({
            "raster": filename,
            "points_tested": len(test_df),
            "points_inside": sum(inside),
            "unique_pixels": unique_pixels,
            "independent_mismatches": mismatch_count,
            "saved_dataset_mismatches": saved_mismatches,
            "status": "PASS" if status else "FAIL",
        })


# =========================================================
# 4. FINAL REPORT
# =========================================================

report_df = pd.DataFrame(report)

print("\n" + "=" * 65)
print("FINAL VERIFICATION REPORT")
print("=" * 65)

print(report_df.to_string(index=False))

report_df.to_csv(
    ROOT / "data" / "processed"
    / "raster_sampling_verification.csv",
    index=False,
)

with open(OUTPUT, "w", encoding="utf-8") as f:

    f.write("SEISMOTWIN RASTER SAMPLING VERIFICATION\n")
    f.write("=" * 65 + "\n\n")

    f.write(report_df.to_string(index=False))

    f.write("\n\n")

    if (report_df["status"] == "PASS").all():

        f.write(
            "RESULT: All five raster sampling checks passed.\n"
        )

    else:

        f.write(
            "RESULT: One or more raster checks failed.\n"
        )

print("\nVerification report saved:")
print(OUTPUT)

if not (report_df["status"] == "PASS").all():

    raise RuntimeError(
        "Raster sampling verification failed."
    )

print("\nALL FIVE RASTER SAMPLING CHECKS PASSED.")
