
from pathlib import Path

import numpy as np
import pandas as pd


# =========================================================
# CONFIGURATION
# =========================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

NODE_PATH = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "building_graph_nodes_50m.parquet"
)

EDGE_PATH = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "building_graph_edges_50m.parquet"
)

PREDICTIONS_PATH = (
    PROJECT_ROOT
    / "experiments"
    / "spatial_block"
    / "spatial_block_predictions.csv"
)

OUTPUT_DIR = (
    PROJECT_ROOT
    / "reports"
    / "results"
)

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


# =========================================================
# LOAD DATA
# =========================================================

print("=" * 75)
print("SEISMOTWIN GNN SPATIAL LEAKAGE AUDIT")
print("=" * 75)

nodes = pd.read_parquet(NODE_PATH)
edges = pd.read_parquet(EDGE_PATH)
predictions = pd.read_csv(PREDICTIONS_PATH)

print("\nGraph nodes:", len(nodes))
print("Undirected graph edges:", len(edges))
print("Prediction records:", len(predictions))


# =========================================================
# RECOVER ONE FOLD ASSIGNMENT PER BUILDING
# =========================================================

# Each building appears twice in the predictions file:
# once for MajorityBaseline and once for RandomForest.
#
# We only need the RandomForest records to recover
# the spatial fold assignment.

rf_assignments = predictions[
    predictions["model"] == "RandomForest"
].copy()

if rf_assignments["building_id"].duplicated().any():
    raise ValueError(
        "Duplicate building IDs in RandomForest assignments."
    )

if rf_assignments["building_id"].nunique() != len(nodes):
    raise ValueError(
        "RandomForest assignment count does not match graph nodes."
    )

assignment_columns = [
    "building_id",
    "region",
    "fold",
    "spatial_block",
]

assignments = rf_assignments[
    assignment_columns
].copy()

# Verify every building belongs to exactly one fold.
if assignments["building_id"].nunique() != len(assignments):
    raise ValueError("Some buildings have multiple fold assignments.")

# =========================================================
# MAP ASSIGNMENTS TO GRAPH NODE ORDER
# =========================================================

# node_index is the exact index used in edge_metadata
# and in the PyTorch Geometric graph.

node_table = nodes[
    ["node_index", "building_id", "region"]
].merge(
    assignments,
    on="building_id",
    how="left",
    suffixes=("_graph", "_fold"),
    validate="one_to_one",
)

if node_table["fold"].isna().any():
    raise ValueError(
        "Some graph nodes have no spatial fold assignment."
    )

if (
    node_table["region_graph"]
    != node_table["region_fold"]
).any():
    raise ValueError(
        "Region mismatch between graph and fold assignments."
    )

node_table = node_table.sort_values(
    "node_index"
).reset_index(drop=True)

if not np.array_equal(
    node_table["node_index"].to_numpy(),
    np.arange(len(nodes)),
):
    raise ValueError("Unexpected graph node indexing.")

print("\nNode-to-fold mapping: PASSED")
print("Mapped buildings:", len(node_table))

# =========================================================
# VALIDATE SPATIAL BLOCK ASSIGNMENTS
# =========================================================

block_fold_counts = (
    assignments.groupby(
        ["region", "spatial_block"]
    )["fold"]
    .nunique()
)

blocks_split_across_folds = int(
    (block_fold_counts > 1).sum()
)

print("\nSpatial block validation:")
print(
    "Blocks assigned to multiple folds:",
    blocks_split_across_folds,
)

if blocks_split_across_folds != 0:
    raise ValueError(
        "A spatial block appears in multiple folds."
    )

# =========================================================
# MAP NODE SPLITS TO EDGES
# =========================================================

source = edges["source_node"].to_numpy(dtype=np.int64)
target = edges["target_node"].to_numpy(dtype=np.int64)

distances = edges["distance_m"].to_numpy(dtype=np.float64)

if len(source) != len(target):
    raise ValueError("Edge endpoint arrays have different lengths.")

if len(source) != len(distances):
    raise ValueError("Edge distances do not match edge count.")

if (
    source.min() < 0
    or target.min() < 0
    or source.max() >= len(nodes)
    or target.max() >= len(nodes)
):
    raise ValueError("Invalid node index in edge metadata.")

node_regions = node_table["region_graph"].to_numpy()
node_folds = node_table["fold"].to_numpy()

if np.any(node_regions[source] != node_regions[target]):
    raise ValueError("Cross-region graph edges detected.")

print("\nGraph edge integrity: PASSED")
print("Cross-region edges: 0")

# =========================================================
# AUDIT EVERY REGION AND TEST FOLD
# =========================================================

results = []

regions = sorted(node_table["region_graph"].unique())
fold_numbers = sorted(node_table["fold"].unique())

for region in regions:

    region_node_mask = node_regions == region

    region_edge_mask = (
        (node_regions[source] == region)
        & (node_regions[target] == region)
    )

    region_edge_indices = np.flatnonzero(
        region_edge_mask
    )

    print("\n" + "=" * 75)
    print("REGION:", region)
    print("=" * 75)

    for fold in fold_numbers:

        # In this fold, nodes assigned to fold k are test nodes.
        # All other nodes in this region are training nodes.

        test_node_mask = (
            region_node_mask
            & (node_folds == fold)
        )

        train_node_mask = (
            region_node_mask
            & (node_folds != fold)
        )

        test_nodes = int(test_node_mask.sum())
        train_nodes = int(train_node_mask.sum())

        if test_nodes == 0:
            continue

        edge_source = source[region_edge_indices]
        edge_target = target[region_edge_indices]
        edge_distance = distances[region_edge_indices]

        source_is_test = (
            node_folds[edge_source] == fold
        )

        target_is_test = (
            node_folds[edge_target] == fold
        )

        # Each edge in the metadata is undirected and appears once.

        test_test = (
            source_is_test
            & target_is_test
        )

        train_train = (
            ~source_is_test
            & ~target_is_test
        )

        train_test = (
            source_is_test
            != target_is_test
        )

        test_test_count = int(test_test.sum())
        train_train_count = int(train_train.sum())
        train_test_count = int(train_test.sum())

        # Test nodes that have at least one training neighbour.
        cross_source = edge_source[train_test]
        cross_target = edge_target[train_test]

        test_endpoints = np.where(
            source_is_test[train_test],
            cross_source,
            cross_target,
        )

        train_endpoints = np.where(
            source_is_test[train_test],
            cross_target,
            cross_source,
        )

        test_nodes_with_train_neighbour = int(
            np.unique(test_endpoints).size
        )

        train_nodes_with_test_neighbour = int(
            np.unique(train_endpoints).size
        )

        cross_edge_distances = edge_distance[train_test]

        if train_test_count > 0:
            mean_cross_distance = float(
                cross_edge_distances.mean()
            )
            max_cross_distance = float(
                cross_edge_distances.max()
            )
        else:
            mean_cross_distance = 0.0
            max_cross_distance = 0.0

        total_edges = (
            test_test_count
            + train_train_count
            + train_test_count
        )

        if total_edges != len(region_edge_indices):
            raise ValueError(
                "Edge classification count mismatch."
            )

        result = {
            "region": region,
            "fold": int(fold),
            "train_nodes": train_nodes,
            "test_nodes": test_nodes,
            "train_train_edges": train_train_count,
            "test_test_edges": test_test_count,
            "train_test_cross_edges": train_test_count,
            "test_nodes_with_train_neighbour":
                test_nodes_with_train_neighbour,
            "train_nodes_with_test_neighbour":
                train_nodes_with_test_neighbour,
            "test_nodes_with_train_neighbour_pct": (
                100.0
                * test_nodes_with_train_neighbour
                / test_nodes
            ),
            "mean_cross_edge_distance_m":
                mean_cross_distance,
            "max_cross_edge_distance_m":
                max_cross_distance,
        }

        results.append(result)

        print(f"\nFold {fold}")
        print("Training nodes:", train_nodes)
        print("Test nodes:", test_nodes)
        print("Train-train edges:", train_train_count)
        print("Test-test edges:", test_test_count)
        print("Train-test crossing edges:", train_test_count)

        print(
            "Test nodes with training neighbours:",
            test_nodes_with_train_neighbour,
            f"({result['test_nodes_with_train_neighbour_pct']:.2f}%)",
        )

        print(
            "Training nodes with test neighbours:",
            train_nodes_with_test_neighbour,
        )

        print(
            "Mean crossing-edge distance:",
            round(mean_cross_distance, 2),
            "m",
        )

        print(
            "Maximum crossing-edge distance:",
            round(max_cross_distance, 2),
            "m",
        )


# =========================================================
# SAVE RESULTS
# =========================================================

results_df = pd.DataFrame(results)

output_path = (
    OUTPUT_DIR
    / "gnn_spatial_leakage_audit.csv"
)

mapping_path = (
    OUTPUT_DIR
    / "gnn_node_fold_mapping.parquet"
)

results_df.to_csv(
    output_path,
    index=False,
)

node_table[
    [
        "node_index",
        "building_id",
        "region_graph",
        "fold",
        "spatial_block",
    ]
].to_parquet(
    mapping_path,
    index=False,
)

# =========================================================
# SUMMARY
# =========================================================

print("\n" + "=" * 75)
print("SPATIAL LEAKAGE AUDIT SUMMARY")
print("=" * 75)

print("\nTotal region-fold evaluations:", len(results_df))

print(
    "Total train-test crossing edges:",
    int(results_df["train_test_cross_edges"].sum()),
)

print(
    "Total test nodes with training neighbours:",
    int(
        results_df[
            "test_nodes_with_train_neighbour"
        ].sum()
    ),
)

print("\nResults by region:")
print(
    results_df.groupby("region")[
        [
            "train_test_cross_edges",
            "test_nodes_with_train_neighbour",
            "test_nodes",
        ]
    ].sum().to_string()
)

print("\nSaved audit:", output_path)
print("Saved node mapping:", mapping_path)

print("\nSPATIAL LEAKAGE AUDIT COMPLETED.")
