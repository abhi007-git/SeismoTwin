
from pathlib import Path

import numpy as np
import pandas as pd
import torch

from torch_geometric.data import Data
from torch_geometric.utils import subgraph


# =========================================================
# CONFIGURATION
# =========================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

GRAPH_PATH = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "building_graph_radius_50m.pt"
)

NODE_MAPPING_PATH = (
    PROJECT_ROOT
    / "reports"
    / "results"
    / "gnn_node_fold_mapping.parquet"
)

OUTPUT_DIR = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "gnn_spatial_folds_50m"
)

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

DEVICE = "cuda" if torch.cuda.is_available() else "cpu"


# =========================================================
# LOAD GRAPH AND FOLD ASSIGNMENTS
# =========================================================

print("=" * 75)
print("SEISMOTWIN LEAKAGE-SAFE GNN FOLD PREPARATION")
print("=" * 75)

if not GRAPH_PATH.exists():
    raise FileNotFoundError(GRAPH_PATH)

if not NODE_MAPPING_PATH.exists():
    raise FileNotFoundError(NODE_MAPPING_PATH)

# This graph was generated locally by our own script.
graph = torch.load(
    GRAPH_PATH,
    map_location="cpu",
    weights_only=False,
)

mapping = pd.read_parquet(NODE_MAPPING_PATH)

print("\nGraph nodes:", graph.num_nodes)
print("Graph directed edges:", graph.edge_index.shape[1])
print("Fold mapping rows:", len(mapping))

if graph.num_nodes != len(mapping):
    raise ValueError("Graph and mapping node counts differ.")

mapping = mapping.sort_values(
    "node_index"
).reset_index(drop=True)

if not np.array_equal(
    mapping["node_index"].to_numpy(),
    np.arange(graph.num_nodes),
):
    raise ValueError("Node indices are not sequential.")

if mapping["building_id"].tolist() != graph.building_id:
    raise ValueError(
        "Building ID ordering differs between graph and mapping."
    )

if mapping["region_graph"].tolist() != graph.region_name:
    raise ValueError(
        "Region ordering differs between graph and mapping."
    )

if mapping["fold"].isna().any():
    raise ValueError("Missing fold assignments.")

print("Node ordering: PASSED")
print("Building ID alignment: PASSED")
print("Region alignment: PASSED")


# =========================================================
# PREPARE GRAPH ARRAYS
# =========================================================

edge_index = graph.edge_index
edge_attr = graph.edge_attr

node_features = graph.x
node_labels = graph.y

node_regions = mapping["region_graph"].to_numpy()
node_folds = mapping["fold"].to_numpy()

regions = sorted(mapping["region_graph"].unique())
folds = sorted(mapping["fold"].unique())

manifest = []


# =========================================================
# CREATE TRAINING AND TESTING SUBGRAPHS
# =========================================================

for region in regions:

    print("\n" + "=" * 75)
    print("REGION:", region)
    print("=" * 75)

    region_mask = node_regions == region

    for fold in folds:

        # In this fold, nodes assigned to this fold are test nodes.
        test_mask = (
            region_mask
            & (node_folds == fold)
        )

        train_mask = (
            region_mask
            & (node_folds != fold)
        )

        train_indices = torch.tensor(
            np.flatnonzero(train_mask),
            dtype=torch.long,
        )

        test_indices = torch.tensor(
            np.flatnonzero(test_mask),
            dtype=torch.long,
        )

        if len(train_indices) == 0 or len(test_indices) == 0:
            continue

        # -------------------------------------------------
        # TRAINING INDUCED SUBGRAPH
        # -------------------------------------------------

        train_edge_index, train_edge_attr = subgraph(
            subset=train_indices,
            edge_index=edge_index,
            edge_attr=edge_attr,
            relabel_nodes=True,
            num_nodes=graph.num_nodes,
        )

        train_graph = Data(
            x=node_features[train_indices].clone(),
            y=node_labels[train_indices].clone(),
            edge_index=train_edge_index,
            edge_attr=train_edge_attr,
            num_nodes=len(train_indices),
        )

        train_graph.global_node_index = train_indices.clone()

        train_graph.building_id = [
            mapping.iloc[index]["building_id"]
            for index in train_indices.tolist()
        ]

        train_graph.region_name = region
        train_graph.fold = int(fold)
        train_graph.split = "train"

        train_graph.validate(raise_on_error=True)

        # -------------------------------------------------
        # TESTING INDUCED SUBGRAPH
        # -------------------------------------------------

        test_edge_index, test_edge_attr = subgraph(
            subset=test_indices,
            edge_index=edge_index,
            edge_attr=edge_attr,
            relabel_nodes=True,
            num_nodes=graph.num_nodes,
        )

        test_graph = Data(
            x=node_features[test_indices].clone(),
            y=node_labels[test_indices].clone(),
            edge_index=test_edge_index,
            edge_attr=test_edge_attr,
            num_nodes=len(test_indices),
        )

        test_graph.global_node_index = test_indices.clone()

        test_graph.building_id = [
            mapping.iloc[index]["building_id"]
            for index in test_indices.tolist()
        ]

        test_graph.region_name = region
        test_graph.fold = int(fold)
        test_graph.split = "test"

        test_graph.validate(raise_on_error=True)

        # -------------------------------------------------
        # VALIDATE PARTITION SEPARATION
        # -------------------------------------------------

        train_global_nodes = set(
            train_indices.tolist()
        )

        test_global_nodes = set(
            test_indices.tolist()
        )

        if train_global_nodes & test_global_nodes:
            raise ValueError("Training and test nodes overlap.")

        # Both subgraphs must contain edges only between
        # nodes from their own original partition.

        if train_graph.edge_index.numel() > 0:
            train_local_max = int(
                train_graph.edge_index.max()
            )

            if train_local_max >= train_graph.num_nodes:
                raise ValueError("Invalid training edge index.")

        if test_graph.edge_index.numel() > 0:
            test_local_max = int(
                test_graph.edge_index.max()
            )

            if test_local_max >= test_graph.num_nodes:
                raise ValueError("Invalid test edge index.")

        # -------------------------------------------------
        # SAVE GRAPHS
        # -------------------------------------------------

        train_path = (
            OUTPUT_DIR
            / f"{region.lower()}_fold_{fold}_train.pt"
        )

        test_path = (
            OUTPUT_DIR
            / f"{region.lower()}_fold_{fold}_test.pt"
        )

        torch.save(train_graph, train_path)
        torch.save(test_graph, test_path)

        # -------------------------------------------------
        # RECORD STATISTICS
        # -------------------------------------------------

        train_class_counts = torch.bincount(
            train_graph.y,
            minlength=5,
        )

        test_class_counts = torch.bincount(
            test_graph.y,
            minlength=5,
        )

        train_directed_edges = (
            train_graph.edge_index.shape[1]
        )

        test_directed_edges = (
            test_graph.edge_index.shape[1]
        )

        train_undirected_edges = train_directed_edges // 2
        test_undirected_edges = test_directed_edges // 2

        manifest.append({
            "region": region,
            "fold": int(fold),
            "train_nodes": train_graph.num_nodes,
            "test_nodes": test_graph.num_nodes,
            "train_undirected_edges": train_undirected_edges,
            "test_undirected_edges": test_undirected_edges,
            "train_class_1": int(train_class_counts[1]),
            "train_class_2": int(train_class_counts[2]),
            "train_class_3": int(train_class_counts[3]),
            "train_class_4": int(train_class_counts[4]),
            "test_class_1": int(test_class_counts[1]),
            "test_class_2": int(test_class_counts[2]),
            "test_class_3": int(test_class_counts[3]),
            "test_class_4": int(test_class_counts[4]),
            "train_file": train_path.name,
            "test_file": test_path.name,
        })

        print(f"\nFold {fold}")
        print("Training nodes:", train_graph.num_nodes)
        print("Training undirected edges:", train_undirected_edges)
        print("Test nodes:", test_graph.num_nodes)
        print("Test undirected edges:", test_undirected_edges)
        print("Train-test node overlap: 0")
        print("Subgraph validation: PASSED")


# =========================================================
# SAVE MANIFEST
# =========================================================

manifest_df = pd.DataFrame(manifest)

if len(manifest_df) != 15:
    raise ValueError(
        f"Expected 15 region-fold pairs, got {len(manifest_df)}."
    )

manifest_path = (
    OUTPUT_DIR / "gnn_spatial_fold_manifest.csv"
)

manifest_df.to_csv(
    manifest_path,
    index=False,
)


# =========================================================
# FINAL SUMMARY
# =========================================================

print("\n" + "=" * 75)
print("FOLD PREPARATION SUMMARY")
print("=" * 75)

print("Region-fold pairs:", len(manifest_df))
print("Training graph files:", len(manifest_df))
print("Testing graph files:", len(manifest_df))

print(
    "Total training nodes across evaluations:",
    manifest_df["train_nodes"].sum(),
)

print(
    "Total test nodes across evaluations:",
    manifest_df["test_nodes"].sum(),
)

print("\nManifest:")
print(
    manifest_df[
        [
            "region",
            "fold",
            "train_nodes",
            "test_nodes",
            "train_undirected_edges",
            "test_undirected_edges",
        ]
    ].to_string(index=False)
)

print("\nOutput directory:", OUTPUT_DIR)
print("Manifest:", manifest_path)

print("\nLEAKAGE-SAFE GNN FOLD PREPARATION COMPLETED.")
