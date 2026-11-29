
from pathlib import Path
import numpy as np
import pandas as pd
import rasterio
from pyproj import Transformer


# ---------------------------------------------------------
# 1. PROJECT PATHS
# ---------------------------------------------------------

PROJECT_ROOT = Path(r"C:\Projects\SeismoTwin")

MASTER_DATA = PROJECT_ROOT / "data" / "processed" / "buildings_master.parquet"

RASTER_DIR = (
    PROJECT_ROOT
    / "data"
    / "raw"
    / "2023Turkey_earthquake_data"
    / "2023Turkey_earthquake_data"
    / "Influencing_factors"
)

OUTPUT_DIR = PROJECT_ROOT / "data" / "processed"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------
# 2. RASTER FILES AND OUTPUT COLUMN NAMES
# ---------------------------------------------------------

RASTERS = {
    "DEM.tif": "dem_raw",
    "Epicenter.tif": "epicenter_raw",
    "Fault.tif": "fault_raw",
    "Lithology.tif": "lithology_raw",
    "PGV.tif": "pgv_raw",
}


# ---------------------------------------------------------
# 3. CHECK INPUT FILES
# ---------------------------------------------------------

print("\n" + "=" * 65)
print("SEISMOTWIN - RASTER FEATURE INSPECTION")
print("=" * 65)

if not MASTER_DATA.exists():
    raise FileNotFoundError(
        f"Building master dataset not found:\n{MASTER_DATA}"
    )

for filename in RASTERS:
    raster_path = RASTER_DIR / filename

    if not raster_path.exists():
        raise FileNotFoundError(
            f"Raster file not found:\n{raster_path}"
        )

print("\nAll five raster files found.")
print("Loading building master dataset...")


# ---------------------------------------------------------
# 4. LOAD BUILDING LOCATIONS
# ---------------------------------------------------------

buildings = pd.read_parquet(MASTER_DATA)

required_columns = [
    "building_id",
    "region",
    "damage_lev",
    "latitude",
    "longitude",
]

missing_columns = [
    column
    for column in required_columns
    if column not in buildings.columns
]

if missing_columns:
    raise ValueError(
        f"Missing required columns: {missing_columns}"
    )

print(f"Buildings loaded: {len(buildings):,}")

# Use only the columns needed for raster sampling.
samples = buildings[required_columns].copy()


# ---------------------------------------------------------
# 5. SAMPLE EACH RASTER AT BUILDING CENTROIDS
# ---------------------------------------------------------

for filename, output_column in RASTERS.items():

    raster_path = RASTER_DIR / filename

    print("\n" + "-" * 65)
    print(f"Processing: {filename}")
    print("-" * 65)

    with rasterio.open(raster_path) as src:

        print(f"Raster CRS: {src.crs}")
        print(f"Raster dimensions: {src.width} x {src.height}")
        print(f"Raster NoData value: {src.nodata}")

        if src.crs is None:
            raise ValueError(
                f"{filename} has no CRS information."
            )

        # Building coordinates are stored in EPSG:4326.
        # Transform them only if the raster uses another CRS.
        if src.crs.to_epsg() == 4326:
            x_coordinates = samples["longitude"].to_numpy()
            y_coordinates = samples["latitude"].to_numpy()

        else:
            transformer = Transformer.from_crs(
                "EPSG:4326",
                src.crs,
                always_xy=True,
            )

            x_coordinates, y_coordinates = transformer.transform(
                samples["longitude"].to_numpy(),
                samples["latitude"].to_numpy(),
            )

        coordinates = list(
            zip(x_coordinates, y_coordinates)
        )

        # Rasterio samples only the pixels at the requested
        # coordinates. It does not load the entire raster.
        sampled_values = list(
            src.sample(
                coordinates,
                indexes=1,
                masked=True,
            )
        )

        sampled_array = np.ma.asarray(
            sampled_values
        ).reshape(-1)

        raw_values = np.asarray(
            sampled_array.data,
            dtype="float64",
        )

        invalid_mask = np.ma.getmaskarray(
            sampled_array
        )

        invalid_mask = (
            invalid_mask
            | ~np.isfinite(raw_values)
        )

        # Store missing raster values as NaN.
        raw_values[invalid_mask] = np.nan

        samples[output_column] = raw_values

        valid_count = int(
            np.isfinite(raw_values).sum()
        )

        missing_count = len(raw_values) - valid_count

        print(f"Buildings sampled: {len(raw_values):,}")
        print(f"Valid raster samples: {valid_count:,}")
        print(f"Missing/NoData samples: {missing_count:,}")

        if valid_count == 0:
            print("WARNING: No valid samples found.")
            continue

        valid_values = raw_values[
            np.isfinite(raw_values)
        ]

        print("\nValue statistics:")
        print(f"Minimum: {np.min(valid_values):.4f}")
        print(f"Maximum: {np.max(valid_values):.4f}")
        print(f"Mean: {np.mean(valid_values):.4f}")
        print(f"Median: {np.median(valid_values):.4f}")

        print("\nPercentiles:")
        for percentile in [5, 25, 50, 75, 95]:
            value = np.percentile(
                valid_values,
                percentile,
            )

            print(
                f"{percentile}th percentile: {value:.4f}"
            )

        # Show value frequencies for encoded/categorical
        # layers without assuming their semantic meaning.
        if filename in [
            "Epicenter.tif",
            "Fault.tif",
            "Lithology.tif",
        ]:

            frequency = (
                pd.Series(valid_values)
                .value_counts()
                .sort_index()
            )

            print("\nObserved raw value frequencies:")

            print(
                frequency.head(30).to_string()
            )

            if len(frequency) > 30:
                print(
                    f"... and {len(frequency) - 30} more unique values"
                )


# ---------------------------------------------------------
# 6. REGION-WISE RASTER SUMMARY
# ---------------------------------------------------------

raster_columns = list(RASTERS.values())

print("\n" + "=" * 65)
print("REGION-WISE RASTER SUMMARY")
print("=" * 65)

for column in raster_columns:

    print(f"\nFeature: {column}")

    summary = (
        samples.groupby("region")[column]
        .agg(["count", "mean", "std", "min", "median", "max"])
        .round(4)
    )

    print(summary.to_string())


# ---------------------------------------------------------
# 7. CHECK MISSING VALUES
# ---------------------------------------------------------

print("\n" + "=" * 65)
print("MISSING VALUE CHECK")
print("=" * 65)

print(
    samples[raster_columns]
    .isna()
    .sum()
    .to_string()
)


# ---------------------------------------------------------
# 8. SAVE RAW SAMPLED FEATURES
# ---------------------------------------------------------

parquet_output = (
    OUTPUT_DIR / "buildings_raster_samples_raw.parquet"
)

csv_output = (
    OUTPUT_DIR / "buildings_raster_samples_raw.csv"
)

samples.to_parquet(
    parquet_output,
    index=False,
)

samples.to_csv(
    csv_output,
    index=False,
)


# ---------------------------------------------------------
# 9. SAVE INSPECTION SUMMARY
# ---------------------------------------------------------

summary_output = (
    OUTPUT_DIR / "raster_inspection_summary.txt"
)

with open(
    summary_output,
    "w",
    encoding="utf-8",
) as file:

    file.write("SEISMOTWIN - RASTER INSPECTION SUMMARY\n")
    file.write("=" * 60 + "\n\n")

    file.write(
        f"Total buildings: {len(samples):,}\n\n"
    )

    file.write("Raster feature statistics:\n\n")

    file.write(
        samples[raster_columns]
        .describe()
        .round(4)
        .to_string()
    )

    file.write("\n\nMissing values:\n")

    file.write(
        samples[raster_columns]
        .isna()
        .sum()
        .to_string()
    )

    file.write("\n\nRegion-wise summary:\n")

    for column in raster_columns:

        file.write(f"\n{column}\n")

        file.write(
            samples.groupby("region")[column]
            .agg(["count", "mean", "std", "min", "median", "max"])
            .round(4)
            .to_string()
        )

        file.write("\n")


# ---------------------------------------------------------
# 10. COMPLETION
# ---------------------------------------------------------

print("\n" + "=" * 65)
print("RASTER INSPECTION COMPLETED")
print("=" * 65)

print("\nSaved files:")

print(parquet_output)
print(csv_output)
print(summary_output)

print("\nTotal building records:", len(samples))

print("\nNext step:")
print("Review the sampled raster values and their meanings.")
