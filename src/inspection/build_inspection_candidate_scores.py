
from pathlib import Path
import json

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[2]

NODES_PATH = (
    ROOT / "data" / "processed"
    / "building_graph_nodes_50m.parquet"
)

EDGES_PATH = (
    ROOT / "data" / "processed"
    / "building_graph_edges_50m.parquet"
)

MLP_PATH = (
    ROOT / "experiments" / "spatial_mlp_50m"
    / "mlp_predictions_with_ids.csv"
)

GCN_PATH = (
    ROOT / "experiments" / "spatial_gcn_50m"
    / "gcn_predictions.csv"
)

UNCERTAINTY_PATH = (
    ROOT / "experiments" / "uncertainty_audit"
    / "building_level_uncertainty.csv"
)

OUTPUT_DIR = (
    ROOT / "experiments" / "inspection_prioritization"
)

RANDOM_SEED = 42

BUDGET_FRACTIONS = [0.01, 0.05, 0.10]

PROBABILITY_COLUMNS = [
    f"mean_p_class_{i}" for i in range(1, 5)
]


def require(condition, message):

    if not condition:
        raise ValueError(message)


def normalize_region(series):

    return series.astype(str).str.strip().str.lower()


def load_and_validate():

    print("\n[1/7] Loading input datasets...")

    nodes = pd.read_parquet(NODES_PATH)
    edges = pd.read_parquet(EDGES_PATH)
    mlp = pd.read_csv(MLP_PATH)
    gcn = pd.read_csv(GCN_PATH)
    uncertainty = pd.read_csv(UNCERTAINTY_PATH)

    print("Nodes:", len(nodes))
    print("Edges:", len(edges))
    print("MLP:", len(mlp))
    print("GCN:", len(gcn))
    print("Uncertainty:", len(uncertainty))

    require(
        nodes["building_id"].is_unique,
        "Duplicate building IDs in graph nodes."
    )

    require(
        nodes["node_index"].is_unique,
        "Duplicate node indices in graph nodes."
    )

    require(
        uncertainty["building_id"].is_unique,
        "Duplicate uncertainty building IDs."
    )

    require(
        mlp["building_id"].is_unique,
        "Duplicate MLP building IDs."
    )

    require(
        gcn["building_id"].is_unique,
        "Duplicate GCN building IDs."
    )

    print("\n[2/7] Checking building identity alignment...")

    node_ids = set(nodes["building_id"].astype(str))

    for name, df in [
        ("MLP", mlp),
        ("GCN", gcn),
        ("Uncertainty", uncertainty),
    ]:

        ids = set(df["building_id"].astype(str))

        require(
            ids == node_ids,
            f"{name} building IDs do not exactly match graph nodes."
        )

        print(f"{name} ID alignment: PASSED")

    nodes["region_key"] = normalize_region(nodes["region"])

    for name, df in [
        ("MLP", mlp),
        ("GCN", gcn),
        ("Uncertainty", uncertainty),
    ]:

        df["region_key"] = normalize_region(df["region"])

        require(
            set(df["region_key"]) == set(nodes["region_key"]),
            f"{name} region names do not match graph nodes."
        )

    print("\n[3/7] Checking fold and node-index alignment...")

    node_metadata = nodes[
        ["building_id", "node_index", "region_key", "damage_lev"]
    ].copy()

    mlp_check = node_metadata.merge(
        mlp[
            [
                "building_id",
                "global_node_index",
                "region_key",
                "fold",
                "actual",
            ]
        ],
        on="building_id",
        how="inner",
        validate="one_to_one",
    )

    gcn_check = node_metadata.merge(
        gcn[
            [
                "building_id",
                "global_node_index",
                "region_key",
                "fold",
                "actual",
            ]
        ],
        on="building_id",
        how="inner",
        validate="one_to_one",
    )

    require(
        len(mlp_check) == len(nodes),
        "MLP alignment row count mismatch."
    )

    require(
        len(gcn_check) == len(nodes),
        "GCN alignment row count mismatch."
    )

    for name, df in [
        ("MLP", mlp_check),
        ("GCN", gcn_check),
    ]:

        require(
            (df["node_index"] == df["global_node_index"]).all(),
            f"{name} global node indices do not match graph nodes."
        )

        require(
            (df["region_key_x"] == df["region_key_y"]).all(),
            f"{name} region mismatch."
        )

        require(
            (df["damage_lev"] == df["actual"]).all(),
            f"{name} actual labels mismatch."
        )

    require(
        (mlp_check["fold"].to_numpy()
         == gcn_check["fold"].to_numpy()).all(),
        "MLP and GCN fold assignments differ."
    )

    print("Node-index alignment: PASSED")
    print("Region alignment: PASSED")
    print("Actual-label metadata alignment: PASSED")
    print("Fold alignment: PASSED")

    return nodes, edges, mlp, gcn, uncertainty


def calculate_spatial_degree(nodes, edges):

    print("\n[4/7] Calculating spatial graph connectivity...")

    node_count = len(nodes)

    node_indices = nodes["node_index"].to_numpy(dtype=np.int64)

    require(
        node_indices.min() == 0
        and node_indices.max() == node_count - 1,
        "Node indices are not a contiguous zero-based range."
    )

    source = edges["source_node"].to_numpy(dtype=np.int64)
    target = edges["target_node"].to_numpy(dtype=np.int64)

    require(
        np.all((source >= 0) & (source < node_count)),
        "Invalid source node index."
    )

    require(
        np.all((target >= 0) & (target < node_count)),
        "Invalid target node index."
    )

    require(
        np.all(source != target),
        "Self-loops detected in edge table."
    )

    require(
        np.all(source < target),
        "Expected one undirected edge per row with source_node < target_node."
    )

    node_lookup = (
        nodes.set_index("node_index")["building_id"]
    )

    expected_source_ids = node_lookup.loc[source].to_numpy()
    expected_target_ids = node_lookup.loc[target].to_numpy()

    require(
        np.array_equal(
            expected_source_ids,
            edges["source_building_id"].astype(str).to_numpy()
        ),
        "Source building IDs do not match source node indices."
    )

    require(
        np.array_equal(
            expected_target_ids,
            edges["target_building_id"].astype(str).to_numpy()
        ),
        "Target building IDs do not match target node indices."
    )

    region_by_node = (
        nodes.set_index("node_index")["region_key"]
    )

    source_regions = region_by_node.loc[source].to_numpy()
    target_regions = region_by_node.loc[target].to_numpy()

    require(
        np.all(source_regions == target_regions),
        "Cross-region edges detected."
    )

    degree = np.bincount(
        np.concatenate([source, target]),
        minlength=node_count,
    )

    degree_by_node = pd.DataFrame({
        "node_index": np.arange(node_count),
        "spatial_degree": degree,
    })

    result = nodes.merge(
        degree_by_node,
        on="node_index",
        how="left",
        validate="one_to_one",
    )

    require(
        result["spatial_degree"].notna().all(),
        "Missing spatial degree values."
    )

    result["spatial_degree"] = (
        result["spatial_degree"].astype(int)
    )

    print("Validated undirected edges:", len(edges))
    print("Buildings:", node_count)
    print("Isolated buildings:", int((degree == 0).sum()))
    print("Mean degree:", round(float(degree.mean()), 3))
    print("Median degree:", float(np.median(degree)))
    print("Maximum degree:", int(degree.max()))

    return result



def calculate_inspection_scores(
    nodes_with_degree,
    uncertainty,
):

    print("\n[5/7] Calculating inspection scores...")

    data = nodes_with_degree.merge(
        uncertainty,
        on="building_id",
        how="inner",
        suffixes=("_graph", "_uncertainty"),
        validate="one_to_one",
    )

    require(
        len(data) == len(nodes_with_degree),
        "Inspection candidate merge lost building records."
    )

    # Validate metadata using columns that actually exist
    # in the graph and uncertainty datasets.

    require(
        (data["damage_lev"] == data["actual"]).all(),
        "Damage-label metadata mismatch."
    )

    require(
        (
            data["region_key_graph"]
            == data["region_key_uncertainty"]
        ).all(),
        "Region metadata mismatch."
    )

    require(
        data["fold"].notna().all(),
        "Missing fold assignments."
    )

    print("Building identity alignment: PASSED")
    print("Damage-label metadata alignment: PASSED")
    print("Region metadata alignment: PASSED")
    print("Fold metadata availability: PASSED")

    # Validate ensemble probabilities.

    probabilities = data[PROBABILITY_COLUMNS].to_numpy(
        dtype=np.float64
    )

    require(
        np.isfinite(probabilities).all(),
        "Non-finite class probabilities."
    )

    require(
        np.all(probabilities >= 0)
        and np.all(probabilities <= 1),
        "Invalid probability values."
    )

    row_sums = probabilities.sum(axis=1)

    require(
        np.allclose(row_sums, 1.0, atol=1e-5),
        "Mean class probabilities do not sum to one."
    )

    # Normalized predictive entropy.

    entropy = -np.sum(
        probabilities
        * np.log(np.clip(probabilities, 1e-12, 1.0)),
        axis=1,
    )

    normalized_entropy = entropy / np.log(4.0)

    data["ensemble_entropy"] = entropy

    data["ensemble_normalized_entropy"] = (
        normalized_entropy
    )

    # Normalize spatial degree.

    max_degree = max(
        int(data["spatial_degree"].max()),
        1,
    )

    data["normalized_spatial_degree"] = (
        np.log1p(data["spatial_degree"])
        / np.log1p(max_degree)
    )

    require(
        data["uncertainty_priority_score"].between(
            0, 1
        ).all(),
        "Existing uncertainty priority score outside [0, 1]."
    )

    # Initial combined inspection-priority heuristic.
    # This is not yet a full VOI calculation.

    data["uncertainty_connectivity_score"] = (
        data["uncertainty_priority_score"]
        * data["normalized_spatial_degree"]
    )

    require(
        np.isfinite(
            data["uncertainty_connectivity_score"]
        ).all(),
        "Non-finite inspection scores."
    )

    print("Probability validation: PASSED")
    print("Entropy calculation: PASSED")
    print("Spatial connectivity normalization: PASSED")
    print("Combined score calculation: PASSED")

    return data



def create_rankings(data):

    print("\n[6/7] Generating inspection strategy rankings...")

    rng = np.random.default_rng(RANDOM_SEED)

    data = data.copy()

    data["random_score"] = rng.random(len(data))

    strategies = {
        "random": "random_score",
        "highest_uncertainty": "uncertainty_priority_score",
        "highest_spatial_degree": "normalized_spatial_degree",
        "uncertainty_x_connectivity": (
            "uncertainty_connectivity_score"
        ),
    }

    ranking_frames = []

    for strategy, score_column in strategies.items():

        ranked = data.sort_values(
            [score_column, "building_id"],
            ascending=[False, True],
            kind="mergesort",
        ).copy()

        ranked["strategy"] = strategy
        ranked["strategy_score"] = ranked[score_column]
        ranked["inspection_rank"] = np.arange(
            1,
            len(ranked) + 1,
        )

        ranking_frames.append(
            ranked[
                [
                    "building_id",
                    "region_graph",
                    "node_index",
                    "strategy",
                    "strategy_score",
                    "inspection_rank",
                    "spatial_degree",
                    "uncertainty_priority_score",
                    "ensemble_normalized_entropy",
                    "normalized_spatial_degree",
                    "damage_lev",
                ]
            ].rename(columns={
                "region_graph": "region"
            })
        )

    rankings = pd.concat(
        ranking_frames,
        ignore_index=True,
    )

    return rankings, strategies


def summarize_budgets(rankings, total_buildings):

    print("\n[7/7] Comparing inspection budgets...")

    summary_rows = []

    for strategy in rankings["strategy"].unique():

        strategy_data = rankings[
            rankings["strategy"] == strategy
        ].sort_values("inspection_rank")

        for fraction in BUDGET_FRACTIONS:

            budget = max(
                1,
                int(np.ceil(total_buildings * fraction))
            )

            selected = strategy_data.head(budget)

            region_counts = (
                selected["region"]
                .value_counts()
                .to_dict()
            )

            summary_rows.append({
                "strategy": strategy,
                "budget_fraction": fraction,
                "budget_buildings": budget,
                "selected_buildings": len(selected),
                "mean_spatial_degree": (
                    selected["spatial_degree"].mean()
                ),
                "mean_uncertainty_priority": (
                    selected["uncertainty_priority_score"].mean()
                ),
                "mean_normalized_entropy": (
                    selected["ensemble_normalized_entropy"].mean()
                ),
                "antakya_count": region_counts.get("Antakya", 0),
                "jindires_count": region_counts.get("Jindires", 0),
                "nurdagi_count": region_counts.get("Nurdagi", 0),
            })

    return pd.DataFrame(summary_rows)


def main():

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    nodes, edges, mlp, gcn, uncertainty = (
        load_and_validate()
    )

    nodes_with_degree = calculate_spatial_degree(
        nodes,
        edges,
    )

    candidates = calculate_inspection_scores(
        nodes_with_degree,
        uncertainty,
    )

    rankings, strategies = create_rankings(candidates)

    summary = summarize_budgets(
        rankings,
        len(candidates),
    )

    # The damage label is retained only for retrospective
    # evaluation. It is not used to calculate any ranking score.

    candidates.to_csv(
        OUTPUT_DIR / "inspection_candidate_scores.csv",
        index=False,
    )

    rankings.to_csv(
        OUTPUT_DIR / "inspection_strategy_rankings.csv",
        index=False,
    )

    summary.to_csv(
        OUTPUT_DIR / "inspection_strategy_budget_summary.csv",
        index=False,
    )

    config = {
        "graph": "building_graph_radius_50m",
        "building_count": len(candidates),
        "edge_count_undirected": len(edges),
        "random_seed": RANDOM_SEED,
        "budget_fractions": BUDGET_FRACTIONS,
        "strategies": strategies,
        "score_definition": {
            "uncertainty": (
                "Existing combined MLP-GCN uncertainty priority score"
            ),
            "spatial_connectivity": (
                "Log-normalized degree in the 50m building proximity graph"
            ),
            "combined": (
                "uncertainty_priority_score * normalized_spatial_degree"
            ),
        },
        "important_limitations": [
            "The graph represents geographic proximity, not verified "
            "infrastructure dependencies.",
            "Damage levels 1-4 have no verified physical severity mapping.",
            "Damage labels are excluded from all inspection ranking scores.",
            "The combined score is a heuristic, not yet a full VOI estimate.",
            "Inspection outcomes and downstream utility are simulated "
            "and require explicit assumptions.",
        ],
    }

    with open(
        OUTPUT_DIR / "inspection_experiment_config.json",
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            config,
            file,
            indent=4,
        )

    print("\n" + "=" * 75)
    print("INSPECTION CANDIDATE SCORING: PASSED")
    print("=" * 75)

    print("\nCandidate count:", len(candidates))
    print("Ranking records:", len(rankings))

    print("\nStrategy budget summary:")
    print(
        summary.round(4).to_string(index=False)
    )

    print("\nOutput directory:")
    print(OUTPUT_DIR)

    print("\nCreated files:")
    print("- inspection_candidate_scores.csv")
    print("- inspection_strategy_rankings.csv")
    print("- inspection_strategy_budget_summary.csv")
    print("- inspection_experiment_config.json")


if __name__ == "__main__":
    main()
