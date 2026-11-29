
from pathlib import Path

import pandas as pd
import torch


ROOT = Path(r"C:\Projects\SeismoTwin")

MLP_PATH = ROOT / "experiments/spatial_mlp_50m/mlp_predictions.csv"
MAPPING_PATH = ROOT / "reports/results/gnn_node_fold_mapping.parquet"
GRAPH_DIR = ROOT / "data/processed/gnn_spatial_folds_50m"

OUTPUT_PATH = (
    ROOT / "experiments/spatial_mlp_50m/mlp_predictions_with_ids.csv"
)


def main():
    mlp = pd.read_csv(MLP_PATH)
    mapping = pd.read_parquet(MAPPING_PATH)

    enriched_parts = []
    total_verified = 0

    print("=" * 70)
    print("ATTACHING BUILDING IDS TO MLP PREDICTIONS")
    print("=" * 70)

    for (region, fold), group in mlp.groupby(
        ["region", "fold"], sort=False
    ):

        region_title = region.capitalize()
        graph_filename = f"{region}_fold_{fold}_test.pt"
        graph_path = GRAPH_DIR / graph_filename

        if not graph_path.exists():
            raise FileNotFoundError(graph_path)

        data = torch.load(
            graph_path,
            map_location="cpu",
            weights_only=False
        )

        # IDs are stored directly inside each test graph.
        graph_ids = [
            str(value)
            for value in data.building_id
        ]

        graph_indices = (
            data.global_node_index.cpu().numpy()
        )

        graph_labels = (
            data.y.cpu().numpy()
        )

        # Check prediction and graph sizes.
        if len(group) != len(graph_ids):
            raise ValueError(
                f"Row-count mismatch: {region}, fold {fold}"
            )

        # Verify every actual label in sequence.
        prediction_labels = group["actual"].to_numpy()

        if not (prediction_labels == graph_labels).all():
            raise ValueError(
                f"Label/order mismatch: {region}, fold {fold}"
            )

        # Independently verify IDs against the global mapping.
        fold_mapping = mapping[
            (mapping["region_graph"] == region_title)
            & (mapping["fold"] == fold)
        ].copy()

        expected = (
            fold_mapping
            .sort_values("node_index")
            .reset_index(drop=True)
        )

        if len(expected) != len(graph_ids):
            raise ValueError(
                f"Mapping-size mismatch: {region}, fold {fold}"
            )

        expected_ids = expected["building_id"].astype(str).tolist()
        expected_indices = expected["node_index"].to_numpy()

        if graph_ids != expected_ids:
            raise ValueError(
                f"Building-ID ordering mismatch: {region}, fold {fold}"
            )

        if not (graph_indices == expected_indices).all():
            raise ValueError(
                f"Global-node-index mismatch: {region}, fold {fold}"
            )

        # Attach the verified identifiers.
        part = group.copy()
        part["building_id"] = graph_ids
        part["global_node_index"] = graph_indices

        enriched_parts.append(part)
        total_verified += len(part)

        print(
            f"PASSED: {region_title}, fold {fold} "
            f"({len(part)} buildings)"
        )

    result = pd.concat(enriched_parts, ignore_index=True)

    if result["building_id"].duplicated().any():
        raise ValueError("Duplicate building IDs detected!")

    if len(result) != len(mlp):
        raise ValueError("Final row-count mismatch!")

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(OUTPUT_PATH, index=False)

    print("\n" + "=" * 70)
    print("ALL ALIGNMENT CHECKS PASSED")
    print("=" * 70)
    print("Total verified predictions:", total_verified)
    print("Unique building IDs:", result["building_id"].nunique())
    print("Output:", OUTPUT_PATH)

    print("\nFirst 10 enriched predictions:")
    print(
        result[
            ["building_id", "region", "fold", "actual", "predicted"]
        ].head(10).to_string(index=False)
    )


if __name__ == "__main__":
    main()

