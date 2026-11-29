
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

OUTPUT_DIR = (
    ROOT / "experiments"
    / "inspection_informed_disruption"
)

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

EXPECTED_BUILDINGS = 30122
EXPECTED_UNDIRECTED_EDGES = 351434

SEED_FRACTIONS = [0.001, 0.005, 0.010]
TRANSMISSION_PROBABILITIES = [0.01, 0.03, 0.05]

RUNS_PER_SCENARIO = 20

INSPECTION_BUDGETS = [0.01, 0.05, 0.10]

CONTAINMENT_SUCCESS_PROBABILITY = 0.70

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
    """
    Validate that ranking values are integer permutations.

    Global:
        Must contain exactly 1..N across all buildings.

    Regional:
        Must contain exactly 1..N_region independently
        within each region.

    Regional ranks are NOT expected to be globally unique.
    """

    require(
        column in candidates.columns,
        f"Missing ranking column: {column}"
    )

    values = pd.to_numeric(
        candidates[column],
        errors="coerce"
    )

    require(
        values.notna().all(),
        f"Missing or non-numeric ranking values: {column}"
    )

    numeric_values = values.to_numpy(dtype=np.float64)

    require(
        np.isfinite(numeric_values).all(),
        f"Non-finite ranking values: {column}"
    )

    require(
        np.all(numeric_values == np.floor(numeric_values)),
        f"Non-integer ranking values: {column}"
    )

    candidates[column] = values.astype(np.int64)

    if scope == "global":

        expected = np.arange(
            1,
            len(candidates) + 1,
            dtype=np.int64
        )

        actual = np.sort(
            candidates[column].to_numpy()
        )

        require(
            np.array_equal(actual, expected),
            f"Global ranking is not a complete 1..N permutation: {column}"
        )

    elif scope == "region_stratified":

        for region, group in candidates.groupby(
            "_region_key",
            sort=False
        ):

            expected = np.arange(
                1,
                len(group) + 1,
                dtype=np.int64
            )

            actual = np.sort(
                group[column].to_numpy()
            )

            require(
                np.array_equal(actual, expected),
                (
                    f"Regional ranking is not a complete 1..N permutation "
                    f"within region '{region}': {column}"
                )
            )

    else:
        raise ValueError(f"Unknown ranking scope: {scope}")


# ============================================================
# 3. LOAD AND VALIDATE GRAPH
# ============================================================

def load_graph():

    print("\n[1/8] Loading and validating graph...")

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
            f"Missing node column: {column}"
        )

    for column in required_edge_columns:
        require(
            column in edges.columns,
            f"Missing edge column: {column}"
        )

    require(
        len(nodes) == EXPECTED_BUILDINGS,
        f"Unexpected building count: {len(nodes)}"
    )

    require(
        nodes["building_id"].notna().all(),
        "Missing building IDs."
    )

    require(
        nodes["building_id"].is_unique,
        "Duplicate building IDs."
    )

    require(
        nodes["node_index"].notna().all(),
        "Missing node indices."
    )

    require(
        nodes["node_index"].is_unique,
        "Duplicate node indices."
    )

    nodes = nodes.sort_values(
        "node_index"
    ).reset_index(drop=True)

    node_indices = nodes["node_index"].to_numpy(dtype=np.int64)

    require(
        np.array_equal(
            node_indices,
            np.arange(len(nodes), dtype=np.int64)
        ),
        "Node indices must be contiguous and 0-based."
    )

    source = edges["source_node"].to_numpy(dtype=np.int64)
    target = edges["target_node"].to_numpy(dtype=np.int64)

    require(
        np.all((source >= 0) & (source < len(nodes))),
        "Invalid source node."
    )

    require(
        np.all((target >= 0) & (target < len(nodes))),
        "Invalid target node."
    )

    require(
        np.all(source != target),
        "Self-loops detected."
    )

    # Canonical representation of undirected edges.
    canonical_pairs = np.column_stack([
        np.minimum(source, target),
        np.maximum(source, target),
    ])

    unique_pairs = np.unique(
        canonical_pairs,
        axis=0
    )

    # Do not silently remove duplicate edges.
    require(
        len(unique_pairs) == len(edges),
        "Duplicate undirected edges detected in graph input."
    )

    require(
        len(unique_pairs) == EXPECTED_UNDIRECTED_EDGES,
        (
            f"Unexpected undirected edge count: "
            f"{len(unique_pairs)}"
        )
    )

    source = unique_pairs[:, 0].astype(np.int64)
    target = unique_pairs[:, 1].astype(np.int64)

    regions = nodes["region"].astype(str).to_numpy()

    require(
        np.all(regions[source] == regions[target]),
        "Cross-region edges detected."
    )

    require(
        nodes["region"].notna().all(),
        "Missing graph region values."
    )

    print("Buildings:", len(nodes))
    print("Undirected edges:", len(source))
    print("Graph validation: PASSED")

    return nodes, source, target


# ============================================================
# 4. BUILD CSR ADJACENCY
# ============================================================

def build_adjacency(node_count, source, target):

    print("\n[2/8] Building adjacency...")

    directed_source = np.concatenate([
        source,
        target
    ])

    directed_target = np.concatenate([
        target,
        source
    ])

    order = np.argsort(
        directed_source,
        kind="stable"
    )

    directed_source = directed_source[order]
    adjacency = directed_target[order]

    degrees = np.bincount(
        directed_source,
        minlength=node_count
    )

    indptr = np.zeros(
        node_count + 1,
        dtype=np.int64
    )

    indptr[1:] = np.cumsum(degrees)

    require(
        indptr[-1] == len(adjacency),
        "CSR adjacency validation failed."
    )

    require(
        len(adjacency) == 2 * EXPECTED_UNDIRECTED_EDGES,
        "Unexpected directed adjacency size."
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

    print("\n[3/8] Loading inspection rankings...")

    require(
        INSPECTION_PATH.exists(),
        f"Missing inspection file: {INSPECTION_PATH}"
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
            f"Missing candidate column: {column}"
        )

    require(
        len(candidates) == len(nodes),
        "Inspection candidate count mismatch."
    )

    require(
        candidates["building_id"].notna().all(),
        "Missing candidate building IDs."
    )

    require(
        candidates["building_id"].is_unique,
        "Duplicate candidate building IDs."
    )

    require(
        candidates["region"].notna().all(),
        "Missing candidate region values."
    )

    candidates["node_index"] = pd.to_numeric(
        candidates["node_index"],
        errors="coerce"
    )

    require(
        candidates["node_index"].notna().all(),
        "Invalid candidate node indices."
    )

    require(
        np.all(
            candidates["node_index"].to_numpy()
            == np.floor(candidates["node_index"].to_numpy())
        ),
        "Candidate node indices must be integers."
    )

    candidates["node_index"] = candidates[
        "node_index"
    ].astype(np.int64)

    candidates = candidates.sort_values(
        "node_index"
    ).reset_index(drop=True)

    candidates["_region_key"] = (
        candidates["region"].map(normalize_region)
    )

    require(
        np.array_equal(
            candidates["node_index"].to_numpy(),
            np.arange(len(nodes), dtype=np.int64)
        ),
        "Candidate node indices do not align."
    )

    require(
        np.array_equal(
            candidates["building_id"].astype(str).to_numpy(),
            nodes["building_id"].astype(str).to_numpy()
        ),
        "Building IDs do not align with graph."
    )

    require(
        np.array_equal(
            candidates["_region_key"].to_numpy(),
            nodes["region"].map(normalize_region).to_numpy()
        ),
        "Region metadata does not align with graph."
    )

    # Validate every global and regional rank column.
    for strategy, allocations in RANK_COLUMNS.items():

        for allocation, column in allocations.items():

            validate_rank_column(
                candidates=candidates,
                column=column,
                scope=allocation,
            )

    candidates["spatial_degree"] = pd.to_numeric(
        candidates["spatial_degree"],
        errors="coerce"
    )

    require(
        candidates["spatial_degree"].notna().all(),
        "Invalid spatial degree values."
    )

    require(
        np.isfinite(
            candidates["spatial_degree"].to_numpy(dtype=float)
        ).all(),
        "Non-finite spatial degree values."
    )

    require(
        candidates["spatial_degree"].ge(0).all(),
        "Negative spatial degree."
    )

    print("Candidate count:", len(candidates))
    print("Strategies:", len(STRATEGIES))
    print("Global ranking columns validated:", len(STRATEGIES))
    print("Regional ranking columns validated:", len(STRATEGIES))
    print("Ranking validation: PASSED")

    return candidates


# ============================================================
# 6. ALLOCATE REGION-STRATIFIED BUDGET
# ============================================================

def calculate_region_quotas(candidates, budget_count):

    population = (
        candidates.groupby("_region_key", sort=True)
        .size()
        .to_dict()
    )

    total_population = sum(population.values())

    exact_quotas = {
        region: (
            count * budget_count / total_population
        )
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
            region
        )
    )

    for region in remainder_order[:remaining]:
        quotas[region] += 1

    require(
        sum(quotas.values()) == budget_count,
        "Regional quota allocation failed."
    )

    for region, quota in quotas.items():

        require(
            0 <= quota <= population[region],
            f"Invalid quota for region {region}."
        )

    return quotas


# ============================================================
# 7. CREATE SELECTION MASKS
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
        len(candidates)
    )

    rank_column = RANK_COLUMNS[
        strategy
    ][allocation]

    selected_indices = []

    if allocation == "global":

        selected = (
            candidates
            .sort_values(
                [rank_column, "building_id"],
                kind="stable"
            )
            .head(budget_count)
        )

        selected_indices = (
            selected["node_index"]
            .to_numpy(dtype=np.int64)
        )

    elif allocation == "region_stratified":

        quotas = calculate_region_quotas(
            candidates,
            budget_count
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
                    kind="stable"
                )
                .head(quota)
            )

            selected_indices.extend(
                selected["node_index"].to_numpy(dtype=np.int64)
            )

    else:
        raise ValueError(
            f"Unknown allocation: {allocation}"
        )

    selected_indices = np.asarray(
        selected_indices,
        dtype=np.int64
    )

    require(
        len(selected_indices) == budget_count,
        "Selected inspection count does not match budget."
    )

    require(
        len(np.unique(selected_indices)) == budget_count,
        "Duplicate selected inspection nodes."
    )

    require(
        np.all(
            (selected_indices >= 0)
            & (selected_indices < len(candidates))
        ),
        "Selected node index out of range."
    )

    mask = np.zeros(
        len(candidates),
        dtype=bool
    )

    mask[selected_indices] = True

    return mask, budget_count


# ============================================================
# 8. BUILD ALL POLICIES
# ============================================================

def build_policies(candidates):

    print("\n[4/8] Building inspection policies...")

    policies = []

    # No-inspection baseline.
    policies.append({
        "policy_id": "no_inspection",
        "strategy": "no_inspection",
        "allocation": "none",
        "budget_fraction": 0.0,
        "budget_buildings": 0,
        "selected_mask": np.zeros(
            len(candidates),
            dtype=bool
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
        "Unexpected number of policies."
    )

    print("Policies including baseline:", len(policies))
    print("Intervention policies:", len(policies) - 1)

    for policy in policies:

        require(
            policy["selected_mask"].sum()
            == policy["budget_buildings"],
            f"Selection count mismatch: {policy['policy_id']}"
        )

    print("Policy validation: PASSED")

    return policies


# ============================================================
# 9. SIMULATE ALL POLICIES WITH PAIRED RANDOMNESS
# ============================================================

def simulate_paired_run(
    indptr,
    adjacency,
    node_count,
    seed_count,
    transmission_probability,
    policies,
    rng,
):

    # --------------------------------------------------------
    # Common random numbers
    # --------------------------------------------------------

    # Every policy receives exactly the same initial seeds.
    seed_nodes = rng.choice(
        node_count,
        size=seed_count,
        replace=False
    )

    # Every directed edge receives one random transmission draw.
    # This draw is reused across all policies in this paired run.
    edge_uniform = rng.random(
        len(adjacency)
    )

    # Every building receives one hypothetical containment draw.
    # The draw is shared across policies whenever that building
    # is selected by the policy.
    containment_uniform = rng.random(
        node_count
    )

    # --------------------------------------------------------
    # Initialize policy-specific states
    # --------------------------------------------------------

    states = []

    for policy in policies:

        affected = np.zeros(
            node_count,
            dtype=bool
        )

        affected[seed_nodes] = True

        selected_mask = policy["selected_mask"]

        containment_succeeds = (
            selected_mask
            & (
                containment_uniform
                < CONTAINMENT_SUCCESS_PROBABILITY
            )
        )

        # A successfully contained building is still affected.
        # It simply cannot transmit disruption to its neighbors.
        frontier = seed_nodes[
            ~containment_succeeds[seed_nodes]
        ]

        states.append({
            "affected": affected,
            "frontier": frontier,
            "containment_succeeds": containment_succeeds,
            "last_active_step": 0,
            "extinction_step": (
                0 if len(frontier) == 0 else None
            ),
        })

    # --------------------------------------------------------
    # Synchronous propagation
    # --------------------------------------------------------

    for step in range(1, MAX_PROPAGATION_STEPS + 1):

        any_active = False

        for state in states:

            frontier = state["frontier"]

            if len(frontier) == 0:
                continue

            any_active = True

            starts = indptr[frontier]
            ends = indptr[frontier + 1]

            lengths = ends - starts

            valid = lengths > 0

            if not valid.any():

                state["frontier"] = np.empty(
                    0,
                    dtype=np.int64
                )

                state["extinction_step"] = step

                continue

            starts = starts[valid]
            lengths = lengths[valid]

            # Obtain all outgoing directed-edge positions
            # for the current frontier.
            edge_positions = np.concatenate([
                np.arange(
                    start,
                    start + length,
                    dtype=np.int64
                )
                for start, length in zip(starts, lengths)
            ])

            neighbors = adjacency[edge_positions]

            affected = state["affected"]

            # Only buildings not already affected can become
            # newly affected.
            eligible = ~affected[neighbors]

            if not eligible.any():

                state["frontier"] = np.empty(
                    0,
                    dtype=np.int64
                )

                state["extinction_step"] = step

                continue

            eligible_positions = edge_positions[eligible]
            eligible_neighbors = neighbors[eligible]

            # Independent directed-edge transmission outcomes.
            successful = (
                edge_uniform[eligible_positions]
                < transmission_probability
            )

            if not successful.any():

                state["frontier"] = np.empty(
                    0,
                    dtype=np.int64
                )

                state["extinction_step"] = step

                continue

            newly_affected = np.unique(
                eligible_neighbors[successful]
            )

            if len(newly_affected) == 0:

                state["frontier"] = np.empty(
                    0,
                    dtype=np.int64
                )

                state["extinction_step"] = step

                continue

            affected[newly_affected] = True

            state["last_active_step"] = step

            # Containment does not undo the impact on the
            # selected building. It only prevents further spread.
            next_frontier = newly_affected[
                ~state["containment_succeeds"][newly_affected]
            ]

            state["frontier"] = next_frontier

            if len(next_frontier) == 0:
                state["extinction_step"] = step

        if not any_active:
            break

    # --------------------------------------------------------
    # Collect paired results
    # --------------------------------------------------------

    results = []

    for policy, state in zip(policies, states):

        affected_count = int(
            state["affected"].sum()
        )

        extinct = len(state["frontier"]) == 0

        results.append({
            "policy_id": policy["policy_id"],
            "strategy": policy["strategy"],
            "allocation": policy["allocation"],
            "budget_fraction": policy["budget_fraction"],
            "budget_buildings": policy["budget_buildings"],
            "affected_buildings": affected_count,
            "affected_fraction": affected_count / node_count,
            "last_active_step": state["last_active_step"],
            "extinction_step": state["extinction_step"],
            "extinct_by_maximum_horizon": extinct,
            "horizon_truncated": not extinct,
        })

    return results


# ============================================================
# 10. RUN ALL SCENARIOS
# ============================================================

def run_experiment(
    nodes,
    indptr,
    adjacency,
    policies,
):

    print("\n[5/8] Running paired inspection comparison...")

    node_count = len(nodes)

    records = []

    scenario_number = 0

    total_scenarios = (
        len(SEED_FRACTIONS)
        * len(TRANSMISSION_PROBABILITIES)
    )

    for seed_fraction in SEED_FRACTIONS:

        seed_count = max(
            1,
            int(math.ceil(node_count * seed_fraction))
        )

        for probability in TRANSMISSION_PROBABILITIES:

            scenario_number += 1

            scenario_id = (
                f"seed_{seed_fraction:.3f}"
                f"_transmission_{probability:.2f}"
            )

            print(
                f"\nScenario {scenario_number}/{total_scenarios}: "
                f"{scenario_id}"
            )

            for run_number in range(
                1,
                RUNS_PER_SCENARIO + 1
            ):

                # Deterministic independent random stream per run.
                rng = np.random.default_rng(
                    RANDOM_SEED
                    + scenario_number * 100000
                    + run_number
                )

                run_results = simulate_paired_run(
                    indptr=indptr,
                    adjacency=adjacency,
                    node_count=node_count,
                    seed_count=seed_count,
                    transmission_probability=probability,
                    policies=policies,
                    rng=rng,
                )

                baseline = next(
                    result
                    for result in run_results
                    if result["strategy"] == "no_inspection"
                )

                baseline_count = baseline["affected_buildings"]

                for result in run_results:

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
                        "transmission_probability": probability,
                        "run": run_number,
                        "initial_seed_count": seed_count,
                        "containment_success_probability":
                            CONTAINMENT_SUCCESS_PROBABILITY,
                        **result,
                        "baseline_affected_buildings":
                            baseline_count,
                        "absolute_impact_reduction":
                            reduction,
                        "relative_impact_reduction":
                            reduction_fraction,
                    })

            print(
                "Completed paired runs:",
                RUNS_PER_SCENARIO
            )

    run_df = pd.DataFrame(records)

    expected_rows = (
        total_scenarios
        * RUNS_PER_SCENARIO
        * len(policies)
    )

    require(
        len(run_df) == expected_rows,
        (
            f"Unexpected run record count: {len(run_df)}; "
            f"expected {expected_rows}"
        )
    )

    print("\nTotal paired simulation records:", len(run_df))

    return run_df


# ============================================================
# 11. SUMMARIZE RESULTS
# ============================================================

def summarize_results(run_df):

    print("\n[6/8] Summarizing experiment results...")

    group_columns = [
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
            mean_affected_buildings=(
                "affected_buildings", "mean"
            ),
            std_affected_buildings=(
                "affected_buildings", "std"
            ),
            median_affected_buildings=(
                "affected_buildings", "median"
            ),
            p90_affected_buildings=(
                "affected_buildings",
                lambda x: x.quantile(0.90)
            ),
            mean_baseline_affected_buildings=(
                "baseline_affected_buildings", "mean"
            ),
            mean_absolute_impact_reduction=(
                "absolute_impact_reduction", "mean"
            ),
            mean_relative_impact_reduction=(
                "relative_impact_reduction", "mean"
            ),
            mean_last_active_step=(
                "last_active_step", "mean"
            ),
            extinction_fraction=(
                "extinct_by_maximum_horizon", "mean"
            ),
            horizon_truncation_fraction=(
                "horizon_truncated", "mean"
            ),
        )
        .reset_index()
    )

    require(
        summary["runs"].eq(RUNS_PER_SCENARIO).all(),
        "Unexpected number of runs in summary."
    )

    # --------------------------------------------------------
    # Validate common paired baseline
    # --------------------------------------------------------

    baseline_check = (
        run_df.groupby(
            ["scenario_id", "run"]
        )["baseline_affected_buildings"]
        .nunique()
    )

    require(
        baseline_check.eq(1).all(),
        "Paired baseline mismatch detected."
    )

    # Exactly one no-inspection record per scenario/run.
    baseline_records = run_df[
        run_df["strategy"] == "no_inspection"
    ]

    require(
        len(baseline_records)
        == (
            len(SEED_FRACTIONS)
            * len(TRANSMISSION_PROBABILITIES)
            * RUNS_PER_SCENARIO
        ),
        "Unexpected baseline record count."
    )

    require(
        run_df["absolute_impact_reduction"].notna().all(),
        "Missing impact reduction values."
    )

    require(
        run_df["relative_impact_reduction"].notna().all(),
        "Missing relative impact reduction values."
    )

    print("Paired baseline validation: PASSED")
    print("Summary validation: PASSED")

    return summary


# ============================================================
# 12. SAVE OUTPUTS
# ============================================================

def save_outputs(run_df, summary, policies, candidates):

    print("\n[7/8] Saving experiment outputs...")

    run_path = (
        OUTPUT_DIR
        / "inspection_informed_run_metrics.csv"
    )

    summary_path = (
        OUTPUT_DIR
        / "inspection_informed_scenario_summary.csv"
    )

    policy_path = (
        OUTPUT_DIR
        / "inspection_policy_selection_summary.csv"
    )

    run_df.to_csv(
        run_path,
        index=False
    )

    summary.to_csv(
        summary_path,
        index=False
    )

    # --------------------------------------------------------
    # Save policy selection details
    # --------------------------------------------------------

    policy_records = []

    for policy in policies:

        selected = policy["selected_mask"]

        selected_rows = candidates.loc[
            selected,
            ["building_id", "_region_key"]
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
                sort_keys=True
            ),
        })

    pd.DataFrame(policy_records).to_csv(
        policy_path,
        index=False
    )

    # --------------------------------------------------------
    # Save experiment configuration and assumptions
    # --------------------------------------------------------

    config = {
        "project": "SeismoTwin",
        "experiment": (
            "Inspection-informed hypothetical spatial disruption "
            "containment comparison"
        ),
        "graph": "building_graph_radius_50m",
        "building_count": EXPECTED_BUILDINGS,
        "undirected_edges": EXPECTED_UNDIRECTED_EDGES,
        "strategies": STRATEGIES,
        "voi_reliability": VOI_RELIABILITY,
        "allocations": ALLOCATIONS,
        "inspection_budgets": INSPECTION_BUDGETS,
        "seed_fractions": SEED_FRACTIONS,
        "transmission_probabilities":
            TRANSMISSION_PROBABILITIES,
        "runs_per_scenario": RUNS_PER_SCENARIO,
        "maximum_propagation_steps":
            MAX_PROPAGATION_STEPS,
        "containment_success_probability":
            CONTAINMENT_SUCCESS_PROBABILITY,
        "random_seed": RANDOM_SEED,
        "paired_randomness": {
            "same_initial_seeds_across_policies": True,
            "same_directed_edge_random_draws_across_policies": True,
            "same_node_containment_draws_across_policies": True,
            "random_draws_reused_within_each_paired_run": True,
        },
        "intervention_model": {
            "inspection_timing": "Before simulated disruption",
            "rule": (
                "If a selected building becomes affected and its "
                "pre-generated containment draw succeeds, it remains "
                "affected but does not propagate disruption to "
                "its neighbors."
            ),
            "containment_success_probability":
                CONTAINMENT_SUCCESS_PROBABILITY,
            "unselected_buildings": (
                "Continue ordinary independent directed-edge transmission."
            ),
            "selected_seed_buildings": (
                "May be contained at the initial seed stage under "
                "the same containment rule."
            ),
        },
        "ranking_interpretation": {
            "random": "Random ranking generated in the upstream VOI experiment.",
            "highest_uncertainty": "Prediction uncertainty ranking.",
            "highest_spatial_degree": "Nearby-building connectivity ranking.",
            "uncertainty_x_connectivity": (
                "Uncertainty multiplied by normalized spatial connectivity."
            ),
            "voi_unweighted_q75": (
                "Unweighted expected value of sample information ranking "
                "under hypothetical q75 observation reliability."
            ),
            "voi_spatial_weighted_q75": (
                "Spatially weighted expected value of sample information "
                "ranking under hypothetical q75 observation reliability."
            ),
        },
        "important_limitations": [
            "Containment effectiveness is hypothetical.",
            "No real inspection or containment outcome data are available.",
            "Inspection does not prevent the selected building itself from being affected.",
            "The graph represents nearby-building proximity, not verified infrastructure dependencies.",
            "Transmission probabilities are illustrative and not empirically calibrated.",
            "The simulation is not a validated earthquake damage propagation model.",
            "The experiment does not establish real-world emergency-response benefits.",
            "VOI scores are based on a hypothetical nominal-class observation and utility model.",
            "This experiment evaluates fixed ranking policies; it does not implement adaptive post-inspection decisions.",
            "Damage labels are not used as ordinal severity values.",
            "Damage labels are not used to rank candidates or determine simulation outcomes.",
            "Twenty runs per scenario provide limited Monte Carlo precision.",
            "The results are conditional on the graph, policy, and intervention assumptions.",
            "Common random numbers improve paired comparison but do not validate the simulation assumptions.",
            "A regional allocation is proportional to dataset representation, not measured real-world regional need.",
        ],
    }

    config_path = (
        OUTPUT_DIR / "inspection_informed_config.json"
    )

    with open(
        config_path,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(config, file, indent=4)

    print("Saved:", run_path.name)
    print("Saved:", summary_path.name)
    print("Saved:", policy_path.name)
    print("Saved:", config_path.name)


# ============================================================
# 13. FINAL REPORT
# ============================================================

def print_report(run_df, summary):

    print("\n[8/8] Final inspection-informed simulation report")

    print("=" * 115)

    print(
        "SEISMOTWIN: INSPECTION-INFORMED DISRUPTION COMPARISON"
    )

    print("=" * 115)

    # --------------------------------------------------------
    # Overall policy comparison
    # --------------------------------------------------------

    overall = (
        run_df[
            run_df["strategy"] != "no_inspection"
        ]
        .groupby(
            [
                "strategy",
                "allocation",
                "budget_fraction",
            ],
            as_index=False
        )
        .agg(
            mean_affected_buildings=(
                "affected_buildings", "mean"
            ),
            mean_baseline_affected=(
                "baseline_affected_buildings", "mean"
            ),
            mean_absolute_reduction=(
                "absolute_impact_reduction", "mean"
            ),
            mean_relative_reduction=(
                "relative_impact_reduction", "mean"
            ),
            horizon_truncation_fraction=(
                "horizon_truncated", "mean"
            ),
        )
    )

    print("\nOVERALL POLICY COMPARISON")

    print(
        overall.sort_values(
            [
                "budget_fraction",
                "mean_relative_reduction"
            ],
            ascending=[True, False]
        )
        .round(4)
        .to_string(index=False)
    )

    # --------------------------------------------------------
    # Baseline summary
    # --------------------------------------------------------

    print("\nBASELINE SUMMARY")

    baseline = (
        run_df[
            run_df["strategy"] == "no_inspection"
        ]
        .groupby(
            [
                "seed_fraction",
                "transmission_probability",
            ],
            as_index=False
        )
        .agg(
            mean_affected_buildings=(
                "affected_buildings", "mean"
            ),
            std_affected_buildings=(
                "affected_buildings", "std"
            ),
            p90_affected_buildings=(
                "affected_buildings",
                lambda x: x.quantile(0.90)
            ),
            extinction_fraction=(
                "extinct_by_maximum_horizon", "mean"
            ),
        )
    )

    print(
        baseline.round(3).to_string(index=False)
    )

    # --------------------------------------------------------
    # Horizon check
    # --------------------------------------------------------

    print("\nPROPAGATION HORIZON CHECK")

    horizon = (
        run_df.groupby(
            ["strategy", "allocation", "budget_fraction"],
            dropna=False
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
        print(
            truncated.round(4).to_string(index=False)
        )

    print("\nInterpretation:")
    print(
        "- Impact reduction is relative to the paired no-inspection run."
    )
    print(
        "- Negative reduction means the policy produced more affected buildings."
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

    summary = summarize_results(run_df)

    save_outputs(
        run_df,
        summary,
        policies,
        candidates,
    )

    print_report(
        run_df,
        summary,
    )

    print(
        "\nINSPECTION-INFORMED DISRUPTION COMPARISON: PASSED"
    )


if __name__ == "__main__":
    main()
