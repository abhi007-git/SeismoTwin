
from pathlib import Path
import json

import numpy as np
import pandas as pd
import geopandas as gpd
from scipy.spatial import cKDTree


ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
MASTER = ROOT / "data" / "processed" / "buildings_modeling.parquet"
OUT = ROOT / "experiments" / "dashboard_data_readiness"

REGIONS = ["antakya", "jindires", "nurdagi"]
PROJECTED_CRS = "EPSG:32637"


def find_shapefiles():
    files = list(RAW.rglob("*.shp"))
    matches = {}

    for region in REGIONS:
        candidates = [
            p for p in files
            if "global_gba" in p.name.lower()
            and region in p.name.lower()
        ]
        matches[region] = candidates

    return matches


def inspect_candidate(path, region, master):
    result = {
        "region": region,
        "shapefile": str(path.relative_to(ROOT)),
        "error": None,
    }

    try:
        gdf = gpd.read_file(path)

        result["feature_count"] = len(gdf)
        result["crs"] = str(gdf.crs)
        result["fields"] = list(gdf.columns)
        result["geometry_types"] = (
            gdf.geometry.geom_type.value_counts().to_dict()
        )
        result["empty_geometries"] = int(
            gdf.geometry.is_empty.sum()
        )
        result["invalid_geometries"] = int(
            (~gdf.geometry.is_valid).sum()
        )
        result["missing_geometry"] = int(
            gdf.geometry.isna().sum()
        )

        if gdf.crs is None:
            result["error"] = "Shapefile has no CRS"
            return result

        if "damage_lev" not in gdf.columns:
            result["error"] = "damage_lev field missing"
            return result

        region_data = master[
            master["region"].astype(str).str.lower() == region
        ].copy()

        result["master_building_count"] = len(region_data)

        if region_data.empty:
            result["error"] = "No corresponding master records"
            return result

        if not {"latitude", "longitude"}.issubset(region_data.columns):
            result["error"] = "Master latitude/longitude missing"
            return result

        # Remove unusable geometries.
        valid = (
            gdf.geometry.notna()
            & ~gdf.geometry.is_empty
            & gdf.geometry.is_valid
        )

        gdf = gdf.loc[valid].copy()

        # Convert polygon centroids to projected coordinates.
        projected = gdf.to_crs(PROJECTED_CRS)
        centroids = projected.geometry.centroid

        polygon_xy = np.column_stack([
            centroids.x.to_numpy(),
            centroids.y.to_numpy(),
        ])

        # Convert master coordinates to the same CRS.
        points = gpd.GeoDataFrame(
            region_data,
            geometry=gpd.points_from_xy(
                region_data["longitude"],
                region_data["latitude"],
            ),
            crs="EPSG:4326",
        ).to_crs(PROJECTED_CRS)

        point_xy = np.column_stack([
            points.geometry.x.to_numpy(),
            points.geometry.y.to_numpy(),
        ])

        # Shapefile polygons -> nearest master building.
        point_tree = cKDTree(point_xy)
        polygon_distances, nearest_points = point_tree.query(
            polygon_xy,
            k=1,
        )

        # Master buildings -> nearest polygon centroid.
        polygon_tree = cKDTree(polygon_xy)
        point_distances, nearest_polygons = polygon_tree.query(
            point_xy,
            k=1,
        )

        polygon_labels = pd.to_numeric(
            gdf["damage_lev"],
            errors="coerce",
        ).to_numpy()

        master_labels = pd.to_numeric(
            region_data["damage_lev"],
            errors="coerce",
        ).to_numpy()

        matched_master_labels = master_labels[nearest_points]

        valid_label_pairs = (
            np.isfinite(polygon_labels)
            & np.isfinite(matched_master_labels)
        )

        label_agreement = (
            polygon_labels[valid_label_pairs]
            == matched_master_labels[valid_label_pairs]
        )

        unique_matched_points = len(np.unique(nearest_points))

        result.update({
            "valid_polygon_count": len(gdf),
            "master_point_count": len(points),

            "polygon_to_master_median_distance_m": float(
                np.median(polygon_distances)
            ),
            "polygon_to_master_p95_distance_m": float(
                np.percentile(polygon_distances, 95)
            ),
            "polygon_to_master_within_1m": int(
                (polygon_distances <= 1).sum()
            ),
            "polygon_to_master_within_5m": int(
                (polygon_distances <= 5).sum()
            ),
            "polygon_to_master_within_10m": int(
                (polygon_distances <= 10).sum()
            ),

            "master_to_polygon_median_distance_m": float(
                np.median(point_distances)
            ),
            "master_to_polygon_p95_distance_m": float(
                np.percentile(point_distances, 95)
            ),
            "master_to_polygon_within_5m": int(
                (point_distances <= 5).sum()
            ),

            "unique_master_points_matched": unique_matched_points,
            "duplicate_nearest_point_matches": int(
                len(nearest_points) - unique_matched_points
            ),

            "label_comparison_count": int(
                valid_label_pairs.sum()
            ),
            "label_agreement_fraction": (
                float(label_agreement.mean())
                if len(label_agreement) else None
            ),
            "label_agreement_within_5m": (
                float(
                    (
                        polygon_labels[
                            valid_label_pairs
                            & (polygon_distances <= 5)
                        ]
                        ==
                        matched_master_labels[
                            valid_label_pairs
                            & (polygon_distances <= 5)
                        ]
                    ).mean()
                )
                if (
                    valid_label_pairs
                    & (polygon_distances <= 5)
                ).sum() else None
            ),
        })

    except Exception as error:
        result["error"] = repr(error)

    return result


def main():
    print("=" * 76)
    print("SEISMOTWIN DASHBOARD GEOMETRY ALIGNMENT AUDIT")
    print("=" * 76)

    OUT.mkdir(parents=True, exist_ok=True)

    master = pd.read_parquet(MASTER)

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

    print(f"\nMaster dataset: {len(master):,} buildings")

    candidates = find_shapefiles()
    results = []

    print("\nDiscovered shapefile candidates:")

    for region, paths in candidates.items():
        print(f"\n{region}: {len(paths)} candidate(s)")

        for path in paths:
            print(f"  {path}")

            results.append(
                inspect_candidate(path, region, master)
            )

    report = pd.DataFrame(results)

    csv_path = OUT / "geometry_alignment_results.csv"
    report.to_csv(csv_path, index=False)

    summary = {
        "master_dataset": str(MASTER.relative_to(ROOT)),
        "master_buildings": len(master),
        "candidate_counts": {
            region: len(paths)
            for region, paths in candidates.items()
        },
        "candidate_results": results,
        "important_limitation": (
            "Nearest-centroid matching is diagnostic. "
            "It does not independently prove building identity "
            "or ground-truth label provenance."
        ),
    }

    json_path = OUT / "geometry_alignment_report.json"

    with open(json_path, "w", encoding="utf-8") as file:
        json.dump(summary, file, indent=4, default=str)

    print("\n" + "=" * 76)
    print("AUDIT COMPLETE")
    print("=" * 76)

    if report.empty:
        print("No candidate Global_GBA shapefiles found.")
    else:
        print(
            report[
                [
                    "region",
                    "feature_count",
                    "master_building_count",
                    "polygon_to_master_median_distance_m",
                    "polygon_to_master_p95_distance_m",
                    "label_agreement_within_5m",
                    "error",
                ]
            ].to_string(index=False)
        )

    print(f"\nCSV: {csv_path}")
    print(f"JSON: {json_path}")

    print(
        "\nDo not treat nearest-centroid matches as verified "
        "building identities without additional validation."
    )


if __name__ == "__main__":
    main()
