"""
SEISMOTWIN: INSPECTION PRIORITIZATION AND VOI SIMULATION

Compares:
1. Random inspection
2. Highest uncertainty
3. Highest spatial degree
4. Uncertainty x spatial connectivity
5. Unweighted expected value of sample information (EVSI)
6. Spatially weighted EVSI

Selection methods:
- Global ranking
- Region-stratified ranking

Budgets:
- 1%, 5%, 10%

Reliability assumptions:
- 60%, 75%, 90%

IMPORTANT:
This is an analytical simulation, not a real-world validated inspection
system. Inspection reliability, inspection costs, classification utility,
and spatial consequence weighting are hypothetical assumptions.

Ground-truth damage labels are used only for metadata alignment checks.
They are excluded from ranking scores, selection, and exported results.
"""

from pathlib import Path
import json

import numpy as np
import pandas as pd


# ============================================================
# 1. CONFIGURATION
# ============================================================

ROOT = Path(__file__).resolve().parents[2]

NODES_PATH = (
    ROOT
    / "data"
    / "processed"
    / "building_graph_nodes_50m.parquet"
)

EDGES_PATH = (
    ROOT
    / "data"
    / "processed"
    / "building_graph_edges_50m.parquet"
)

UNCERTAINTY_PATH = (
    ROOT
    / "experiments"
    / "uncertainty_audit"
    / "building_level_uncertainty.csv"
)

OUTPUT_DIR = (
    ROOT
    / "experiments"
    / "inspection_voi"
)

RANDOM_SEED = 42

CLASS_COUNT = 4

EXPECTED_BUILDING_COUNT = 30122

RELIABILITIES = [0.60, 0.75, 0.90]

BUDGET_FRACTIONS = [0.01, 0.05, 0.10]

COSTS_PER_INSPECTION = [0.00, 0.01, 0.02, 0.05]

PROBABILITY_COLUMNS = [
    f"mean_p_class_{i}"
    for i in range(1, CLASS_COUNT + 1)
]


# ============================================================
# 2. GENERAL VALIDATION HELPERS
# ============================================================

def require(condition, message):

    if not bool(condition):
        raise ValueError(message)


def normalize_region(series):

    return (
        series.astype(str)
        .str.strip()
        .str.lower()
    )


# ============================================================
# 3. LOAD AND ALIGN INPUT DATA
# ============================================================

def load_inputs():

    print("\n[1/8] Loading graph and uncertainty datasets...")

    for path in [
        NODES_PATH,
        EDGES_PATH,
        UNCERTAINTY_PATH,
    ]:
        require(
            path.exists(),
            f"Required input file not found: {path}",
        )

    nodes = pd.read_parquet(NODES_PATH)
    edges = pd.read_parquet(EDGES_PATH)
    uncertainty = pd.read_csv(UNCERTAINTY_PATH)

    print("Graph nodes:", len(nodes))
    print("Graph edges:", len(edges))
    print("Uncertainty records:", len(uncertainty))

    required_node_columns = {
        "building_id",
        "region",
        "damage_lev",
        "node_index",
    }

    required_edge_columns = {
        "source_node",
        "target_node",
        "source_building_id",
        "target_building_id",
    }

    required_uncertainty_columns = {
        "building_id",
        "region",
        "fold",
        "actual",
        "uncertainty_priority_score",
        *PROBABILITY_COLUMNS,
    }

    require(
        required_node_columns.issubset(nodes.columns),
        "Graph nodes are missing required columns.",
    )

    require(
        required_edge_columns.issubset(edges.columns),
        "Graph edges are missing required columns.",
    )

    require(
        required_uncertainty_columns.issubset(
            uncertainty.columns
        ),
        "Uncertainty dataset is missing required columns.",
    )

    # Normalize building IDs.

    nodes["building_id"] = (
        nodes["building_id"].astype(str)
    )

    uncertainty["building_id"] = (
        uncertainty["building_id"].astype(str)
    )

    edges["source_building_id"] = (
        edges["source_building_id"].astype(str)
    )

    edges["target_building_id"] = (
        edges["target_building_id"].astype(str)
    )

    # Validate unique identities.

    require(
        nodes["building_id"].is_unique,
        "Duplicate graph building IDs detected.",
    )

    require(
        uncertainty["building_id"].is_unique,
        "Duplicate uncertainty building IDs detected.",
    )

    require(
        nodes["node_index"].is_unique,
        "Duplicate node indices detected.",
    )

    require(
        set(nodes["building_id"])
        == set(uncertainty["building_id"]),
        "Graph and uncertainty building IDs do not match.",
    )

    # Create ONE temporary normalized region column
    # in the uncertainty dataset only.
    #
    # Do not create region_key in nodes.
    # This prevents Pandas merge suffix collisions.

    uncertainty["_region_key_check"] = normalize_region(
        uncertainty["region"]
    )

    uncertainty_columns = [
        "building_id",
        "_region_key_check",
        "fold",
        "actual",
        "uncertainty_priority_score",
        *PROBABILITY_COLUMNS,
    ]

    # Merge uncertainty information into graph nodes.

    data = nodes.merge(
        uncertainty[uncertainty_columns],
        on="building_id",
        how="inner",
        validate="one_to_one",
    )

    require(
        len(data) == len(nodes),
        "Building alignment lost records.",
    )

    # Validate region alignment.

    graph_regions = normalize_region(
        data["region"]
    )

    uncertainty_regions = data[
        "_region_key_check"
    ]

    require(
        (
            graph_regions.to_numpy()
            == uncertainty_regions.to_numpy()
        ).all(),
        "Region alignment failed.",
    )

    # Validate damage metadata alignment.

    require(
        (
            data["damage_lev"].to_numpy()
            == data["actual"].to_numpy()
        ).all(),
        "Damage metadata alignment failed.",
    )

    # Validate spatial fold assignments.

    require(
        data["fold"].notna().all(),
        "Missing spatial fold assignments.",
    )

    # Remove temporary validation column.

    data = data.drop(
        columns=["_region_key_check"]
    )

    print("Building identity alignment: PASSED")
    print("Region alignment: PASSED")
    print("Damage metadata alignment: PASSED")
    print("Fold metadata alignment: PASSED")

    return nodes, edges, data

# ============================================================
# 4. VALIDATE GRAPH AND CALCULATE SPATIAL DEGREE
# ============================================================

def calculate_spatial_degree(nodes, edges):

    print(
        "\n[2/8] Validating graph edges and calculating degree..."
    )

    node_count = len(nodes)

    node_indices = nodes["node_index"].to_numpy(
        dtype=np.int64
    )

    require(
        np.array_equal(
            np.sort(node_indices),
            np.arange(node_count),
        ),
        "Node indices must be contiguous and zero-based.",
    )

    source = edges["source_node"].to_numpy(
        dtype=np.int64
    )

    target = edges["target_node"].to_numpy(
        dtype=np.int64
    )

    require(
        np.all(
            (source >= 0)
            & (source < node_count)
        ),
        "Invalid source node index.",
    )

    require(
        np.all(
            (target >= 0)
            & (target < node_count)
        ),
        "Invalid target node index.",
    )

    require(
        np.all(source != target),
        "Self-loops detected.",
    )

    # Validate undirected edge uniqueness.

    canonical_pairs = np.column_stack([
        np.minimum(source, target),
        np.maximum(source, target),
    ])

    require(
        len(np.unique(canonical_pairs, axis=0))
        == len(edges),
        "Duplicate undirected graph edges detected.",
    )

    node_lookup = nodes.set_index("node_index")

    expected_source_ids = (
        node_lookup.loc[source, "building_id"].to_numpy()
    )

    expected_target_ids = (
        node_lookup.loc[target, "building_id"].to_numpy()
    )

    require(
        np.array_equal(
            expected_source_ids,
            edges["source_building_id"].to_numpy(),
        ),
        "Source building ID mismatch.",
    )

    require(
        np.array_equal(
            expected_target_ids,
            edges["target_building_id"].to_numpy(),
        ),
        "Target building ID mismatch.",
    )

    source_regions = (
        node_lookup.loc[source, "region"].astype(str).to_numpy()
    )

    target_regions = (
        node_lookup.loc[target, "region"].astype(str).to_numpy()
    )

    require(
        np.all(source_regions == target_regions),
        "Cross-region graph edge detected.",
    )

    # Calculate degree.

    degree = np.bincount(
        np.concatenate([source, target]),
        minlength=node_count,
    )

    degree_table = pd.DataFrame({
        "node_index": np.arange(
            node_count,
            dtype=np.int64,
        ),
        "spatial_degree": degree,
    })

    nodes_with_degree = nodes.merge(
        degree_table,
        on="node_index",
        how="left",
        validate="one_to_one",
    )

    require(
        nodes_with_degree["spatial_degree"].notna().all(),
        "Missing spatial degree values.",
    )

    print("Validated undirected edges:", len(edges))

    print(
        "Isolated nodes:",
        int((degree == 0).sum()),
    )

    print(
        "Mean degree:",
        round(float(degree.mean()), 3),
    )

    print(
        "Maximum degree:",
        int(degree.max()),
    )

    return nodes_with_degree[
        ["building_id", "spatial_degree"]
    ]


# ============================================================
# 5. BUILD LABEL-NEUTRAL CANDIDATE SCORES
# ============================================================

def build_candidate_scores(data):

    print(
        "\n[3/8] Building label-neutral candidate scores..."
    )

    probabilities = data[
        PROBABILITY_COLUMNS
    ].to_numpy(dtype=np.float64)

    require(
        np.isfinite(probabilities).all(),
        "Non-finite probability values detected.",
    )

    require(
        np.all(probabilities >= 0.0)
        and np.all(probabilities <= 1.0),
        "Probability outside [0, 1].",
    )

    require(
        np.allclose(
            probabilities.sum(axis=1),
            1.0,
            atol=1e-5,
        ),
        "Probability rows do not sum to one.",
    )

    uncertainty = data[
        "uncertainty_priority_score"
    ].to_numpy(dtype=np.float64)

    require(
        np.isfinite(uncertainty).all(),
        "Invalid uncertainty scores.",
    )

    require(
        np.all(uncertainty >= 0.0),
        "Negative uncertainty scores detected.",
    )

    degree = data[
        "spatial_degree"
    ].to_numpy(dtype=np.float64)

    max_degree = float(degree.max())

    if max_degree > 0:

        normalized_degree = (
            np.log1p(degree)
            / np.log1p(max_degree)
        )

    else:

        normalized_degree = np.zeros_like(degree)

    # Normalized predictive entropy.

    entropy = -np.sum(
        probabilities
        * np.log(
            np.clip(
                probabilities,
                1e-12,
                1.0,
            )
        ),
        axis=1,
    )

    data["normalized_entropy"] = (
        entropy / np.log(CLASS_COUNT)
    )

    data["normalized_spatial_degree"] = (
        normalized_degree
    )

    # Hypothetical spatial consequence multiplier.
    # This is NOT measured infrastructure importance.

    data["spatial_utility_weight"] = (
        1.0 + normalized_degree
    )

    data["uncertainty_connectivity_score"] = (
        data["uncertainty_priority_score"]
        * data["normalized_spatial_degree"]
    )

    print("Candidate buildings:", len(data))
    print("Probability validation: PASSED")
    print("Label exclusion from ranking inputs: PASSED")

    return data, probabilities


# ============================================================
# 6. ANALYTICAL EXPECTED VALUE OF SAMPLE INFORMATION
# ============================================================

def calculate_evsi(probabilities, reliability):

    """
    Four-class nominal classification decision model.

    P(observation = true class) = q

    P(observation = any other class) = (1-q)/3

    Prior optimal classification accuracy:
        max_z P(z)

    Expected optimal accuracy after inspection:
        sum_o max_z [P(z) * P(o|z)]

    EVSI:
        Expected accuracy after inspection
        minus prior optimal accuracy.

    This is an exact analytical calculation.
    No Monte Carlo simulation is needed.
    """

    require(
        0.25 < reliability <= 1.0,
        "Reliability must be in (0.25, 1].",
    )

    wrong_probability = (
        (1.0 - reliability)
        / (CLASS_COUNT - 1)
    )

    # Rows: true class.
    # Columns: observed class.

    likelihood = np.full(
        (CLASS_COUNT, CLASS_COUNT),
        wrong_probability,
        dtype=np.float64,
    )

    np.fill_diagonal(
        likelihood,
        reliability,
    )

    prior_best_accuracy = (
        probabilities.max(axis=1)
    )

    expected_accuracy_after = np.zeros(
        len(probabilities),
        dtype=np.float64,
    )

    for observation in range(CLASS_COUNT):

        joint_probability = (
            probabilities
            * likelihood[:, observation][None, :]
        )

        expected_accuracy_after += (
            joint_probability.max(axis=1)
        )

    evsi = (
        expected_accuracy_after
        - prior_best_accuracy
    )

    evsi = np.maximum(evsi, 0.0)

    return (
        prior_best_accuracy,
        expected_accuracy_after,
        evsi,
    )


def add_voi_scores(data, probabilities):

    print(
        "\n[4/8] Calculating expected information values..."
    )

    for reliability in RELIABILITIES:

        suffix = int(round(reliability * 100))

        prior, after, evsi = calculate_evsi(
            probabilities,
            reliability,
        )

        data[
            f"prior_accuracy_q{suffix}"
        ] = prior

        data[
            f"expected_accuracy_after_q{suffix}"
        ] = after

        data[
            f"evsi_unweighted_q{suffix}"
        ] = evsi

        data[
            f"evsi_spatial_weighted_q{suffix}"
        ] = (
            evsi
            * data["spatial_utility_weight"].to_numpy()
        )

        require(
            np.all(after >= prior - 1e-12),
            "Expected accuracy decreased after inspection.",
        )

        print(
            f"Reliability {reliability:.0%}: "
            f"mean prior={prior.mean():.4f}, "
            f"mean after={after.mean():.4f}, "
            f"mean EVSI={evsi.mean():.4f}"
        )

    return data


# ============================================================
# 7. BUILD GLOBAL AND REGIONAL RANKINGS
# ============================================================

def stable_rank(data, score_column, strategy):

    global_sorted = data.sort_values(
        [score_column, "building_id"],
        ascending=[False, True],
        kind="mergesort",
    )

    global_ranks = pd.Series(
        np.arange(1, len(global_sorted) + 1),
        index=global_sorted.index,
    )

    data[f"rank_global_{strategy}"] = (
        global_ranks.reindex(data.index).astype(int)
    )

    regional_sorted = data.sort_values(
        ["region", score_column, "building_id"],
        ascending=[True, False, True],
        kind="mergesort",
    )

    regional_ranks = (
        regional_sorted
        .groupby("region", sort=False)
        .cumcount()
        + 1
    )

    data[f"rank_region_{strategy}"] = (
        regional_ranks.reindex(data.index).astype(int)
    )

    return data


def build_rankings(data):

    print(
        "\n[5/8] Building global and regional rankings..."
    )

    rng = np.random.default_rng(RANDOM_SEED)

    data["random_score"] = rng.random(len(data))

    base_strategies = {
        "random": "random_score",

        "highest_uncertainty":
            "uncertainty_priority_score",

        "highest_spatial_degree":
            "normalized_spatial_degree",

        "uncertainty_x_connectivity":
            "uncertainty_connectivity_score",
    }

    voi_strategies = {}

    for reliability in RELIABILITIES:

        suffix = int(round(reliability * 100))

        voi_strategies[
            f"voi_unweighted_q{suffix}"
        ] = f"evsi_unweighted_q{suffix}"

        voi_strategies[
            f"voi_spatial_weighted_q{suffix}"
        ] = f"evsi_spatial_weighted_q{suffix}"

    all_strategies = {
        **base_strategies,
        **voi_strategies,
    }

    for strategy, score_column in all_strategies.items():

        data = stable_rank(
            data,
            score_column,
            strategy,
        )

    print("Ranking strategies:", len(all_strategies))
    print("Ranking generation: PASSED")

    return (
        data,
        base_strategies,
        voi_strategies,
    )


# ============================================================
# 8. BUDGET ALLOCATION AND BUILDING SELECTION
# ============================================================

def calculate_region_quotas(data, budget):

    counts = (
        data["region"]
        .value_counts()
        .sort_index()
    )

    raw = (
        counts
        / counts.sum()
        * budget
    )

    quotas = np.floor(raw).astype(int)

    remaining = (
        budget
        - int(quotas.sum())
    )

    remainders = (
        raw - quotas
    ).sort_values(
        ascending=False,
        kind="mergesort",
    )

    for region in remainders.index[:remaining]:

        quotas.loc[region] += 1

    require(
        int(quotas.sum()) == budget,
        "Regional quotas do not sum to total budget.",
    )

    return quotas.to_dict()


def select_global(data, rank_column, budget):

    selected = (
        data.sort_values(
            [rank_column, "building_id"],
            ascending=[True, True],
            kind="mergesort",
        )
        .head(budget)
        .copy()
    )

    require(
        len(selected) == budget,
        "Global selection budget mismatch.",
    )

    require(
        selected["building_id"].is_unique,
        "Duplicate building in global selection.",
    )

    return selected


def select_region_stratified(
    data,
    rank_column,
    budget,
):

    quotas = calculate_region_quotas(
        data,
        budget,
    )

    selected_parts = []

    for region, quota in quotas.items():

        if quota <= 0:
            continue

        regional_data = data[
            data["region"] == region
        ]

        selected_parts.append(
            regional_data.sort_values(
                [rank_column, "building_id"],
                ascending=[True, True],
                kind="mergesort",
            ).head(quota)
        )

    selected = pd.concat(
        selected_parts,
        ignore_index=True,
    )

    require(
        len(selected) == budget,
        "Regional selection budget mismatch.",
    )

    require(
        selected["building_id"].is_unique,
        "Duplicate building in regional selection.",
    )

    return selected, quotas


# ============================================================
# 9. EVALUATE SELECTED BUILDINGS
# ============================================================

def evaluate_selection(
    selected,
    strategy,
    allocation,
    reliability,
    budget_fraction,
    quotas,
):

    suffix = int(round(reliability * 100))

    unweighted_column = (
        f"evsi_unweighted_q{suffix}"
    )

    weighted_column = (
        f"evsi_spatial_weighted_q{suffix}"
    )

    region_counts = (
        selected["region"]
        .value_counts()
        .to_dict()
    )

    return {

        "reliability": reliability,

        "strategy": strategy,

        "allocation": allocation,

        "budget_fraction": budget_fraction,

        "budget_buildings": len(selected),

        "expected_total_unweighted_gain": (
            selected[unweighted_column].sum()
        ),

        "expected_total_spatial_weighted_gain": (
            selected[weighted_column].sum()
        ),

        "mean_unweighted_evsi": (
            selected[unweighted_column].mean()
        ),

        "mean_spatial_weighted_evsi": (
            selected[weighted_column].mean()
        ),

        "mean_uncertainty": (
            selected["uncertainty_priority_score"].mean()
        ),

        "mean_spatial_degree": (
            selected["spatial_degree"].mean()
        ),

        "antakya_count": region_counts.get("Antakya", 0),

        "jindires_count": region_counts.get("Jindires", 0),

        "nurdagi_count": region_counts.get("Nurdagi", 0),

        "regional_quotas": json.dumps(
            quotas,
            sort_keys=True,
        ),
    }


# ============================================================
# 10. RUN BUDGET AND COST COMPARISONS
# ============================================================

def run_comparisons(
    data,
    base_strategies,
    voi_strategies,
):

    print(
        "\n[6/8] Comparing inspection budgets and costs..."
    )

    summary_rows = []

    selected_parts = []

    total_buildings = len(data)

    for reliability in RELIABILITIES:

        suffix = int(round(reliability * 100))

        strategies = dict(base_strategies)

        strategies[
            f"voi_unweighted_q{suffix}"
        ] = voi_strategies[
            f"voi_unweighted_q{suffix}"
        ]

        strategies[
            f"voi_spatial_weighted_q{suffix}"
        ] = voi_strategies[
            f"voi_spatial_weighted_q{suffix}"
        ]

        for strategy in strategies:

            global_rank = (
                f"rank_global_{strategy}"
            )

            regional_rank = (
                f"rank_region_{strategy}"
            )

            for fraction in BUDGET_FRACTIONS:

                budget = max(
                    1,
                    int(np.ceil(
                        total_buildings * fraction
                    )),
                )

                # Global allocation.

                global_selected = select_global(
                    data,
                    global_rank,
                    budget,
                )

                summary_rows.append(
                    evaluate_selection(
                        global_selected,
                        strategy,
                        "global",
                        reliability,
                        fraction,
                        {"global": budget},
                    )
                )

                # Region-stratified allocation.

                regional_selected, quotas = (
                    select_region_stratified(
                        data,
                        regional_rank,
                        budget,
                    )
                )

                summary_rows.append(
                    evaluate_selection(
                        regional_selected,
                        strategy,
                        "region_stratified",
                        reliability,
                        fraction,
                        quotas,
                    )
                )

                # Export 10% selections only.

                if np.isclose(fraction, 0.10):

                    evsi_columns = [
                        f"evsi_unweighted_q{suffix}",
                        f"evsi_spatial_weighted_q{suffix}",
                    ]

                    export_columns = [
                        "building_id",
                        "region",
                        "node_index",
                        "spatial_degree",
                        "uncertainty_priority_score",
                        "normalized_entropy",
                        "normalized_spatial_degree",
                        "spatial_utility_weight",
                        *evsi_columns,
                    ]

                    for allocation, chosen in [
                        ("global", global_selected),
                        (
                            "region_stratified",
                            regional_selected,
                        ),
                    ]:

                        part = chosen[
                            export_columns
                        ].copy()

                        part["reliability"] = reliability

                        part["strategy"] = strategy

                        part["allocation"] = allocation

                        part["budget_fraction"] = fraction

                        selected_parts.append(part)

    summary = pd.DataFrame(summary_rows)

    # Constant hypothetical inspection cost.
    # Uniform cost does not change ranking within a fixed budget.

    cost_rows = []

    for _, row in summary.iterrows():

        for cost in COSTS_PER_INSPECTION:

            record = row.to_dict()

            total_cost = (
                cost * row["budget_buildings"]
            )

            record["inspection_cost_per_building"] = cost

            record["total_inspection_cost"] = total_cost

            record["net_unweighted_value"] = (
                row["expected_total_unweighted_gain"]
                - total_cost
            )

            record["net_spatial_weighted_value"] = (
                row["expected_total_spatial_weighted_gain"]
                - total_cost
            )

            cost_rows.append(record)

    cost_summary = pd.DataFrame(cost_rows)

    selected_buildings = pd.concat(
        selected_parts,
        ignore_index=True,
    )

    print(
        "Budget comparison records:",
        len(summary),
    )

    print(
        "Cost sensitivity records:",
        len(cost_summary),
    )

    print(
        "Selected building records:",
        len(selected_buildings),
    )

    return (
        summary,
        cost_summary,
        selected_buildings,
    )


# ============================================================
# 11. SAVE EXPERIMENT OUTPUTS
# ============================================================

def save_outputs(
    data,
    summary,
    cost_summary,
    selected_buildings,
):

    print(
        "\n[7/8] Saving experiment outputs..."
    )

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    # Ground-truth fields are intentionally excluded.

    candidate_columns = [
        "building_id",
        "region",
        "node_index",
        "fold",
        "spatial_degree",
        "normalized_spatial_degree",
        "spatial_utility_weight",
        "uncertainty_priority_score",
        "normalized_entropy",
        "uncertainty_connectivity_score",
        "random_score",
    ]

    for reliability in RELIABILITIES:

        suffix = int(round(reliability * 100))

        candidate_columns.extend([
            f"prior_accuracy_q{suffix}",
            f"expected_accuracy_after_q{suffix}",
            f"evsi_unweighted_q{suffix}",
            f"evsi_spatial_weighted_q{suffix}",
        ])

    candidate_columns.extend([
        column
        for column in data.columns
        if column.startswith("rank_global_")
        or column.startswith("rank_region_")
    ])

    candidate_columns = list(
        dict.fromkeys(candidate_columns)
    )

    missing_columns = (
        set(candidate_columns)
        - set(data.columns)
    )

    require(
        not missing_columns,
        f"Candidate export columns missing: {missing_columns}",
    )

    candidate_export = data[
        candidate_columns
    ].copy()

    forbidden_columns = {
        "actual",
        "damage_lev",
        "mlp_correct",
        "gcn_correct",
        "mlp_predicted",
        "gcn_predicted",
    }

    require(
        not (
            forbidden_columns
            & set(candidate_export.columns)
        ),
        "Ground-truth fields leaked into candidate export.",
    )

    candidate_export.to_csv(
        OUTPUT_DIR
        / "inspection_voi_candidate_scores.csv",
        index=False,
    )

    summary.to_csv(
        OUTPUT_DIR
        / "inspection_voi_budget_comparison.csv",
        index=False,
    )

    cost_summary.to_csv(
        OUTPUT_DIR
        / "inspection_voi_cost_sensitivity.csv",
        index=False,
    )

    selected_buildings.to_csv(
        OUTPUT_DIR
        / "inspection_voi_selected_buildings_top10pct.csv",
        index=False,
    )

    config = {

        "project": "SeismoTwin",

        "graph": "building_graph_radius_50m",

        "building_count": int(len(data)),

        "class_count": CLASS_COUNT,

        "inspection_reliabilities": RELIABILITIES,

        "inspection_budgets": BUDGET_FRACTIONS,

        "hypothetical_inspection_costs": (
            COSTS_PER_INSPECTION
        ),

        "observation_model": {
            "correct_observation_probability": "q",
            "incorrect_observation_probability": "(1-q)/3",
            "error_model": "symmetric",
        },

        "utility_model": {
            "correct_nominal_class": 1.0,
            "incorrect_nominal_class": 0.0,
        },

        "spatial_weight": (
            "1 + normalized log spatial degree"
        ),

        "regional_allocation": (
            "Proportional allocation using largest remainder"
        ),

        "limitations": [
            "Damage levels are treated as nominal classes.",
            "Semantic mapping of damage labels is not assumed.",
            "Inspection reliability values are hypothetical.",
            "Inspection errors are assumed symmetric.",
            "Spatial degree measures nearby-building connectivity only.",
            "Spatial weighting is a hypothetical consequence proxy.",
            "Inspection costs are hypothetical normalized penalties.",
            "No field inspection outcomes are available.",
            "No real emergency-response benefit is established.",
            "Ground-truth labels are used only for alignment checks.",
            "Ground-truth labels are excluded from ranking and selection.",
        ],
    }

    with open(
        OUTPUT_DIR
        / "inspection_voi_experiment_config.json",
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            config,
            file,
            indent=4,
        )

    print("All output files saved.")


# ============================================================
# 12. FINAL VALIDATION AND REPORT
# ============================================================


def final_report(
    data,
    summary,
    cost_summary,
    selected_buildings,
):

    print(
        "\n[8/8] Validating and reporting results..."
    )

    # --------------------------------------------------
    # 1. Validate candidate dataset
    # --------------------------------------------------

    require(
        len(data) == EXPECTED_BUILDING_COUNT,
        (
            f"Expected {EXPECTED_BUILDING_COUNT} candidates, "
            f"found {len(data)}."
        ),
    )

    require(
        data["building_id"].is_unique,
        "Duplicate candidate building IDs.",
    )

    require(
        not summary.empty,
        "Budget comparison output is empty.",
    )

    require(
        len(cost_summary)
        == len(summary) * len(COSTS_PER_INSPECTION),
        "Cost sensitivity record count mismatch.",
    )

    require(
        selected_buildings["building_id"].notna().all(),
        "Missing selected building IDs.",
    )

    # --------------------------------------------------
    # 2. Validate reliability-specific EVSI values
    # --------------------------------------------------

    require(
        "reliability" in selected_buildings.columns,
        "Selected buildings are missing reliability column.",
    )

    require(
        selected_buildings["reliability"].notna().all(),
        "Missing reliability values in selected buildings.",
    )

    allowed_reliabilities = {
        round(float(r), 2)
        for r in RELIABILITIES
    }

    observed_reliabilities = {
        round(float(r), 2)
        for r in selected_buildings["reliability"].unique()
    }

    require(
        observed_reliabilities.issubset(
            allowed_reliabilities
        ),
        "Unexpected reliability scenario detected.",
    )

    for reliability in RELIABILITIES:

        suffix = int(round(reliability * 100))

        column = f"evsi_unweighted_q{suffix}"

        require(
            column in selected_buildings.columns,
            f"Missing EVSI column: {column}",
        )

        scenario_mask = np.isclose(
            selected_buildings["reliability"].astype(float),
            float(reliability),
        )

        scenario_values = selected_buildings.loc[
            scenario_mask,
            column,
        ]

        require(
            len(scenario_values) > 0,
            f"No selected records for reliability {reliability}.",
        )

        require(
            scenario_values.notna().all(),
            (
                f"Missing EVSI values for reliability "
                f"{suffix}."
            ),
        )

        require(
            np.isfinite(
                scenario_values.to_numpy(dtype=float)
            ).all(),
            (
                f"Non-finite EVSI values for reliability "
                f"{suffix}."
            ),
        )

        weighted_column = (
            f"evsi_spatial_weighted_q{suffix}"
        )

        require(
            weighted_column in selected_buildings.columns,
            f"Missing weighted EVSI column: {weighted_column}",
        )

        weighted_values = selected_buildings.loc[
            scenario_mask,
            weighted_column,
        ]

        require(
            weighted_values.notna().all(),
            (
                f"Missing spatial-weighted EVSI values "
                f"for reliability {suffix}."
            ),
        )

        require(
            np.isfinite(
                weighted_values.to_numpy(dtype=float)
            ).all(),
            (
                f"Non-finite spatial-weighted EVSI values "
                f"for reliability {suffix}."
            ),
        )

    print(
        "Reliability-specific EVSI validation: PASSED"
    )

    # --------------------------------------------------
    # 3. Validate budget comparison
    # --------------------------------------------------

    five_percent = summary[
        np.isclose(
            summary["budget_fraction"],
            0.05,
        )
    ].copy()

    require(
        not five_percent.empty,
        "No 5% inspection budget results found.",
    )

    display_columns = [
        "reliability",
        "strategy",
        "allocation",
        "expected_total_unweighted_gain",
        "expected_total_spatial_weighted_gain",
        "mean_spatial_degree",
        "antakya_count",
        "jindires_count",
        "nurdagi_count",
    ]

    require(
        set(display_columns).issubset(
            five_percent.columns
        ),
        "Budget summary is missing reporting columns.",
    )

    # --------------------------------------------------
    # 4. Print final report
    # --------------------------------------------------

    print(
        "\nCandidate count:",
        len(data),
    )

    print(
        "5% inspection budget:",
        int(np.ceil(len(data) * 0.05)),
    )

    print(
        "Budget comparison records:",
        len(summary),
    )

    print(
        "Cost sensitivity records:",
        len(cost_summary),
    )

    print(
        "Selected building records:",
        len(selected_buildings),
    )

    print(
        "\n5% INSPECTION BUDGET COMPARISON"
    )

    print(
        five_percent[display_columns]
        .round(5)
        .to_string(index=False)
    )

    # --------------------------------------------------
    # 5. Output files
    # --------------------------------------------------

    print("\nOUTPUT DIRECTORY:")
    print(OUTPUT_DIR)

    print("\nCREATED FILES:")

    print("- inspection_voi_candidate_scores.csv")

    print("- inspection_voi_budget_comparison.csv")

    print("- inspection_voi_cost_sensitivity.csv")

    print("- inspection_voi_selected_buildings_top10pct.csv")

    print("- inspection_voi_experiment_config.json")

    print(
        "\nINSPECTION VOI SIMULATION: PASSED"
    )

# ============================================================
# 13. MAIN EXECUTION
# ============================================================

def main():

    # Step 1: Load and align input files.

    nodes, edges, data = load_inputs()

    # Step 2: Validate graph and calculate degree.

    degree_lookup = calculate_spatial_degree(
        nodes,
        edges,
    )

    data = data.merge(
        degree_lookup,
        on="building_id",
        how="inner",
        validate="one_to_one",
    )

    require(
        len(data) == len(nodes),
        "Spatial degree alignment failed.",
    )

    # Step 3: Build label-neutral candidate scores.

    data, probabilities = build_candidate_scores(
        data
    )

    # Step 4: Calculate analytical EVSI.

    data = add_voi_scores(
        data,
        probabilities,
    )

    # Step 5: Generate inspection rankings.

    (
        data,
        base_strategies,
        voi_strategies,
    ) = build_rankings(data)

    # Step 6: Compare budgets and policies.

    (
        summary,
        cost_summary,
        selected_buildings,
    ) = run_comparisons(
        data,
        base_strategies,
        voi_strategies,
    )

    # Step 7: Save all experiment outputs.

    save_outputs(
        data,
        summary,
        cost_summary,
        selected_buildings,
    )

    # Step 8: Validate and print report.

    final_report(
        data,
        summary,
        cost_summary,
        selected_buildings,
    )


if __name__ == "__main__":

    main()