
from pathlib import Path

import geopandas as gpd
import pandas as pd


# ============================================================
# SEISMOTWIN - UNIFIED BUILDING DATASET
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_ROOT = (
    PROJECT_ROOT
    / "data"
    / "raw"
    / "2023Turkey_earthquake_data"
    / "2023Turkey_earthquake_data"
    / "Building_damage_data"
)

OUTPUT_DIR = PROJECT_ROOT / "data" / "processed"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

REGIONS = {
    "Antakya": "Global_GBA_Antakya.shp",
    "Jindires": "Global_GBA_Jindires.shp",
    "Nurdagi": "Global_GBA_Nurdagi.shp",
}

PROJECTED_CRS = "EPSG:32637"


def process_region(region, filename):

    print(f"\nProcessing {region}...")

    filepath = DATA_ROOT / "This_study" / filename

    if not filepath.exists():
        raise FileNotFoundError(f"Missing dataset: {filepath}")

    gdf = gpd.read_file(filepath)

    print(f"Original records: {len(gdf):,}")

    # Remove missing and empty geometries.
    gdf = gdf[
        gdf.geometry.notna()
        & ~gdf.geometry.is_empty
    ].copy()

    # Repair invalid geometries.
    invalid_count = (~gdf.geometry.is_valid).sum()

    if invalid_count:
        print(f"Repairing {invalid_count} invalid geometries.")
        gdf.geometry = gdf.geometry.make_valid()

    gdf = gdf[
        gdf.geometry.notna()
        & ~gdf.geometry.is_empty
        & gdf.geometry.is_valid
    ].copy()

    # Verify the damage label exists.
    if "damage_lev" not in gdf.columns:
        raise ValueError(
            f"damage_lev column missing in {region}"
        )

    # Preserve the original label values.
    if gdf["damage_lev"].isna().any():
        raise ValueError(
            f"Missing damage labels found in {region}"
        )

    gdf["damage_lev"] = pd.to_numeric(
        gdf["damage_lev"],
        errors="raise"
    ).astype("int64")

    unexpected_labels = set(
        gdf["damage_lev"].unique()
    ) - {1, 2, 3, 4}

    if unexpected_labels:
        raise ValueError(
            f"Unexpected labels in {region}: {unexpected_labels}"
        )

    # Generate stable identifiers within this dataset.
    gdf = gdf.reset_index(drop=True)

    gdf["building_id"] = [
        f"{region.upper()}_{i:06d}"
        for i in range(len(gdf))
    ]

    gdf["region"] = region

    # Calculate centroids in a projected CRS.
    projected = gdf.to_crs(PROJECTED_CRS)

    centroids = projected.geometry.centroid

    centroid_gdf = gpd.GeoSeries(
        centroids,
        crs=PROJECTED_CRS
    ).to_crs("EPSG:4326")

    gdf["longitude"] = centroid_gdf.x.values
    gdf["latitude"] = centroid_gdf.y.values

    # Record the source of each target label.
    gdf["label_source"] = "Global_GBA"

    # Keep only required columns.
    gdf = gdf[
        [
            "building_id",
            "region",
            "damage_lev",
            "latitude",
            "longitude",
            "label_source",
            "geometry",
        ]
    ].copy()

    print(f"Valid records: {len(gdf):,}")
    print("Damage label distribution:")
    print(gdf["damage_lev"].value_counts().sort_index())

    return gdf


def main():

    print("=" * 65)
    print("SEISMOTWIN - BUILDING MASTER DATASET")
    print("=" * 65)

    regional_datasets = []

    for region, filename in REGIONS.items():

        regional_gdf = process_region(
            region,
            filename
        )

        regional_datasets.append(regional_gdf)

    # Combine all regions.
    master = gpd.GeoDataFrame(
        pd.concat(
            regional_datasets,
            ignore_index=True
        ),
        geometry="geometry",
        crs="EPSG:4326"
    )

    # Final integrity checks.
    if master["building_id"].duplicated().any():
        raise ValueError("Duplicate building IDs detected.")

    if master.geometry.isna().any():
        raise ValueError("Missing geometries detected.")

    if master["damage_lev"].isna().any():
        raise ValueError("Missing damage labels detected.")

    # Save the complete spatial dataset.
    parquet_path = OUTPUT_DIR / "buildings_master.parquet"

    master.to_parquet(
        parquet_path,
        index=False
    )

    # Save a non-spatial CSV for easy inspection.
    csv_path = OUTPUT_DIR / "buildings_master.csv"

    master.drop(columns="geometry").to_csv(
        csv_path,
        index=False
    )

    print("\n" + "=" * 65)
    print("MASTER DATASET CREATED SUCCESSFULLY")
    print("=" * 65)

    print(f"Total buildings: {len(master):,}")
    print(f"Unique building IDs: {master['building_id'].nunique():,}")

    print("\nRegion distribution:")
    print(master["region"].value_counts())

    print("\nOverall damage distribution:")
    print(master["damage_lev"].value_counts().sort_index())

    print(f"\nGeoParquet saved: {parquet_path}")
    print(f"CSV saved: {csv_path}")

    print("\nSEISMOTWIN DATA ENGINEERING STEP COMPLETED")


if __name__ == "__main__":
    main()
