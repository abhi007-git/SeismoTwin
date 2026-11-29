
from pathlib import Path
import numpy as np
import pandas as pd
import torch


ROOT = Path(__file__).resolve().parents[2]

FOLD_DIR = ROOT / "data" / "processed" / "gnn_spatial_folds_50m"
OUTPUT_DIR = ROOT / "reports" / "results"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

REGIONS = ["antakya", "jindires", "nurdagi"]
EXPECTED_CLASSES = {1, 2, 3, 4}

FEATURE_NAMES = [
    "dem_raw",
    "epicenter_raw",
    "fault_raw",
    "lithology_raw",
    "pgv_raw",
]


def load_graph(path):
    if not path.exists():
        raise FileNotFoundError(f"Missing graph file: {path}")

    return torch.load(
        path,
        map_location="cpu",
        weights_only=False
    )


def validate_graph(graph, description):
    assert graph.x.ndim == 2, f"{description}: invalid feature dimensions"
    assert graph.x.shape[1] == 5, f"{description}: expected 5 features"

    assert graph.y.ndim == 1, f"{description}: invalid target dimensions"
    assert graph.x.shape[0] == graph.y.shape[0], (
        f"{description}: feature/target count mismatch"
    )

    assert graph.edge_index.shape[0] == 2
    assert graph.edge_index.dtype == torch.long

    assert torch.isfinite(graph.x).all(), (
        f"{description}: non-finite feature values"
    )

    assert torch.isfinite(graph.edge_attr).all(), (
        f"{description}: non-finite edge attributes"
    )

    if graph.edge_index.numel() > 0:
        assert graph.edge_index.min() >= 0
        assert graph.edge_index.max() < graph.num_nodes

    labels = set(graph.y.unique().tolist())

    assert labels.issubset(EXPECTED_CLASSES), (
        f"{description}: unexpected labels {labels}"
    )

    return labels


def main():
    print("=" * 75)
    print("SEISMOTWIN PREPARED GNN FOLD AUDIT")
    print("=" * 75)

    records = []

    total_train_nodes = 0
    total_test_nodes = 0

    for region in REGIONS:
        print(f"\nREGION: {region.upper()}")
        print("-" * 75)

        for fold in range(1, 6):

            train_path = FOLD_DIR / f"{region}_fold_{fold}_train.pt"
            test_path = FOLD_DIR / f"{region}_fold_{fold}_test.pt"

            train_graph = load_graph(train_path)
            test_graph = load_graph(test_path)

            train_labels = validate_graph(
                train_graph, f"{region} fold {fold} train"
            )

            test_labels = validate_graph(
                test_graph, f"{region} fold {fold} test"
            )

            train_ids = set(train_graph.global_node_index.tolist())
            test_ids = set(test_graph.global_node_index.tolist())

            assert train_ids.isdisjoint(test_ids), (
                f"{region} fold {fold}: train/test node overlap"
            )

            assert train_ids | test_ids, (
                f"{region} fold {fold}: empty node collection"
            )

            assert train_graph.region_name == test_graph.region_name
            assert train_graph.fold == test_graph.fold

            assert train_labels == EXPECTED_CLASSES, (
                f"{region} fold {fold}: missing training classes "
                f"{EXPECTED_CLASSES - train_labels}"
            )

            assert test_labels == EXPECTED_CLASSES, (
                f"{region} fold {fold}: missing test classes "
                f"{EXPECTED_CLASSES - test_labels}"
            )

            # Class counts are reported using original source labels 1-4.
            train_counts = torch.bincount(
                train_graph.y.long(), minlength=5
            )

            test_counts = torch.bincount(
                test_graph.y.long(), minlength=5
            )

            # Fit feature statistics on training nodes only.
            train_mean = train_graph.x.mean(dim=0)
            train_std = train_graph.x.std(dim=0, unbiased=False)

            assert torch.isfinite(train_mean).all()
            assert torch.isfinite(train_std).all()

            # Identify constant features in the training graph.
            constant_features = [
                FEATURE_NAMES[i]
                for i, value in enumerate(train_std.tolist())
                if value < 1e-8
            ]

            # Check whether test values fall outside training feature ranges.
            train_min = train_graph.x.min(dim=0).values
            train_max = train_graph.x.max(dim=0).values

            outside = (
                (test_graph.x < train_min) |
                (test_graph.x > train_max)
            ).float().mean(dim=0) * 100

            record = {
                "region": region,
                "fold": fold,
                "train_nodes": train_graph.num_nodes,
                "test_nodes": test_graph.num_nodes,
                "train_directed_edges": train_graph.edge_index.shape[1],
                "test_directed_edges": test_graph.edge_index.shape[1],
                "train_class_1": int(train_counts[1]),
                "train_class_2": int(train_counts[2]),
                "train_class_3": int(train_counts[3]),
                "train_class_4": int(train_counts[4]),
                "test_class_1": int(test_counts[1]),
                "test_class_2": int(test_counts[2]),
                "test_class_3": int(test_counts[3]),
                "test_class_4": int(test_counts[4]),
                "constant_features": ", ".join(constant_features),
                "train_test_node_overlap": len(train_ids & test_ids),
            }

            for i, name in enumerate(FEATURE_NAMES):
                record[f"{name}_train_mean"] = float(train_mean[i])
                record[f"{name}_train_std"] = float(train_std[i])
                record[f"{name}_test_outside_train_range_pct"] = float(
                    outside[i]
                )

            records.append(record)

            total_train_nodes += train_graph.num_nodes
            total_test_nodes += test_graph.num_nodes

            print(f"\nFold {fold}")
            print(f"Training nodes: {train_graph.num_nodes}")
            print(f"Testing nodes:  {test_graph.num_nodes}")
            print(f"Training classes: {sorted(train_labels)}")
            print(f"Testing classes:  {sorted(test_labels)}")
            print(f"Train/test overlap: {len(train_ids & test_ids)}")
            print(f"Constant training features: {constant_features or 'None'}")
            print("Graph and feature validation: PASSED")

    report = pd.DataFrame(records)

    output_path = OUTPUT_DIR / "prepared_gnn_fold_audit.csv"
    report.to_csv(output_path, index=False)

    print("\n" + "=" * 75)
    print("AUDIT SUMMARY")
    print("=" * 75)

    print(f"Region-fold evaluations: {len(report)}")
    print(f"Total training-node appearances: {total_train_nodes}")
    print(f"Total test-node appearances: {total_test_nodes}")
    print(f"Missing training classes: {int((report[['train_class_1', 'train_class_2', 'train_class_3', 'train_class_4']] == 0).sum().sum())}")
    print(f"Missing test classes: {int((report[['test_class_1', 'test_class_2', 'test_class_3', 'test_class_4']] == 0).sum().sum())}")
    print(f"Total train/test overlap: {report['train_test_node_overlap'].sum()}")

    print(f"\nAudit report saved to:\n{output_path}")

    print("\nPREPARED GNN FOLD AUDIT COMPLETED.")


if __name__ == "__main__":
    main()
