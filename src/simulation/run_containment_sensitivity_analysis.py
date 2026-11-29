from pathlib import Path
import json
import math

import numpy as np
import pandas as pd


# ============================================================
# 1. CONFIGURATION
# ============================================================

ROOT = Path(__file__).resolve().parents[2]

NODE_PATH = (
    ROOT / "data" / "processed"
    / "building_graph_nodes_50m.parquet"
)

EDGE_PATH = (
    ROOT / "data" / "processed"
    / "building_graph_edges_50m.parquet"
)

INSPECTION_PATH = (
    ROOT / "experiments" / "inspection_voi"
    / "inspection_voi_candidate_scores.csv"
)

# Previous experiment: read-only comparison for q = 0.70.
PREVIOUS_RUN_PATH = (
    ROOT / "experiments"
    / "inspection_informed_disruption"
    / "inspection_informed_run_metrics.csv"
)

OUTPUT_DIR = (
    ROOT / "experiments"
    / "containment_sensitivity"
)

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

EXPECTED_BUILDINGS = 30122
EXPECTED_UNDIRECTED_EDGES = 351434

SEED_FRACTIONS = [0.001, 0.005, 0.010]
TRANSMISSION_PROBABILITIES = [0.01, 0.03, 0.05]

RUNS_PER_SCENARIO = 20

INSPECTION_BUDGETS = [0.01, 0.05, 0.10]

CONTAINMENT_PROBABILITIES = [0.30, 0.50, 0.70, 0.90]

VOI_RELIABILITY = "q75"

RANDOM_SEED = 20261129

MAX_PROPAGATION_STEPS = 128

STRATEGIES = [
    "random",
    "highest_uncertainty",
    "highest_spatial_degree",
    "uncertainty_x_connectivity",
    "voi_unweighted_q75",
    "voi_spatial_weighted_q75",
]

ALLOCATIONS = [
    "global",
    "region_stratified",
]

RANK_COLUMNS = {
    "random": {
        "global": "rank_global_random",
        "region_stratified": "rank_region_random",
    },
    "highest_uncertainty": {
        "global": "rank_global_highest_uncertainty",
        "region_stratified": "rank_region_highest_uncertainty",
    },
    "highest_spatial_degree": {
        "global": "rank_global_highest_spatial_degree",
        "region_stratified": "rank_region_highest_spatial_degree",
    },
    "uncertainty_x_connectivity": {
        "global": "rank_global_uncertainty_x_connectivity",
        "region_stratified": "rank_region_uncertainty_x_connectivity",
    },
    "voi_unweighted_q75": {
        "global": "rank_global_voi_unweighted_q75",
        "region_stratified": "rank_region_voi_unweighted_q75",
    },
    "voi_spatial_weighted_q75": {
        "global": "rank_global_voi_spatial_weighted_q75",
        "region_stratified": "rank_region_voi_spatial_weighted_q75",
    },
}


# ============================================================
# 2. VALIDATION HELPERS
# ============================================================

def require(condition, message):
    if not condition:
        raise ValueError(message)


def normalize_region(value):
    return str(value).strip().lower()


def validate_rank_column(candidates, column, scope):
    require(
        column in candidates.columns,
        f"Missing ranking column: {column}",
    )

    values = pd.to_numeric(
        candidates[column],
        errors="coerce",
    )

    require(
        values.notna().all(),
        f"Missing or non-numeric ranking values: {column}",
    )

    numeric_values = values.to_numpy(dtype=np.float64)

    require(
        np.isfinite(numeric_values).all(),
        f"Non-finite ranking values: {column}",
    )

    require(
        np.all(numeric_values == np.floor(numeric_values)),
        f"Non-integer ranking values: {column}",
    )

    candidates[column] = values.astype(np.int64)

    if scope == "global":
        expected = np.arange(
            1,
            len(candidates) + 1,
            dtype=np.int64,
        )

        actual = np.sort(
            candidates[column].to_numpy(),
        )

        require(
            np.array_equal(actual, expected),
            f"Global ranking is not a complete 1..N permutation: {column}",
        )

    elif scope == "region_stratified":
        for region, group in candidates.groupby(
            "_region_key",
            sort=False,
        ):
            expected = np.arange(
                1,
                len(group) + 1,
                dtype=np.int64,
            )

            actual = np.sort(
                group[column].to_numpy(),
            )

            require(
                np.array_equal(actual, expected),
                (
                    "Regional ranking is not a complete 1..N "
                    f"permutation within region '{region}': {column}"
                ),
            )

    else:
        raise ValueError(f"Unknown ranking scope: {scope}")


# ============================================================
# 3. LOAD AND VALIDATE GRAPH
# ============================================================

def load_graph():
    print("\n[1/9] Loading and validating graph...")

    require(NODE_PATH.exists(), f"Missing file: {NODE_PATH}")
    require(EDGE_PATH.exists(), f"Missing file: {EDGE_PATH}")

    nodes = pd.read_parquet(NODE_PATH)
    edges = pd.read_parquet(EDGE_PATH)

    required_node_columns = [
        "building_id",
        "region",
        "node_index",
    ]

    required_edge_columns = [
        "source_node",
        "target_node",
    ]

    for column in required_node_columns:
        require(
            column in nodes.columns,
            f"Missing node column: {column}",
        )

    for column in required_edge_columns:
        require(
            column in edges.columns,
            f"Missing edge column: {column}",
        )

    require(
        len(nodes) == EXPECTED_BUILDINGS,
        f"Unexpected building count: {len(nodes)}",
    )

    require(
        nodes["building_id"].notna().all(),
        "Missing building IDs.",
    )

    require(
        nodes["building_id"].is_unique,
        "Duplicate building IDs.",
    )

    require(
        nodes["region"].notna().all(),
        "Missing graph region values.",
    )

    require(
        nodes["node_index"].notna().all(),
        "Missing node indices.",
    )

    require(
        nodes["node_index"].is_unique,
        "Duplicate node indices.",
    )

    nodes["node_index"] = pd.to_numeric(
        nodes["node_index"],
        errors="coerce",
    )

    require(
        nodes["node_index"].notna().all(),
        "Invalid node indices.",
    )

    require(
        np.all(
            nodes["node_index"].to_numpy()
            == np.floor(nodes["node_index"].to_numpy())
        ),
        "Node indices must be integers.",
    )

    nodes["node_index"] = nodes["node_index"].astype(np.int64)

    nodes = nodes.sort_values(
        "node_index",
    ).reset_index(drop=True)

    node_indices = nodes["node_index"].to_numpy(dtype=np.int64)

    require(
        np.array_equal(
            node_indices,
            np.arange(len(nodes), dtype=np.int64),
        ),
        "Node indices must be contiguous and 0-based.",
    )

    source = pd.to_numeric(
        edges["source_node"],
        errors="coerce",
    )

    target = pd.to_numeric(
        edges["target_node"],
        errors="coerce",
    )

    require(
        source.notna().all() and target.notna().all(),
        "Invalid edge node indices.",
    )

    source = source.to_numpy(dtype=np.int64)
    target = target.to_numpy(dtype=np.int64)

    require(
        np.all((source >= 0) & (source < len(nodes))),
        "Invalid source node.",
    )

    require(
        np.all((target >= 0) & (target < len(nodes))),
        "Invalid target node.",
    )

    require(
        np.all(source != target),
        "Self-loops detected.",
    )

    canonical_pairs = np.column_stack([
        np.minimum(source, target),
        np.maximum(source, target),
    ])

    unique_pairs = np.unique(
        canonical_pairs,
        axis=0,
    )

    require(
        len(unique_pairs) == len(edges),
        "Duplicate undirected edges detected.",
    )

    require(
        len(unique_pairs) == EXPECTED_UNDIRECTED_EDGES,
        f"Unexpected undirected edge count: {len(unique_pairs)}",
    )

    source = unique_pairs[:, 0].astype(np.int64)
    target = unique_pairs[:, 1].astype(np.int64)

    regions = nodes["region"].astype(str).to_numpy()

    require(
        np.all(regions[source] == regions[target]),
        "Cross-region edges detected.",
    )

    print("Buildings:", len(nodes))
    print("Undirected edges:", len(source))
    print("Graph validation: PASSED")

    return nodes, source, target


# ============================================================
# 4. BUILD CSR ADJACENCY
# ============================================================

def build_adjacency(node_count, source, target):
    print("\n[2/9] Building adjacency...")

    directed_source = np.concatenate([
        source,
        target,
    ])

    directed_target = np.concatenate([
        target,
        source,
    ])

    order = np.argsort(
        directed_source,
        kind="stable",
    )

    directed_source = directed_source[order]
    adjacency = directed_target[order]

    degrees = np.bincount(
        directed_source,
        minlength=node_count,
    )

    indptr = np.zeros(
        node_count + 1,
        dtype=np.int64,
    )

    indptr[1:] = np.cumsum(degrees)

    require(
        indptr[-1] == len(adjacency),
        "CSR adjacency validation failed.",
    )

    require(
        len(adjacency) == 2 * EXPECTED_UNDIRECTED_EDGES,
        "Unexpected directed adjacency size.",
    )

    print("Directed adjacency entries:", len(adjacency))
    print("Mean degree:", round(float(degrees.mean()), 3))
    print("Maximum degree:", int(degrees.max()))
    print("Isolated nodes:", int((degrees == 0).sum()))

    return indptr, adjacency


# ============================================================
# 5. LOAD INSPECTION RANKINGS
# ============================================================

def load_inspection_candidates(nodes):
    print("\n[3/9] Loading inspection rankings...")

    require(
        INSPECTION_PATH.exists(),
        f"Missing inspection file: {INSPECTION_PATH}",
    )

    candidates = pd.read_csv(INSPECTION_PATH)

    required_columns = [
        "building_id",
        "region",
        "node_index",
        "spatial_degree",
    ]

    for column in required_columns:
        require(
            column in candidates.columns,
            f"Missing candidate column: {column}",
        )

    require(
        len(candidates) == len(nodes),
        "Inspection candidate count mismatch.",
    )

    require(
        candidates["building_id"].notna().all(),
        "Missing candidate building IDs.",
    )

    require(
        candidates["building_id"].is_unique,
        "Duplicate candidate building IDs.",
    )

    require(
        candidates["region"].notna().all(),
        "Missing candidate region values.",
    )

    candidates["node_index"] = pd.to_numeric(
        candidates["node_index"],
        errors="coerce",
    )

    require(
        candidates["node_index"].notna().all(),
        "Invalid candidate node indices.",
    )

    require(
        np.all(
            candidates["node_index"].to_numpy()
            == np.floor(candidates["node_index"].to_numpy())
        ),
        "Candidate node indices must be integers.",
    )

    candidates["node_index"] = candidates["node_index"].astype(np.int64)

    candidates = candidates.sort_values(
        "node_index",
    ).reset_index(drop=True)

    candidates["_region_key"] = (
        candidates["region"].map(normalize_region)
    )

    require(
        np.array_equal(
            candidates["node_index"].to_numpy(),
            np.arange(len(nodes), dtype=np.int64),
        ),
        "Candidate node indices do not align.",
    )

    require(
        np.array_equal(
            candidates["building_id"].astype(str).to_numpy(),
            nodes["building_id"].astype(str).to_numpy(),
        ),
        "Building IDs do not align with graph.",
    )

    require(
        np.array_equal(
            candidates["_region_key"].to_numpy(),
            nodes["region"].map(normalize_region).to_numpy(),
        ),
        "Region metadata does not align with graph.",
    )

    for strategy, allocations in RANK_COLUMNS.items():
        for allocation, column in allocations.items():
            validate_rank_column(
                candidates=candidates,
                column=column,
                scope=allocation,
            )

    candidates["spatial_degree"] = pd.to_numeric(
        candidates["spatial_degree"],
        errors="coerce",
    )

    require(
        candidates["spatial_degree"].notna().all(),
        "Invalid spatial degree values.",
    )

    require(
        np.isfinite(
            candidates["spatial_degree"].to_numpy(dtype=float)
        ).all(),
        "Non-finite spatial degree values.",
    )

    require(
        candidates["spatial_degree"].ge(0).all(),
        "Negative spatial degree.",
    )

    print("Candidate count:", len(candidates))
    print("Strategies:", len(STRATEGIES))
    print("Global ranking columns validated:", len(STRATEGIES))
    print("Regional ranking columns validated:", len(STRATEGIES))
    print("Ranking validation: PASSED")

    return candidates


# ============================================================
# 6. REGION-STRATIFIED BUDGET ALLOCATION
# ============================================================

def calculate_region_quotas(candidates, budget_count):
    population = (
        candidates.groupby("_region_key", sort=True)
        .size()
        .to_dict()
    )

    total_population = sum(population.values())

    exact_quotas = {
        region: count * budget_count / total_population
        for region, count in population.items()
    }

    quotas = {
        region: int(math.floor(value))
        for region, value in exact_quotas.items()
    }

    remaining = budget_count - sum(quotas.values())

    remainder_order = sorted(
        population.keys(),
        key=lambda region: (
            -(exact_quotas[region] - quotas[region]),
            region,
        ),
    )

    for region in remainder_order[:remaining]:
        quotas[region] += 1

    require(
        sum(quotas.values()) == budget_count,
        "Regional quota allocation failed.",
    )

    for region, quota in quotas.items():
        require(
            0 <= quota <= population[region],
            f"Invalid quota for region {region}.",
        )

    return quotas


# ============================================================
# 7. BUILD SELECTION MASKS AND POLICIES
# ============================================================

def build_selection_mask(
    candidates,
    strategy,
    allocation,
    budget_fraction,
):
    budget_count = int(
        math.ceil(len(candidates) * budget_fraction)
    )

    budget_count = min(
        budget_count,
        len(candidates),
    )

    rank_column = RANK_COLUMNS[strategy][allocation]

    selected_indices = []

    if allocation == "global":
        selected = (
            candidates
            .sort_values(
                [rank_column, "building_id"],
                kind="stable",
            )
            .head(budget_count)
        )

        selected_indices = selected["node_index"].to_numpy(
            dtype=np.int64,
        )

    elif allocation == "region_stratified":
        quotas = calculate_region_quotas(
            candidates,
            budget_count,
        )

        for region, quota in quotas.items():
            if quota == 0:
                continue

            regional = candidates[
                candidates["_region_key"] == region
            ]

            selected = (
                regional
                .sort_values(
                    [rank_column, "building_id"],
                    kind="stable",
                )
                .head(quota)
            )

            selected_indices.extend(
                selected["node_index"].to_numpy(dtype=np.int64)
            )

    else:
        raise ValueError(f"Unknown allocation: {allocation}")

    selected_indices = np.asarray(
        selected_indices,
        dtype=np.int64,
    )

    require(
        len(selected_indices) == budget_count,
        "Selected inspection count does not match budget.",
    )

    require(
        len(np.unique(selected_indices)) == budget_count,
        "Duplicate selected inspection nodes.",
    )

    mask = np.zeros(
        len(candidates),
        dtype=bool,
    )

    mask[selected_indices] = True

    return mask, budget_count


def build_policies(candidates):
    print("\n[4/9] Building inspection policies...")

    policies = []

    policies.append({
        "policy_id": "no_inspection",
        "strategy": "no_inspection",
        "allocation": "none",
        "budget_fraction": 0.0,
        "budget_buildings": 0,
        "selected_mask": np.zeros(
            len(candidates),
            dtype=bool,
        ),
    })

    for strategy in STRATEGIES:
        for allocation in ALLOCATIONS:
            for budget_fraction in INSPECTION_BUDGETS:
                mask, budget_count = build_selection_mask(
                    candidates,
                    strategy,
                    allocation,
                    budget_fraction,
                )

                policy_id = (
                    f"{strategy}__{allocation}"
                    f"__budget_{budget_fraction:.2f}"
                )

                policies.append({
                    "policy_id": policy_id,
                    "strategy": strategy,
                    "allocation": allocation,
                    "budget_fraction": budget_fraction,
                    "budget_buildings": budget_count,
                    "selected_mask": mask,
                })

    expected_policy_count = (
        1
        + len(STRATEGIES)
        * len(ALLOCATIONS)
        * len(INSPECTION_BUDGETS)
    )

    require(
        len(policies) == expected_policy_count,
        "Unexpected number of policies.",
    )

    for policy in policies:
        require(
            int(policy["selected_mask"].sum())
            == policy["budget_buildings"],
            f"Selection count mismatch: {policy['policy_id']}",
        )

    print("Policies including baseline:", len(policies))
    print("Intervention policies:", len(policies) - 1)
    print("Policy validation: PASSED")

    return policies


# ============================================================
# 8. SIMULATE ONE POLICY
# ============================================================

def simulate_one_policy(
    indptr,
    adjacency,
    node_count,
    seed_nodes,
    edge_uniform,
    containment_uniform,
    transmission_probability,
    containment_probability,
    policy,
):
    affected = np.zeros(
        node_count,
        dtype=bool,
    )

    affected[seed_nodes] = True

    selected_mask = policy["selected_mask"]

    # The same node-level random draws are reused for every
    # containment probability. Higher probabilities therefore
    # produce nested containment-success sets.
    containment_succeeds = (
        selected_mask
        & (containment_uniform < containment_probability)
    )

    # A contained building remains affected but cannot propagate.
    frontier = seed_nodes[
        ~containment_succeeds[seed_nodes]
    ]

    last_active_step = 0
    extinction_step = 0 if len(frontier) == 0 else None

    for step in range(1, MAX_PROPAGATION_STEPS + 1):
        if len(frontier) == 0:
            break

        starts = indptr[frontier]
        ends = indptr[frontier + 1]
        lengths = ends - starts

        valid = lengths > 0

        if not valid.any():
            frontier = np.empty(0, dtype=np.int64)
            extinction_step = step
            break

        starts = starts[valid]
        lengths = lengths[valid]

        edge_positions = np.concatenate([
            np.arange(
                start,
                start + length,
                dtype=np.int64,
            )
            for start, length in zip(starts, lengths)
        ])

        neighbors = adjacency[edge_positions]

        eligible = ~affected[neighbors]

        if not eligible.any():
            frontier = np.empty(0, dtype=np.int64)
            extinction_step = step
            break

        eligible_positions = edge_positions[eligible]
        eligible_neighbors = neighbors[eligible]

        successful = (
            edge_uniform[eligible_positions]
            < transmission_probability
        )

        if not successful.any():
            frontier = np.empty(0, dtype=np.int64)
            extinction_step = step
            break

        newly_affected = np.unique(
            eligible_neighbors[successful]
        )

        if len(newly_affected) == 0:
            frontier = np.empty(0, dtype=np.int64)
            extinction_step = step
            break

        affected[newly_affected] = True
        last_active_step = step

        # Containment prevents onward propagation, not initial impact.
        frontier = newly_affected[
            ~containment_succeeds[newly_affected]
        ]

        if len(frontier) == 0:
            extinction_step = step
            break

    extinct = len(frontier) == 0

    affected_count = int(affected.sum())

    return {
        "policy_id": policy["policy_id"],
        "strategy": policy["strategy"],
        "allocation": policy["allocation"],
        "budget_fraction": policy["budget_fraction"],
        "budget_buildings": policy["budget_buildings"],
        "affected_buildings": affected_count,
        "affected_fraction": affected_count / node_count,
        "last_active_step": last_active_step,
        "extinction_step": extinction_step,
        "extinct_by_maximum_horizon": extinct,
        "horizon_truncated": not extinct,
    }


# ============================================================
# 9. RUN PAIRED SENSITIVITY EXPERIMENT
# ============================================================

def run_experiment(
    nodes,
    indptr,
    adjacency,
    policies,
):
    print("\n[5/9] Running paired containment sensitivity experiment...")

    node_count = len(nodes)
    records = []

    scenario_number = 0

    total_scenarios = (
        len(SEED_FRACTIONS)
        * len(TRANSMISSION_PROBABILITIES)
    )

    baseline_policy = next(
        p for p in policies
        if p["strategy"] == "no_inspection"
    )

    intervention_policies = [
        p for p in policies
        if p["strategy"] != "no_inspection"
    ]

    for seed_fraction in SEED_FRACTIONS:
        seed_count = max(
            1,
            int(math.ceil(node_count * seed_fraction)),
        )

        for transmission_probability in TRANSMISSION_PROBABILITIES:
            scenario_number += 1

            scenario_id = (
                f"seed_{seed_fraction:.3f}"
                f"_transmission_{transmission_probability:.2f}"
            )

            print(
                f"\nScenario {scenario_number}/{total_scenarios}: "
                f"{scenario_id}"
            )

            for run_number in range(1, RUNS_PER_SCENARIO + 1):

                # Preserve the exact deterministic seed formula
                # used in the completed 70% experiment.
                rng = np.random.default_rng(
                    RANDOM_SEED
                    + scenario_number * 100000
                    + run_number
                )

                # Generate the random inputs ONCE per paired run.
                seed_nodes = rng.choice(
                    node_count,
                    size=seed_count,
                    replace=False,
                )

                edge_uniform = rng.random(
                    len(adjacency)
                )

                containment_uniform = rng.random(
                    node_count
                )

                # Baseline is independent of containment probability.
                baseline_result = simulate_one_policy(
                    indptr=indptr,
                    adjacency=adjacency,
                    node_count=node_count,
                    seed_nodes=seed_nodes,
                    edge_uniform=edge_uniform,
                    containment_uniform=containment_uniform,
                    transmission_probability=transmission_probability,
                    containment_probability=0.0,
                    policy=baseline_policy,
                )

                baseline_count = baseline_result["affected_buildings"]

                for containment_probability in CONTAINMENT_PROBABILITIES:

                    # Record the same paired baseline under each
                    # containment probability for convenient grouping.
                    baseline_reduction = 0

                    records.append({
                        "scenario_id": scenario_id,
                        "seed_fraction": seed_fraction,
                        "transmission_probability": transmission_probability,
                        "run": run_number,
                        "initial_seed_count": seed_count,
                        "containment_success_probability":
                            containment_probability,
                        **baseline_result,
                        "baseline_affected_buildings": baseline_count,
                        "absolute_impact_reduction": baseline_reduction,
                        "relative_impact_reduction": 0.0,
                    })

                    for policy in intervention_policies:
                        result = simulate_one_policy(
                            indptr=indptr,
                            adjacency=adjacency,
                            node_count=node_count,
                            seed_nodes=seed_nodes,
                            edge_uniform=edge_uniform,
                            containment_uniform=containment_uniform,
                            transmission_probability=transmission_probability,
                            containment_probability=containment_probability,
                            policy=policy,
                        )

                        reduction = (
                            baseline_count
                            - result["affected_buildings"]
                        )

                        reduction_fraction = (
                            reduction / baseline_count
                            if baseline_count > 0
                            else 0.0
                        )

                        records.append({
                            "scenario_id": scenario_id,
                            "seed_fraction": seed_fraction,
                            "transmission_probability": transmission_probability,
                            "run": run_number,
                            "initial_seed_count": seed_count,
                            "containment_success_probability":
                                containment_probability,
                            **result,
                            "baseline_affected_buildings": baseline_count,
                            "absolute_impact_reduction": reduction,
                            "relative_impact_reduction": reduction_fraction,
                        })

            print(
                "Completed paired runs:",
                RUNS_PER_SCENARIO,
            )

    run_df = pd.DataFrame(records)

    expected_rows = (
        total_scenarios
        * RUNS_PER_SCENARIO
        * len(policies)
        * len(CONTAINMENT_PROBABILITIES)
    )

    require(
        len(run_df) == expected_rows,
        (
            f"Unexpected run record count: {len(run_df)}; "
            f"expected {expected_rows}"
        ),
    )

    print("\nTotal sensitivity simulation records:", len(run_df))

    return run_df


# ============================================================
# 10. SUMMARIZE RESULTS
# ============================================================

def summarize_results(run_df):
    print("\n[6/9] Summarizing sensitivity results...")

    group_columns = [
        "containment_success_probability",
        "scenario_id",
        "seed_fraction",
        "transmission_probability",
        "strategy",
        "allocation",
        "budget_fraction",
        "budget_buildings",
    ]

    summary = (
        run_df
        .groupby(group_columns, dropna=False)
        .agg(
            runs=("run", "count"),
            mean_affected_buildings=("affected_buildings", "mean"),
            std_affected_buildings=("affected_buildings", "std"),
            median_affected_buildings=("affected_buildings", "median"),
            p90_affected_buildings=(
                "affected_buildings",
                lambda x: x.quantile(0.90),
            ),
            mean_baseline_affected_buildings=(
                "baseline_affected_buildings",
                "mean",
            ),
            mean_absolute_impact_reduction=(
                "absolute_impact_reduction",
                "mean",
            ),
            mean_relative_impact_reduction=(
                "relative_impact_reduction",
                "mean",
            ),
            mean_last_active_step=("last_active_step", "mean"),
            extinction_fraction=(
                "extinct_by_maximum_horizon",
                "mean",
            ),
            horizon_truncation_fraction=("horizon_truncated", "mean"),
        )
        .reset_index()
    )

    require(
        summary["runs"].eq(RUNS_PER_SCENARIO).all(),
        "Unexpected number of runs in scenario summary.",
    )

    # Baseline must be identical across all containment probabilities.
    baseline = run_df[
        run_df["strategy"] == "no_inspection"
    ]

    baseline_check = (
        baseline.groupby(
            ["scenario_id", "run"],
        )["affected_buildings"]
        .nunique()
    )

    require(
        baseline_check.eq(1).all(),
        "Baseline changed across containment probabilities.",
    )

    # Each q/scenario/run must have exactly one baseline row.
    baseline_counts = (
        baseline.groupby(
            [
                "containment_success_probability",
                "scenario_id",
                "run",
            ]
        )
        .size()
    )

    require(
        baseline_counts.eq(1).all(),
        "Expected exactly one baseline record per q/scenario/run.",
    )

    # Validate no missing or non-finite reduction values.
    require(
        np.isfinite(
            run_df["absolute_impact_reduction"].to_numpy(dtype=float)
        ).all(),
        "Invalid absolute reduction values.",
    )

    require(
        np.isfinite(
            run_df["relative_impact_reduction"].to_numpy(dtype=float)
        ).all(),
        "Invalid relative reduction values.",
    )

    print("Paired baseline validation: PASSED")
    print("Sensitivity summary validation: PASSED")

    return summary


def build_overall_summary(run_df):
    intervention = run_df[
        run_df["strategy"] != "no_inspection"
    ]

    return (
        intervention
        .groupby(
            [
                "containment_success_probability",
                "strategy",
                "allocation",
                "budget_fraction",
                "budget_buildings",
            ],
            as_index=False,
        )
        .agg(
            runs=("run", "count"),
            mean_affected_buildings=("affected_buildings", "mean"),
            mean_baseline_affected_buildings=(
                "baseline_affected_buildings",
                "mean",
            ),
            mean_absolute_reduction=(
                "absolute_impact_reduction",
                "mean",
            ),
            mean_relative_reduction=(
                "relative_impact_reduction",
                "mean",
            ),
            std_affected_buildings=("affected_buildings", "std"),
            horizon_truncation_fraction=("horizon_truncated", "mean"),
        )
    )


def build_best_policy_summary(overall):
    records = []

    for q in CONTAINMENT_PROBABILITIES:
        for allocation in ALLOCATIONS:
            for budget in INSPECTION_BUDGETS:
                subset = overall[
                    (overall["containment_success_probability"] == q)
                    & (overall["allocation"] == allocation)
                    & (overall["budget_fraction"] == budget)
                ].copy()

                subset = subset.sort_values(
                    [
                        "mean_relative_reduction",
                        "mean_absolute_reduction",
                    ],
                    ascending=[False, False],
                )

                require(
                    len(subset) == len(STRATEGIES),
                    "Unexpected strategy count in best-policy comparison.",
                )

                best = subset.iloc[0].to_dict()

                records.append({
                    "containment_success_probability": q,
                    "allocation": allocation,
                    "budget_fraction": budget,
                    "best_strategy": best["strategy"],
                    "mean_relative_reduction":
                        best["mean_relative_reduction"],
                    "mean_absolute_reduction":
                        best["mean_absolute_reduction"],
                    "mean_affected_buildings":
                        best["mean_affected_buildings"],
                })

    return pd.DataFrame(records)


# ============================================================
# 11. CHECK 70% REPRODUCIBILITY AGAINST PREVIOUS EXPERIMENT
# ============================================================

def validate_previous_q70_results(run_df):
    print("\n[7/9] Checking 70% results against previous experiment...")

    if not PREVIOUS_RUN_PATH.exists():
        print(
            "Previous run metrics not found. "
            "The q=0.70 reproduction check was skipped."
        )
        return {
            "performed": False,
            "matched": None,
            "reason": "Previous run metrics file not found.",
        }

    previous = pd.read_csv(PREVIOUS_RUN_PATH)

    current = run_df[
        run_df["containment_success_probability"] == 0.70
    ].copy()

    keys = [
        "scenario_id",
        "run",
        "policy_id",
    ]

    required_previous = keys + [
        "affected_buildings",
        "last_active_step",
        "extinction_step",
        "horizon_truncated",
    ]

    for column in required_previous:
        require(
            column in previous.columns,
            f"Previous output is missing column: {column}",
        )

    require(
        previous[keys].duplicated().sum() == 0,
        "Duplicate policy/run keys in previous experiment.",
    )

    require(
        current[keys].duplicated().sum() == 0,
        "Duplicate policy/run keys in current q=0.70 results.",
    )

    merged = current.merge(
        previous[required_previous],
        on=keys,
        how="outer",
        suffixes=("_current", "_previous"),
        indicator=True,
    )

    require(
        merged["_merge"].eq("both").all(),
        "The previous and current q=0.70 policy/run keys do not match.",
    )

    count_match = (
        merged["affected_buildings_current"]
        == merged["affected_buildings_previous"]
    )

    last_step_match = (
        merged["last_active_step_current"]
        == merged["last_active_step_previous"]
    )

    current_extinction = pd.to_numeric(
        merged["extinction_step_current"],
        errors="coerce",
    ).fillna(-1)

    previous_extinction = pd.to_numeric(
        merged["extinction_step_previous"],
        errors="coerce",
    ).fillna(-1)

    extinction_match = (
        current_extinction == previous_extinction
    )

    truncation_match = (
        merged["horizon_truncated_current"].astype(bool)
        == merged["horizon_truncated_previous"].astype(bool)
    )

    all_match = (
        count_match
        & last_step_match
        & extinction_match
        & truncation_match
    )

    mismatch_count = int((~all_match).sum())

    print("Compared policy/run records:", len(merged))
    print("Mismatched records:", mismatch_count)

    require(
        mismatch_count == 0,
        (
            "The q=0.70 sensitivity results do not exactly reproduce "
            "the previous experiment. Inspect the source outputs "
            "before interpreting sensitivity results."
        ),
    )

    print("70% reproducibility check: PASSED")

    return {
        "performed": True,
        "matched": True,
        "compared_records": int(len(merged)),
        "mismatched_records": mismatch_count,
        "previous_output": str(PREVIOUS_RUN_PATH),
    }


# ============================================================
# 12. SAVE OUTPUTS AND CONFIGURATION
# ============================================================

def save_outputs(
    run_df,
    scenario_summary,
    overall_summary,
    best_summary,
    policies,
    candidates,
    reproducibility,
):
    print("\n[8/9] Saving sensitivity outputs...")

    run_path = (
        OUTPUT_DIR
        / "containment_sensitivity_run_metrics.csv"
    )

    scenario_path = (
        OUTPUT_DIR
        / "containment_sensitivity_scenario_summary.csv"
    )

    overall_path = (
        OUTPUT_DIR
        / "containment_sensitivity_overall_summary.csv"
    )

    best_path = (
        OUTPUT_DIR
        / "containment_sensitivity_best_policy.csv"
    )

    policy_path = (
        OUTPUT_DIR
        / "containment_sensitivity_policy_selection.csv"
    )

    config_path = (
        OUTPUT_DIR
        / "containment_sensitivity_config.json"
    )

    run_df.to_csv(run_path, index=False)
    scenario_summary.to_csv(scenario_path, index=False)
    overall_summary.to_csv(overall_path, index=False)
    best_summary.to_csv(best_path, index=False)

    policy_records = []

    for policy in policies:
        selected = policy["selected_mask"]

        selected_rows = candidates.loc[
            selected,
            ["building_id", "_region_key"],
        ]

        regional_counts = (
            selected_rows["_region_key"]
            .value_counts()
            .to_dict()
        )

        policy_records.append({
            "policy_id": policy["policy_id"],
            "strategy": policy["strategy"],
            "allocation": policy["allocation"],
            "budget_fraction": policy["budget_fraction"],
            "budget_buildings": policy["budget_buildings"],
            "selected_buildings": int(selected.sum()),
            "selected_by_region": json.dumps(
                regional_counts,
                sort_keys=True,
            ),
        })

    pd.DataFrame(policy_records).to_csv(
        policy_path,
        index=False,
    )

    config = {
        "project": "SeismoTwin",
        "experiment": (
            "Containment success probability sensitivity "
            "for inspection-informed spatial disruption simulation"
        ),
        "graph": "building_graph_radius_50m",
        "building_count": EXPECTED_BUILDINGS,
        "undirected_edges": EXPECTED_UNDIRECTED_EDGES,
        "strategies": STRATEGIES,
        "allocations": ALLOCATIONS,
        "inspection_budgets": INSPECTION_BUDGETS,
        "seed_fractions": SEED_FRACTIONS,
        "transmission_probabilities": TRANSMISSION_PROBABILITIES,
        "containment_success_probabilities":
            CONTAINMENT_PROBABILITIES,
        "runs_per_scenario": RUNS_PER_SCENARIO,
        "scenario_count": (
            len(SEED_FRACTIONS)
            * len(TRANSMISSION_PROBABILITIES)
        ),
        "policy_count_including_baseline": len(policies),
        "expected_run_metric_rows": len(run_df),
        "maximum_propagation_steps": MAX_PROPAGATION_STEPS,
        "random_seed": RANDOM_SEED,
        "paired_randomness": {
            "same_initial_seeds_across_policies": True,
            "same_initial_seeds_across_containment_probabilities": True,
            "same_directed_edge_draws_across_policies": True,
            "same_directed_edge_draws_across_containment_probabilities": True,
            "same_node_containment_draws_across_policies": True,
            "same_node_containment_draws_across_containment_probabilities": True,
            "higher_containment_probabilities_use_nested_success_sets": True,
            "baseline_simulated_once_per_paired_run_and_reused": True,
        },
        "random_draw_method": {
            "seed_nodes": "One shared random seed set per scenario/run.",
            "edge_draws": (
                "One random value per directed edge, reused across "
                "all propagation steps, policies and containment probabilities."
            ),
            "containment_draws": (
                "One random value per building, reused across all "
                "policies and containment probabilities."
            ),
        },
        "intervention_model": {
            "inspection_timing": "Before simulated disruption.",
            "rule": (
                "A selected building that becomes affected is prevented "
                "from propagating if its shared node-level random draw "
                "is below the tested containment success probability."
            ),
            "important": (
                "A contained building remains affected. Containment "
                "only prevents onward propagation."
            ),
            "unselected_buildings": (
                "Continue the original propagation behaviour."
            ),
        },
        "q70_reproducibility_check": reproducibility,
        "important_limitations": [
            "Containment probabilities are hypothetical, not empirically calibrated.",
            "Transmission probabilities are illustrative.",
            "The graph represents nearby-building proximity, not verified infrastructure dependencies.",
            "This is not a validated earthquake damage propagation model.",
            "The edge-level random draw is reused across time steps; this preserves the previous experiment's transmission mechanism.",
            "The experiment does not establish real-world emergency-response benefits.",
            "The policies are fixed rankings; inspection observations do not update beliefs or adapt later decisions.",
            "VOI rankings use the upstream hypothetical nominal-class observation and utility model.",
            "Damage labels are not used to rank candidates or determine simulation outcomes.",
            "Twenty runs per scenario provide limited Monte Carlo precision.",
            "Regional allocation is proportional to dataset representation, not measured regional need.",
            "Common random numbers improve paired comparisons but do not validate the simulation assumptions.",
        ],
    }

    with open(
        config_path,
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(config, file, indent=4)

    print("Saved:", run_path.name)
    print("Saved:", scenario_path.name)
    print("Saved:", overall_path.name)
    print("Saved:", best_path.name)
    print("Saved:", policy_path.name)
    print("Saved:", config_path.name)


# ============================================================
# 13. FINAL REPORT
# ============================================================

def print_report(run_df, overall, best_summary, reproducibility):
    print("\n[9/9] Final containment sensitivity report")

    print("=" * 115)
    print("SEISMOTWIN: CONTAINMENT SUCCESS PROBABILITY SENSITIVITY")
    print("=" * 115)

    print("\nOVERALL POLICY COMPARISON")
    print(
        overall.sort_values(
            [
                "containment_success_probability",
                "budget_fraction",
                "mean_relative_reduction",
            ],
            ascending=[True, True, False],
        )
        .round(4)
        .to_string(index=False)
    )

    print("\nBEST POLICY BY CONTAINMENT PROBABILITY, ALLOCATION AND BUDGET")
    print(
        best_summary.sort_values(
            [
                "containment_success_probability",
                "allocation",
                "budget_fraction",
            ]
        )
        .round(4)
        .to_string(index=False)
    )

    print("\nBASELINE SUMMARY")

    baseline = (
        run_df[
            run_df["strategy"] == "no_inspection"
        ]
        .drop_duplicates(
            subset=[
                "scenario_id",
                "run",
            ]
        )
        .groupby(
            [
                "seed_fraction",
                "transmission_probability",
            ],
            as_index=False,
        )
        .agg(
            mean_affected_buildings=(
                "affected_buildings",
                "mean",
            ),
            std_affected_buildings=(
                "affected_buildings",
                "std",
            ),
            p90_affected_buildings=(
                "affected_buildings",
                lambda x: x.quantile(0.90),
            ),
            extinction_fraction=(
                "extinct_by_maximum_horizon",
                "mean",
            ),
        )
    )

    print(baseline.round(3).to_string(index=False))

    print("\nPROPAGATION HORIZON CHECK")

    horizon = (
        run_df.groupby(
            [
                "containment_success_probability",
                "strategy",
                "allocation",
                "budget_fraction",
            ],
            dropna=False,
        )["horizon_truncated"]
        .mean()
        .reset_index(name="truncation_fraction")
    )

    truncated = horizon[
        horizon["truncation_fraction"] > 0
    ]

    if len(truncated) == 0:
        print("All policy trajectories extinguished within the horizon.")
    else:
        print(
            "WARNING: Some trajectories remained active at the maximum horizon."
        )
        print(truncated.round(4).to_string(index=False))

    print("\n70% REPRODUCIBILITY CHECK")
    print(json.dumps(reproducibility, indent=4))

    print("\nInterpretation:")
    print(
        "- Each policy is compared with its paired no-inspection baseline."
    )
    print(
        "- The same random inputs are reused across policies and containment probabilities."
    )
    print(
        "- A contained building remains affected but cannot propagate further."
    )
    print(
        "- Results are conditional on hypothetical containment and transmission assumptions."
    )
    print(
        "- They are not evidence of real-world earthquake risk reduction."
    )

    print("\nOutput directory:")
    print(OUTPUT_DIR)


# ============================================================
# 14. MAIN
# ============================================================

def main():
    nodes, source, target = load_graph()

    indptr, adjacency = build_adjacency(
        len(nodes),
        source,
        target,
    )

    candidates = load_inspection_candidates(nodes)

    policies = build_policies(candidates)

    run_df = run_experiment(
        nodes,
        indptr,
        adjacency,
        policies,
    )

    scenario_summary = summarize_results(run_df)

    overall_summary = build_overall_summary(run_df)

    best_summary = build_best_policy_summary(
        overall_summary
    )

    reproducibility = validate_previous_q70_results(
        run_df
    )

    save_outputs(
        run_df,
        scenario_summary,
        overall_summary,
        best_summary,
        policies,
        candidates,
        reproducibility,
    )

    print_report(
        run_df,
        overall_summary,
        best_summary,
        reproducibility,
    )

    print(
        "\nCONTAINMENT SENSITIVITY ANALYSIS: PASSED"
    )


if __name__ == "__main__":
    main()