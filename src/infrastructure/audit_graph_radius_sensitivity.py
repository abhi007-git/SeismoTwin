
from pathlib import Path

import numpy as np
import pandas as pd

from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from pyproj import Transformer


# =========================================================
# CONFIGURATION
# =========================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

INPUT_PATH = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "buildings_modeling.parquet"
)

OUTPUT_DIR = PROJECT_ROOT / "reports" / "results"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

RADII_METRES = [25, 50, 75, 100]

# =========================================================
# LOAD DATA
# =========================================================

print("=" * 75)
print("SEISMOTWIN GRAPH RADIUS SENSITIVITY AUDIT")
print("=" * 75)

df = pd.read_parquet(INPUT_PATH)

print("\nBuildings loaded:", len(df))

# Project coordinates into metres.
transformer = Transformer.from_crs(
    "EPSG:4326",
    "EPSG:32637",
    always_xy=True,
)

x, y = transformer.transform(
    df["longitude"].to_numpy(),
    df["latitude"].to_numpy(),
)

coordinates = np.column_stack([x, y])

if not np.isfinite(coordinates).all():
    raise ValueError("Invalid projected coordinates.")

# =========================================================
# GRAPH STATISTICS FUNCTION
# =========================================================

def calculate_graph_statistics(region_coordinates, radius):

    number_of_nodes = len(region_coordinates)

    tree = cKDTree(region_coordinates)

    pairs = tree.query_pairs(
        r=radius,
        output_type="ndarray",
    )

    if len(pairs) > 0:

        source = pairs[:, 0]
        target = pairs[:, 1]

        degrees = np.bincount(
            np.concatenate([source, target]),
            minlength=number_of_nodes,
        )

        # Build a sparse undirected adjacency matrix.
        rows = np.concatenate([source, target])
        cols = np.concatenate([target, source])

        adjacency = coo_matrix(
            (
                np.ones(len(rows), dtype=np.uint8),
                (rows, cols),
            ),
            shape=(number_of_nodes, number_of_nodes),
        ).tocsr()

    else:

        degrees = np.zeros(
            number_of_nodes,
            dtype=np.int64,
        )

        adjacency = coo_matrix(
            (number_of_nodes, number_of_nodes),
        ).tocsr()

    component_count, component_labels = connected_components(
        adjacency,
        directed=False,
        return_labels=True,
    )

    component_sizes = np.bincount(component_labels)

    return {
        "buildings": number_of_nodes,
        "undirected_edges": len(pairs),
        "average_degree": float(degrees.mean()),
        "median_degree": float(np.median(degrees)),
        "maximum_degree": int(degrees.max()),
        "isolated_buildings": int((degrees == 0).sum()),
        "connected_components": int(component_count),
        "largest_component": int(component_sizes.max()),
        "largest_component_fraction": float(
            component_sizes.max() / number_of_nodes
        ),
        "_degrees": degrees,
    }


# =========================================================
# RUN RADIUS EXPERIMENTS
# =========================================================

results = []

regions = sorted(df["region"].unique())

for radius in RADII_METRES:

    print("\n" + "-" * 75)
    print(f"RADIUS: {radius} METRES")
    print("-" * 75)

    global_degrees = []
    total_edges = 0
    total_components = 0
    largest_component = 0

    for region in regions:

        mask = df["region"].to_numpy() == region

        region_coordinates = coordinates[mask]

        stats = calculate_graph_statistics(
            region_coordinates,
            radius,
        )

        degrees = stats.pop("_degrees")

        global_degrees.append(degrees)

        total_edges += stats["undirected_edges"]
        total_components += stats["connected_components"]

        largest_component = max(
            largest_component,
            stats["largest_component"],
        )

        row = {
            "radius_m": radius,
            "region": region,
            **stats,
        }

        results.append(row)

        print(f"\nRegion: {region}")
        print("Buildings:", stats["buildings"])
        print("Undirected edges:", stats["undirected_edges"])
        print("Average degree:", round(stats["average_degree"], 2))
        print("Median degree:", stats["median_degree"])
        print("Maximum degree:", stats["maximum_degree"])
        print("Isolated buildings:", stats["isolated_buildings"])
        print("Connected components:", stats["connected_components"])
        print("Largest component:", stats["largest_component"])
        print(
            "Largest component fraction:",
            round(stats["largest_component_fraction"], 4),
        )

    combined_degrees = np.concatenate(global_degrees)

    global_row = {
        "radius_m": radius,
        "region": "ALL_REGIONS",
        "buildings": len(df),
        "undirected_edges": total_edges,
        "average_degree": float(combined_degrees.mean()),
        "median_degree": float(np.median(combined_degrees)),
        "maximum_degree": int(combined_degrees.max()),
        "isolated_buildings": int(
            (combined_degrees == 0).sum()
        ),
        "connected_components": total_components,
        "largest_component": largest_component,
        "largest_component_fraction": (
            largest_component / len(df)
        ),
    }

    results.append(global_row)

    print("\nCombined graph:")
    print("Total undirected edges:", total_edges)
    print(
        "Average degree:",
        round(global_row["average_degree"], 2),
    )
    print("Maximum degree:", global_row["maximum_degree"])
    print("Isolated buildings:", global_row["isolated_buildings"])
    print("Connected components:", total_components)
    print("Largest component:", largest_component)

# =========================================================
# SAVE RESULTS
# =========================================================

results_df = pd.DataFrame(results)

output_path = (
    OUTPUT_DIR / "graph_radius_sensitivity.csv"
)

results_df.to_csv(output_path, index=False)

print("\n" + "=" * 75)
print("RADIUS SENSITIVITY AUDIT COMPLETED")
print("=" * 75)

print("\nCombined graph comparison:")

print(
    results_df[
        results_df["region"] == "ALL_REGIONS"
    ][
        [
            "radius_m",
            "undirected_edges",
            "average_degree",
            "median_degree",
            "maximum_degree",
            "isolated_buildings",
            "connected_components",
            "largest_component",
            "largest_component_fraction",
        ]
    ].to_string(index=False)
)

print("\nSaved:", output_path)
