
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[2]

FILES = {
    "graph_nodes": (
        ROOT / "data" / "processed"
        / "building_graph_nodes_50m.parquet"
    ),
    "mlp_predictions": (
        ROOT / "experiments" / "spatial_mlp_50m"
        / "mlp_predictions_with_ids.csv"
    ),
    "gcn_predictions": (
        ROOT / "experiments" / "spatial_gcn_50m"
        / "gcn_predictions.csv"
    ),
    "building_uncertainty": (
        ROOT / "experiments" / "uncertainty_audit"
        / "building_level_uncertainty.csv"
    ),
    "inspection_shortlist": (
        ROOT / "experiments" / "uncertainty_audit"
        / "uncertainty_inspection_shortlist_top10pct.csv"
    ),
}


def inspect_file(name, path):

    print("\n" + "=" * 80)
    print(f"ARTIFACT: {name}")
    print("=" * 80)

    if not path.exists():
        print("MISSING:", path)
        return None

    if path.suffix.lower() == ".parquet":
        df = pd.read_parquet(path)
    else:
        df = pd.read_csv(path)

    print("Path:", path)
    print("Shape:", df.shape)

    print("\nColumns:")
    print(list(df.columns))

    print("\nData types:")
    print(df.dtypes.to_string())

    print("\nFirst five rows:")
    print(df.head().to_string(index=False))

    print("\nMissing values:")
    print(df.isna().sum().to_string())

    if "building_id" in df.columns:
        print("\nBuilding ID checks:")
        print("Unique IDs:", df["building_id"].nunique())
        print("Duplicate IDs:", df["building_id"].duplicated().sum())

    if "region" in df.columns:
        print("\nRegion counts:")
        print(df["region"].value_counts().to_string())

    probability_columns = [
        col for col in df.columns
        if any(
            token in col.lower()
            for token in ["prob", "proba", "p_class"]
        )
    ]

    print("\nPotential probability columns:")
    print(probability_columns)

    return df


def main():

    print("=" * 80)
    print("SEISMOTWIN: INSPECTION PREDICTION INPUT AUDIT")
    print("=" * 80)

    data = {}

    for name, path in FILES.items():
        data[name] = inspect_file(name, path)

    print("\n" + "=" * 80)
    print("CROSS-ARTIFACT ID ALIGNMENT")
    print("=" * 80)

    nodes = data.get("graph_nodes")

    if nodes is None:
        print("Cannot perform alignment: graph nodes unavailable.")
        return

    if "building_id" not in nodes.columns:
        print("Graph nodes have no building_id column.")
        return

    node_ids = set(nodes["building_id"].astype(str))

    for name in [
        "mlp_predictions",
        "gcn_predictions",
        "building_uncertainty",
        "inspection_shortlist",
    ]:

        df = data.get(name)

        if df is None:
            continue

        if "building_id" not in df.columns:
            print(f"\n{name}: NO building_id COLUMN")
            continue

        ids = set(df["building_id"].astype(str))

        print(f"\n{name}:")
        print("Rows:", len(df))
        print("Unique IDs:", len(ids))
        print("IDs found in graph:", len(ids & node_ids))
        print("IDs missing from graph:", len(ids - node_ids))
        print("Graph IDs absent from file:", len(node_ids - ids))

    print("\n" + "=" * 80)
    print("INSPECTION INPUT AUDIT COMPLETED")
    print("=" * 80)


if __name__ == "__main__":
    main()
