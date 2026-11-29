
from pathlib import Path
import json

import numpy as np
import pandas as pd
import geopandas as gpd
from scipy.spatial import cKDTree


ROOT = Path(__file__).resolve().parents[2]

RAW = ROOT / "data" / "raw"
MASTER_PATH = ROOT / "data" / "processed" / "buildings_modeling.parquet"

OUTPUT = ROOT / "data" / "processed" / "dashboard"

REGIONS = ["antakya", "jindires", "nurdagi"]
PROJECTED_CRS = "EPSG:32637"

MAX_MATCH_DISTANCE_M = 0.01
GEOJSON_SIMPLIFY_TOLERANCE_M = 0.25


def find_shapefile(region):
    candidates = [
        p for p in RAW.rglob("*.shp")
        if "global_gba" in p.name.lower()
        and region in p.name.lower()
    ]

    if len(candidates) != 1:
        raise RuntimeError(
            f"Expected exactly one Global_GBA shapefile for "
            f"{region}; found {len(candidates)}: {candidates}"
        )

    return candidates[0]


def prepare_region(region, master):
    print(f"\nPreparing {region}...")

    path = find_shapefile(region)
    polygons = gpd.read_file(path)

    if polygons.crs is None:
        raise ValueError(f"{region}: shapefile CRS is missing")

    if "damage_lev" not in polygons.columns:
        raise ValueError(f"{region}: damage_lev is missing")

    region_master = master[
        master["region"].astype(str).str.lower() == region
    ].copy().reset_index(drop=True)

    if region_master.empty:
        raise ValueError(f"{region}: no master records")

    if polygons.geometry.isna().any():
        raise ValueError(f"{region}: missing polygon geometries")

    if polygons.geometry.is_empty.any():
        raise ValueError(f"{region}: empty polygon geometries")

    if (~polygons.geometry.is_valid).any():
        raise ValueError(f"{region}: invalid polygon geometries")

    if polygons.geometry.geom_type.isin(
        ["Polygon", "MultiPolygon"]
    ).all() is False:
        raise ValueError(f"{region}: unexpected geometry type")

    if len(polygons) != len(region_master):
        raise ValueError(
            f"{region}: polygon and master counts differ"
        )

    if region_master["building_id"].duplicated().any():
        raise ValueError(f"{region}: duplicate master building IDs")

    # Project polygon geometries and master coordinates to metres.
    projected_polygons = polygons.to_crs(PROJECTED_CRS)
    centroids = projected_polygons.geometry.centroid

    polygon_xy = np.column_stack([
        centroids.x.to_numpy(),
        centroids.y.to_numpy(),
    ])

    master_points = gpd.GeoDataFrame(
        region_master,
        geometry=gpd.points_from_xy(
            region_master["longitude"],
            region_master["latitude"],
        ),
        crs="EPSG:4326",
    ).to_crs(PROJECTED_CRS)

    master_xy = np.column_stack([
        master_points.geometry.x.to_numpy(),
        master_points.geometry.y.to_numpy(),
    ])

    # Polygon -> nearest master building.
    master_tree = cKDTree(master_xy)
    polygon_distances, polygon_to_master = master_tree.query(
        polygon_xy,
        k=1,
    )

    # Master building -> nearest polygon.
    polygon_tree = cKDTree(polygon_xy)
    master_distances, master_to_polygon = polygon_tree.query(
        master_xy,
        k=1,
    )

    # Enforce bijective nearest-neighbour matching.
    if len(np.unique(polygon_to_master)) != len(region_master):
        raise ValueError(
            f"{region}: multiple polygons map to the same building"
        )

    if len(np.unique(master_to_polygon)) != len(polygons):
        raise ValueError(
            f"{region}: multiple buildings map to the same polygon"
        )

    expected = np.arange(len(region_master))

    if not np.array_equal(polygon_to_master, expected):
        raise ValueError(
            f"{region}: polygon-to-master ordering is not one-to-one"
        )

    if not np.array_equal(master_to_polygon, expected):
        raise ValueError(
            f"{region}: master-to-polygon ordering is not one-to-one"
        )

    if polygon_distances.max() > MAX_MATCH_DISTANCE_M:
        raise ValueError(
            f"{region}: polygon matching exceeds distance threshold"
        )

    if master_distances.max() > MAX_MATCH_DISTANCE_M:
        raise ValueError(
            f"{region}: reverse matching exceeds distance threshold"
        )

    # Exact label comparison.
    polygon_labels = pd.to_numeric(
        polygons["damage_lev"],
        errors="coerce",
    ).to_numpy()

    master_labels = pd.to_numeric(
        region_master["damage_lev"],
        errors="coerce",
    ).to_numpy()

    if np.isnan(polygon_labels).any() or np.isnan(master_labels).any():
        raise ValueError(f"{region}: invalid damage labels")

    if not np.array_equal(polygon_labels, master_labels):
        raise ValueError(
            f"{region}: damage labels differ after spatial matching"
        )

    # Attach the complete master attributes to original polygons.
    output = polygons.copy()

    for column in region_master.columns:
        if column in ["geometry"]:
            continue

        if column in output.columns:
            if not np.array_equal(
                output[column].to_numpy(),
                region_master[column].to_numpy(),
            ):
                raise ValueError(
                    f"{region}: existing column {column} conflicts"
                )
        else:
            output[column] = region_master[column].to_numpy()

    # Keep the original source geometry and record the matching distance.
    output["geometry_match_distance_m"] = polygon_distances
    output["geometry_match_verified"] = True

    output = output.to_crs("EPSG:4326")

    print(f"  Buildings: {len(output):,}")
    print(f"  Unique IDs: {output['building_id'].nunique():,}")
    print(
        f"  Maximum centroid distance: "
        f"{polygon_distances.max():.12f} m"
    )
    print("  One-to-one matching: PASSED")
    print("  Damage label comparison: PASSED")

    return output


def main():
    print("=" * 76)
    print("SEISMOTWIN DASHBOARD GEOSPATIAL DATA PREPARATION")
    print("=" * 76)

    OUTPUT.mkdir(parents=True, exist_ok=True)

    master = pd.read_parquet(MASTER_PATH)

    required = {
        "building_id",
        "region",
        "damage_lev",
        "latitude",
        "longitude",
    }

    missing = required - set(master.columns)

    if missing:
        raise ValueError(
            f"Master dataset missing columns: {sorted(missing)}"
        )

    if master["building_id"].duplicated().any():
        raise ValueError("Master building IDs are not unique")

    prepared = []
    region_reports = []

    for region in REGIONS:
        region_gdf = prepare_region(region, master)
        prepared.append(region_gdf)

        region_reports.append({
            "region": region,
            "buildings": len(region_gdf),
            "unique_building_ids": int(
                region_gdf["building_id"].nunique()
            ),
            "max_match_distance_m": float(
                region_gdf["geometry_match_distance_m"].max()
            ),
            "label_agreement": True,
            "one_to_one_matching": True,
        })

    combined = gpd.GeoDataFrame(
        pd.concat(prepared, ignore_index=True),
        geometry="geometry",
        crs="EPSG:4326",
    )

    # Global integrity checks.
    if len(combined) != len(master):
        raise ValueError("Final building count does not match master")

    if combined["building_id"].duplicated().any():
        raise ValueError("Final dataset contains duplicate building IDs")

    if set(combined["building_id"]) != set(master["building_id"]):
        raise ValueError("Final building IDs do not match master IDs")

    if not combined.geometry.is_valid.all():
        raise ValueError("Final dataset contains invalid geometries")

    # Canonical full-precision GeoParquet.
    parquet_path = OUTPUT / "buildings_dashboard.parquet"
    combined.to_parquet(parquet_path, index=False)

    # Lightweight display files, one per region.
    geojson_files = []

    for region in REGIONS:
        subset = combined[
            combined["region"].astype(str).str.lower() == region
        ].copy()

        projected = subset.to_crs(PROJECTED_CRS)

        projected.geometry = projected.geometry.simplify(
            tolerance=GEOJSON_SIMPLIFY_TOLERANCE_M,
            preserve_topology=True,
        )

        display_gdf = projected.to_crs("EPSG:4326")

        path = OUTPUT / f"buildings_{region}.geojson"
        display_gdf.to_file(
            path,
            driver="GeoJSON",
        )

        geojson_files.append({
            "region": region,
            "file": path.name,
            "buildings": len(display_gdf),
            "size_bytes": path.stat().st_size,
        })

    report = {
        "project": "SeismoTwin",
        "dataset": "dashboard_geospatial_buildings",
        "total_buildings": len(combined),
        "unique_building_ids": int(
            combined["building_id"].nunique()
        ),
        "crs": "EPSG:4326",
        "source_geometry": "Original Global_GBA polygons",
        "matching_method": (
            "Bidirectional nearest-centroid matching "
            "with one-to-one identity and label checks"
        ),
        "maximum_matching_distance_m": MAX_MATCH_DISTANCE_M,
        "geojson_simplification_tolerance_m": (
            GEOJSON_SIMPLIFY_TOLERANCE_M
        ),
        "regions": region_reports,
        "display_files": geojson_files,
        "canonical_file": parquet_path.name,
        "limitations": [
            "Matching validates spatial and attribute alignment, "
            "not independent damage-label provenance.",
            "Simplified GeoJSON is for display only.",
            "Canonical GeoParquet preserves original polygon geometry.",
            "No building heights or infrastructure dependencies "
            "are inferred.",
        ],
    }

    report_path = OUTPUT / "dashboard_geospatial_manifest.json"

    with open(report_path, "w", encoding="utf-8") as file:
        json.dump(report, file, indent=4)

    print("\n" + "=" * 76)
    print("GEOSPATIAL PREPARATION PASSED")
    print("=" * 76)
    print(f"Total buildings: {len(combined):,}")
    print(f"Unique IDs: {combined['building_id'].nunique():,}")
    print(f"Canonical file: {parquet_path}")
    print(f"Manifest: {report_path}")

    print("\nGeoJSON files:")

    for item in geojson_files:
        print(
            f"  {item['file']}: "
            f"{item['buildings']:,} buildings, "
            f"{item['size_bytes'] / (1024 * 1024):.2f} MB"
        )


if __name__ == "__main__":
    main()
