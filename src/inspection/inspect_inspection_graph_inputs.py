
from pathlib import Path

import pandas as pd
import torch


ROOT = Path(__file__).resolve().parents[2]

PROCESSED = ROOT / "data" / "processed"

FILES = {
    "nodes_50m": PROCESSED / "building_graph_nodes_50m.parquet",
    "edges_50m": PROCESSED / "building_graph_edges_50m.parquet",
    "graph_50m": PROCESSED / "building_graph_radius_50m.pt",
    "nodes_100m": PROCESSED / "building_graph_nodes_100m.parquet",
    "edges_100m": PROCESSED / "building_graph_edges_100m.parquet",
    "graph_100m": PROCESSED / "building_graph_radius_100m.pt",
}


def inspect_parquet(name, path):

    print("\n" + "=" * 75)
    print(f"ARTIFACT: {name}")
    print("=" * 75)

    if not path.exists():
        print(f"MISSING: {path}")
        return

    df = pd.read_parquet(path)

    print(f"Path: {path}")
    print(f"Shape: {df.shape}")

    print("\nColumns:")
    print(list(df.columns))

    print("\nData types:")
    print(df.dtypes.to_string())

    print("\nFirst five rows:")
    print(df.head().to_string(index=False))

    print("\nMissing values:")
    print(df.isna().sum().to_string())

    print("\nDuplicate rows:", int(df.duplicated().sum()))

    if "building_id" in df.columns:
        print(
            "Unique building IDs:",
            df["building_id"].nunique()
        )

    if "node_index" in df.columns:
        print(
            "Unique node indices:",
            df["node_index"].nunique()
        )

    if "region" in df.columns:
        print("\nRegion counts:")
        print(df["region"].value_counts().to_string())


def inspect_graph(name, path):

    print("\n" + "=" * 75)
    print(f"ARTIFACT: {name}")
    print("=" * 75)

    if not path.exists():
        print(f"MISSING: {path}")
        return

    graph = torch.load(
        path,
        map_location="cpu",
        weights_only=False,
    )

    print(f"Path: {path}")
    print(f"Object type: {type(graph)}")

    if hasattr(graph, "keys"):

        print("\nGraph attributes:")

        for key in graph.keys():

            value = graph[key]

            print(f"\n{key}:")

            if isinstance(value, torch.Tensor):

                print("  Type:", type(value))
                print("  Shape:", tuple(value.shape))
                print("  Dtype:", value.dtype)

                if value.numel() > 0:
                    print(
                        "  First values:",
                        value.flatten()[:10].tolist()
                    )

            else:
                print("  Value:", repr(value)[:500])

    else:
        print(repr(graph)[:2000])


def main():

    print("=" * 75)
    print("SEISMOTWIN: INSPECTION GRAPH INPUT AUDIT")
    print("=" * 75)

    print("\nPyTorch version:", torch.__version__)
    print("CUDA available:", torch.cuda.is_available())

    inspect_parquet(
        "50m graph nodes",
        FILES["nodes_50m"],
    )

    inspect_parquet(
        "50m graph edges",
        FILES["edges_50m"],
    )

    inspect_graph(
        "50m PyTorch graph",
        FILES["graph_50m"],
    )

    inspect_parquet(
        "100m graph nodes",
        FILES["nodes_100m"],
    )

    inspect_parquet(
        "100m graph edges",
        FILES["edges_100m"],
    )

    inspect_graph(
        "100m PyTorch graph",
        FILES["graph_100m"],
    )

    print("\n" + "=" * 75)
    print("GRAPH INPUT INSPECTION COMPLETED")
    print("=" * 75)


if __name__ == "__main__":
    main()
