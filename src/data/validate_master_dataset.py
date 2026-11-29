
from pathlib import Path

import geopandas as gpd
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data" / "processed"

PARQUET_FILE = DATA_DIR / "buildings_master.parquet"
CSV_FILE = DATA_DIR / "buildings_master.csv"


def main():

    print("=" * 65)
    print("SEISMOTWIN - MASTER DATASET VALIDATION")
    print("=" * 65)

    # Check that both output files exist.
    assert PARQUET_FILE.exists(), "Parquet file missing!"
    assert CSV_FILE.exists(), "CSV file missing!"

    # Reload saved datasets.
    gdf = gpd.read_parquet(PARQUET_FILE)
    df = pd.read_csv(CSV_FILE)

    print("\n1. FILE VALIDATION")
    print("Parquet records:", len(gdf))
    print("CSV records:", len(df))

    assert len(gdf) == len(df), "Record counts do not match!"

    # Check required columns.
    required_columns = [
        "building_id",
        "region",
        "damage_lev",
        "latitude",
        "longitude",
        "label_source",
        "geometry",
    ]

    for column in required_columns:
        assert column in gdf.columns, f"Missing column: {column}"

    print("\n2. IDENTIFIER VALIDATION")

    assert gdf["building_id"].is_unique
    assert gdf["building_id"].notna().all()

    print("All building IDs are unique.")

    print("\n3. DAMAGE LABEL VALIDATION")

    print(gdf["damage_lev"].value_counts().sort_index())

    assert gdf["damage_lev"].notna().all()
    assert set(gdf["damage_lev"].unique()) == {1, 2, 3, 4}

    print("All damage labels are valid.")

    print("\n4. REGION VALIDATION")

    print(gdf["region"].value_counts())

    expected_regions = {"Antakya", "Jindires", "Nurdagi"}

    assert set(gdf["region"].unique()) == expected_regions

    print("All expected regions are present.")

    print("\n5. COORDINATE VALIDATION")

    assert gdf["latitude"].notna().all()
    assert gdf["longitude"].notna().all()

    assert gdf["latitude"].between(-90, 90).all()
    assert gdf["longitude"].between(-180, 180).all()

    print("Latitude range:", gdf["latitude"].min(), "to", gdf["latitude"].max())
    print("Longitude range:", gdf["longitude"].min(), "to", gdf["longitude"].max())

    print("Coordinates are within valid geographic ranges.")

    print("\n6. GEOMETRY VALIDATION")

    print("CRS:", gdf.crs)
    print("Geometry types:")
    print(gdf.geometry.geom_type.value_counts())

    assert gdf.crs is not None
    assert gdf.crs.to_epsg() == 4326
    assert gdf.geometry.notna().all()
    assert (~gdf.geometry.is_empty).all()
    assert gdf.geometry.is_valid.all()

    print("All geometries are valid.")

    print("\n7. FINAL VALIDATION")

    print("Total records:", len(gdf))
    print("Unique IDs:", gdf["building_id"].nunique())
    print("Missing values by column:")
    print(gdf.drop(columns="geometry").isna().sum())

    print("\n" + "=" * 65)
    print("ALL MASTER DATASET VALIDATION CHECKS PASSED")
    print("=" * 65)


if __name__ == "__main__":
    main()
