
from pathlib import Path

import numpy as np
import pandas as pd
import networkx as nx
import torch

from scipy.spatial import cKDTree
from pyproj import Transformer
from torch_geometric.data import Data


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

OUTPUT_DIR = PROJECT_ROOT / "data" / "processed"
REPORT_DIR = PROJECT_ROOT / "reports" / "results"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
REPORT_DIR.mkdir(parents=True, exist_ok=True)

RADIUS_METRES = 50

FEATURES = [
    "dem_raw",
    "epicenter_raw",
    "fault_raw",
    "lithology_raw",
    "pgv_raw",
]

TARGET = "damage_lev"

DEVICE = "cuda" if torch.cuda.is_available() else "cpu"


# =========================================================
# LOAD AND VALIDATE INPUT DATA
# =========================================================

print("=" * 75)
print("SEISMOTWIN BUILDING GRAPH CONSTRUCTION")
print("=" * 75)

df = pd.read_parquet(INPUT_PATH)

print("\nBuildings loaded:", len(df))

required_columns = [
    "building_id",
    "region",
    "latitude",
    "longitude",
    TARGET,
] + FEATURES

missing_columns = [
    col for col in required_columns
    if col not in df.columns
]

if missing_columns:
    raise ValueError(
        f"Missing required columns: {missing_columns}"
    )

if df[required_columns].isna().any().any():
    raise ValueError("Missing values detected.")

if df["building_id"].duplicated().any():
    raise ValueError("Duplicate building IDs detected.")

if not set(df[TARGET].unique()).issubset({1, 2, 3, 4}):
    raise ValueError("Unexpected target labels detected.")

# Deterministic node ordering.
df = df.sort_values(
    ["region", "building_id"]
).reset_index(drop=True)

print("Unique building IDs: PASSED")
print("Target labels: PASSED")
print("Missing-value check: PASSED")

# =========================================================
# PROJECT COORDINATES TO METRES
# =========================================================

# All three study regions are within UTM Zone 37N.
# This allows distances to be measured in metres.

transformer = Transformer.from_crs(
    "EPSG:4326",
    "EPSG:32637",
    always_xy=True,
)

x_coords, y_coords = transformer.transform(
    df["longitude"].to_numpy(),
    df["latitude"].to_numpy(),
)

coordinates = np.column_stack([
    x_coords,
    y_coords,
])

if not np.isfinite(coordinates).all():
    raise ValueError("Invalid projected coordinates.")

df["x_m"] = coordinates[:, 0]
df["y_m"] = coordinates[:, 1]

print("\nCoordinate projection: EPSG:4326 -> EPSG:32637")
print("Projected coordinates: PASSED")

# =========================================================
# BUILD GRAPH
# =========================================================

# Each building becomes one node.
#
# Two buildings become neighbours if:
# 1. They belong to the same region.
# 2. Their centroid distance is <= RADIUS_METRES.
#
# No edges are created between different regions.

number_of_nodes = len(df)

edge_pairs = []
edge_distances = []

graph = nx.Graph()

graph.add_nodes_from(range(number_of_nodes))

region_statistics = []

for region in sorted(df["region"].unique()):

    region_indices = np.flatnonzero(
        df["region"].to_numpy() == region
    )

    region_coordinates = coordinates[region_indices]

    tree = cKDTree(region_coordinates)

    # Query each unique undirected pair once.
    pairs = tree.query_pairs(
        r=RADIUS_METRES,
        output_type="ndarray",
    )

    if len(pairs) > 0:

        local_source = pairs[:, 0]
        local_target = pairs[:, 1]

        global_source = region_indices[local_source]
        global_target = region_indices[local_target]

        distances = np.linalg.norm(
            coordinates[global_source]
            - coordinates[global_target],
            axis=1,
        )

        for source, target, distance in zip(
            global_source,
            global_target,
            distances,
        ):

            source = int(source)
            target = int(target)
            distance = float(distance)

            edge_pairs.append((source, target))
            edge_distances.append(distance)

            graph.add_edge(
                source,
                target,
                distance_m=distance,
            )

    else:
        distances = np.array([])

    region_statistics.append({
        "region": region,
        "buildings": len(region_indices),
        "undirected_edges": len(pairs),
        "isolated_buildings": sum(
            1 for node in region_indices
            if graph.degree[node] == 0
        ),
        "connected_components": (
            nx.number_connected_components(
                graph.subgraph(region_indices)
            )
        ),
    })

    print(f"\nRegion: {region}")
    print("Buildings:", len(region_indices))
    print("Undirected edges:", len(pairs))

# =========================================================
# CONVERT EDGES TO PYTORCH GEOMETRIC FORMAT
# =========================================================

if edge_pairs:

    undirected_edges = np.asarray(
        edge_pairs,
        dtype=np.int64,
    )

    undirected_distances = np.asarray(
        edge_distances,
        dtype=np.float32,
    )

    # Add reverse edges so message passing works in both directions.
    source = np.concatenate([
        undirected_edges[:, 0],
        undirected_edges[:, 1],
    ])

    target = np.concatenate([
        undirected_edges[:, 1],
        undirected_edges[:, 0],
    ])

    directed_edge_index = np.vstack([
        source,
        target,
    ])

    directed_edge_attr = np.concatenate([
        undirected_distances,
        undirected_distances,
    ]).reshape(-1, 1)

else:

    directed_edge_index = np.empty(
        (2, 0),
        dtype=np.int64,
    )

    directed_edge_attr = np.empty(
        (0, 1),
        dtype=np.float32,
    )

edge_index = torch.tensor(
    directed_edge_index,
    dtype=torch.long,
)

edge_attr = torch.tensor(
    directed_edge_attr,
    dtype=torch.float32,
)

# =========================================================
# CREATE NODE FEATURES AND TARGET
# =========================================================

# IMPORTANT:
# These are raw input features.
# Scaling will be fitted using training nodes only
# during the model training stage.

node_features = torch.tensor(
    df[FEATURES].to_numpy(dtype=np.float32),
    dtype=torch.float32,
)

node_labels = torch.tensor(
    df[TARGET].to_numpy(dtype=np.int64),
    dtype=torch.long,
)

region_names = sorted(df["region"].unique())

region_to_id = {
    name: index
    for index, name in enumerate(region_names)
}

region_ids = torch.tensor(
    df["region"].map(region_to_id).to_numpy(),
    dtype=torch.long,
)

pyg_graph = Data(
    x=node_features,
    y=node_labels,
    edge_index=edge_index,
    edge_attr=edge_attr,
    region_id=region_ids,
    num_nodes=number_of_nodes,
)

# Metadata is stored in matching node order.
pyg_graph.building_id = df["building_id"].tolist()
pyg_graph.region_name = df["region"].tolist()

pyg_graph.validate(raise_on_error=True)

print("\nPyTorch Geometric graph created.")
print("Nodes:", pyg_graph.num_nodes)
print("Directed edges:", pyg_graph.edge_index.shape[1])
print("Node feature shape:", tuple(pyg_graph.x.shape))
print("Edge attribute shape:", tuple(pyg_graph.edge_attr.shape))

# =========================================================
# GRAPH VALIDATION
# =========================================================

print("\n" + "=" * 75)
print("GRAPH INTEGRITY VALIDATION")
print("=" * 75)

# No self-loops.
self_loops = (
    edge_index[0] == edge_index[1]
).sum().item()

# All distances must be within the radius.
maximum_distance = (
    float(edge_attr.max())
    if edge_attr.numel() > 0
    else 0.0
)

# Every edge must connect buildings in the same region.
source_regions = region_ids[edge_index[0]]
target_regions = region_ids[edge_index[1]]

cross_region_edges = (
    source_regions != target_regions
).sum().item()

# Every edge must have its reverse edge.
edge_set = set(
    map(tuple, edge_index.t().tolist())
)

asymmetric_edges = sum(
    1
    for source, target in edge_set
    if (target, source) not in edge_set
)

# Every node must have exactly one target.
assert len(node_labels) == number_of_nodes

assert self_loops == 0
assert maximum_distance <= RADIUS_METRES + 0.01
assert cross_region_edges == 0
assert asymmetric_edges == 0

print("Self-loops:", self_loops)
print("Cross-region edges:", cross_region_edges)
print("Asymmetric edges:", asymmetric_edges)
print("Maximum edge distance:", round(maximum_distance, 3), "m")

print("Node-label alignment: PASSED")
print("Radius constraint: PASSED")
print("Region isolation: PASSED")
print("Bidirectional edges: PASSED")

# =========================================================
# GRAPH STRUCTURE STATISTICS
# =========================================================

degrees = np.array([
    graph.degree[node]
    for node in range(number_of_nodes)
])

total_undirected_edges = graph.number_of_edges()

connected_components = list(
    nx.connected_components(graph)
)

largest_component = max(
    (len(component) for component in connected_components),
    default=0,
)

region_stats_df = pd.DataFrame(region_statistics)

print("\n" + "=" * 75)
print("GRAPH STRUCTURE SUMMARY")
print("=" * 75)

print("Total buildings:", number_of_nodes)
print("Total undirected edges:", total_undirected_edges)
print("Total directed edges:", edge_index.shape[1])
print("Average neighbours:", round(degrees.mean(), 3))
print("Median neighbours:", float(np.median(degrees)))
print("Maximum neighbours:", int(degrees.max()))
print("Isolated buildings:", int((degrees == 0).sum()))
print("Connected components:", len(connected_components))
print("Largest component size:", largest_component)

print("\nRegion-level graph statistics:")
print(region_stats_df.to_string(index=False))

# =========================================================
# SAVE GRAPH AND METADATA
# =========================================================

graph_path = (
    OUTPUT_DIR
    / f"building_graph_radius_{RADIUS_METRES}m.pt"
)

node_metadata_path = (
    OUTPUT_DIR
    / f"building_graph_nodes_{RADIUS_METRES}m.parquet"
)

edge_metadata_path = (
    OUTPUT_DIR
    / f"building_graph_edges_{RADIUS_METRES}m.parquet"
)

statistics_path = (
    REPORT_DIR
    / f"building_graph_statistics_{RADIUS_METRES}m.csv"
)

torch.save(pyg_graph, graph_path)

node_metadata = df[
    [
        "building_id",
        "region",
        TARGET,
        "latitude",
        "longitude",
        "x_m",
        "y_m",
    ] + FEATURES
].copy()

node_metadata["node_index"] = np.arange(number_of_nodes)

node_metadata.to_parquet(
    node_metadata_path,
    index=False,
)

edge_metadata = pd.DataFrame({
    "source_node": (
        undirected_edges[:, 0]
        if len(edge_pairs)
        else np.array([], dtype=int)
    ),
    "target_node": (
        undirected_edges[:, 1]
        if len(edge_pairs)
        else np.array([], dtype=int)
    ),
    "distance_m": (
        undirected_distances
        if len(edge_pairs)
        else np.array([], dtype=float)
    ),
})

if len(edge_metadata) > 0:

    edge_metadata["source_building_id"] = (
        df["building_id"].iloc[
            edge_metadata["source_node"].to_numpy()
        ].to_numpy()
    )

    edge_metadata["target_building_id"] = (
        df["building_id"].iloc[
            edge_metadata["target_node"].to_numpy()
        ].to_numpy()
    )

edge_metadata.to_parquet(
    edge_metadata_path,
    index=False,
)

region_stats_df.to_csv(
    statistics_path,
    index=False,
)

print("\n" + "=" * 75)
print("GRAPH FILES SAVED")
print("=" * 75)

print("\nPyTorch Geometric graph:")
print(graph_path)

print("\nNode metadata:")
print(node_metadata_path)

print("\nUndirected edge metadata:")
print(edge_metadata_path)

print("\nRegion statistics:")
print(statistics_path)

print("\nBUILDING GRAPH CONSTRUCTION COMPLETED.")
