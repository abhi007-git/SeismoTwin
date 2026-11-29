from pathlib import Path
import json
import math

import numpy as np
import pandas as pd


# ============================================================
# 1. CONFIGURATION
# ============================================================

ROOT = Path(__file__).resolve().parents[2]

NODE_PATH = ROOT / "data" / "processed" / "building_graph_nodes_50m.parquet"
EDGE_PATH = ROOT / "data" / "processed" / "building_graph_edges_50m.parquet"
INSPECTION_PATH = ROOT / "experiments" / "inspection_voi" / "inspection_voi_candidate_scores.csv"
PREVIOUS_PATH = ROOT / "experiments" / "containment_sensitivity" / "containment_sensitivity_run_metrics.csv"

OUTPUT_DIR = ROOT / "experiments" / "repeated_transmission_sensitivity"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

EXPECTED_BUILDINGS = 30122
EXPECTED_UNDIRECTED_EDGES = 351434

SEED_FRACTIONS = [0.001, 0.005, 0.010]
TRANSMISSION_PROBABILITIES = [0.01, 0.03, 0.05]
RUNS_PER_SCENARIO = 20
INSPECTION_BUDGETS = [0.01, 0.05, 0.10]
CONTAINMENT_PROBABILITIES = [0.30, 0.50, 0.70, 0.90]
INFECTIOUS_DURATIONS = [1, 2, 4]

RANDOM_SEED = 20261129
MAX_PROPAGATION_STEPS = 256

STRATEGIES = [
    "random",
    "highest_uncertainty",
    "highest_spatial_degree",
    "uncertainty_x_connectivity",
    "voi_unweighted_q75",
    "voi_spatial_weighted_q75",
]
ALLOCATIONS = ["global", "region_stratified"]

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
    require(column in candidates.columns, f"Missing ranking column: {column}")

    values = pd.to_numeric(candidates[column], errors="coerce")
    require(values.notna().all(), f"Missing/non-numeric ranks: {column}")

    arr = values.to_numpy(dtype=np.float64)
    require(np.isfinite(arr).all(), f"Non-finite ranks: {column}")
    require(np.all(arr == np.floor(arr)), f"Non-integer ranks: {column}")

    candidates[column] = values.astype(np.int64)

    if scope == "global":
        expected = np.arange(1, len(candidates) + 1, dtype=np.int64)

        require(
            np.array_equal(np.sort(candidates[column].to_numpy()), expected),
            f"Global ranks are not a 1..N permutation: {column}",
        )

    elif scope == "region_stratified":
        for region, group in candidates.groupby("_region_key", sort=False):
            expected = np.arange(1, len(group) + 1, dtype=np.int64)

            require(
                np.array_equal(np.sort(group[column].to_numpy()), expected),
                f"Regional ranks are not a 1..N permutation for {region}: {column}",
            )

    else:
        raise ValueError(f"Unknown ranking scope: {scope}")


# ============================================================
# 3. LOAD AND VALIDATE GRAPH
# ============================================================

def load_graph():
    print("\n[1/10] Loading and validating 50 m graph...")

    require(NODE_PATH.exists(), f"Missing file: {NODE_PATH}")
    require(EDGE_PATH.exists(), f"Missing file: {EDGE_PATH}")

    nodes = pd.read_parquet(NODE_PATH)
    edges = pd.read_parquet(EDGE_PATH)

    for col in ["building_id", "region", "node_index"]:
        require(col in nodes.columns, f"Missing node column: {col}")

    for col in ["source_node", "target_node"]:
        require(col in edges.columns, f"Missing edge column: {col}")

    require(len(nodes) == EXPECTED_BUILDINGS, f"Unexpected node count: {len(nodes)}")
    require(nodes["building_id"].notna().all(), "Missing building IDs.")
    require(nodes["building_id"].is_unique, "Duplicate building IDs.")
    require(nodes["region"].notna().all(), "Missing regions.")
    require(nodes["node_index"].notna().all(), "Missing node indices.")

    nodes["node_index"] = pd.to_numeric(nodes["node_index"], errors="coerce")
    require(nodes["node_index"].notna().all(), "Invalid node indices.")

    idx = nodes["node_index"].to_numpy(dtype=np.float64)
    require(np.all(idx == np.floor(idx)), "Node indices must be integers.")

    nodes["node_index"] = nodes["node_index"].astype(np.int64)
    nodes = nodes.sort_values("node_index").reset_index(drop=True)

    expected_idx = np.arange(len(nodes), dtype=np.int64)

    require(
        np.array_equal(nodes["node_index"].to_numpy(), expected_idx),
        "Node indices must be contiguous and 0-based.",
    )

    source = pd.to_numeric(edges["source_node"], errors="coerce")
    target = pd.to_numeric(edges["target_node"], errors="coerce")

    require(source.notna().all() and target.notna().all(), "Invalid edge indices.")

    source = source.to_numpy(dtype=np.int64)
    target = target.to_numpy(dtype=np.int64)

    require(np.all((source >= 0) & (source < len(nodes))), "Invalid source node.")
    require(np.all((target >= 0) & (target < len(nodes))), "Invalid target node.")
    require(np.all(source != target), "Self-loops detected.")

    pairs = np.column_stack([
        np.minimum(source, target),
        np.maximum(source, target),
    ])

    unique_pairs = np.unique(pairs, axis=0)

    require(
        len(unique_pairs) == len(edges),
        "Duplicate undirected edges detected.",
    )

    require(
        len(unique_pairs) == EXPECTED_UNDIRECTED_EDGES,
        f"Unexpected edge count: {len(unique_pairs)}",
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
    print("\n[2/10] Building adjacency...")

    directed_source = np.concatenate([source, target])
    directed_target = np.concatenate([target, source])

    order = np.argsort(directed_source, kind="stable")

    directed_source = directed_source[order]
    adjacency = directed_target[order]

    degrees = np.bincount(directed_source, minlength=node_count)

    indptr = np.zeros(node_count + 1, dtype=np.int64)
    indptr[1:] = np.cumsum(degrees)

    require(indptr[-1] == len(adjacency), "CSR adjacency validation failed.")

    require(
        len(adjacency) == 2 * EXPECTED_UNDIRECTED_EDGES,
        "Unexpected directed adjacency count.",
    )

    print("Directed adjacency entries:", len(adjacency))
    print("Mean degree:", round(float(degrees.mean()), 3))
    print("Maximum degree:", int(degrees.max()))
    print("Isolated nodes:", int((degrees == 0).sum()))

    return indptr, adjacency


# ============================================================
# 5. LOAD INSPECTION RANKINGS
# ============================================================

def load_candidates(nodes):
    print("\n[3/10] Loading inspection rankings...")

    require(INSPECTION_PATH.exists(), f"Missing file: {INSPECTION_PATH}")

    candidates = pd.read_csv(INSPECTION_PATH)

    for col in ["building_id", "region", "node_index", "spatial_degree"]:
        require(col in candidates.columns, f"Missing candidate column: {col}")

    require(len(candidates) == len(nodes), "Candidate count mismatch.")
    require(candidates["building_id"].notna().all(), "Missing candidate IDs.")
    require(candidates["building_id"].is_unique, "Duplicate candidate IDs.")
    require(candidates["region"].notna().all(), "Missing candidate regions.")

    candidates["node_index"] = pd.to_numeric(
        candidates["node_index"], errors="coerce"
    )

    require(candidates["node_index"].notna().all(), "Invalid candidate node indices.")

    idx = candidates["node_index"].to_numpy(dtype=np.float64)

    require(
        np.all(idx == np.floor(idx)),
        "Candidate node indices must be integers.",
    )

    candidates["node_index"] = candidates["node_index"].astype(np.int64)

    candidates = candidates.sort_values("node_index").reset_index(drop=True)
    candidates["_region_key"] = candidates["region"].map(normalize_region)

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

    for strategy, allocation_columns in RANK_COLUMNS.items():
        for allocation, column in allocation_columns.items():
            validate_rank_column(candidates, column, allocation)

    candidates["spatial_degree"] = pd.to_numeric(
        candidates["spatial_degree"], errors="coerce"
    )

    require(candidates["spatial_degree"].notna().all(), "Invalid spatial degree.")

    degree = candidates["spatial_degree"].to_numpy(dtype=np.float64)

    require(
        np.isfinite(degree).all() and np.all(degree >= 0),
        "Spatial degree must be finite and nonnegative.",
    )

    print("Candidate count:", len(candidates))
    print("Strategies:", len(STRATEGIES))
    print("Global ranking columns validated:", len(STRATEGIES))
    print("Regional ranking columns validated:", len(STRATEGIES))
    print("Ranking validation: PASSED")

    return candidates


# ============================================================
# 6. REGION QUOTAS AND POLICIES
# ============================================================

def calculate_region_quotas(candidates, budget_count):
    population = candidates.groupby("_region_key", sort=True).size().to_dict()

    total = sum(population.values())

    exact = {
        region: count * budget_count / total
        for region, count in population.items()
    }

    quotas = {
        region: int(math.floor(value))
        for region, value in exact.items()
    }

    remaining = budget_count - sum(quotas.values())

    order = sorted(
        population,
        key=lambda region: (-(exact[region] - quotas[region]), region),
    )

    for region in order[:remaining]:
        quotas[region] += 1

    require(sum(quotas.values()) == budget_count, "Regional quota sum mismatch.")

    for region, quota in quotas.items():
        require(
            0 <= quota <= population[region],
            f"Invalid quota for {region}.",
        )

    return quotas


def build_selection_mask(candidates, strategy, allocation, budget_fraction):
    budget_count = min(
        int(math.ceil(len(candidates) * budget_fraction)),
        len(candidates),
    )

    rank_col = RANK_COLUMNS[strategy][allocation]
    selected_indices = []

    if allocation == "global":
        selected = candidates.sort_values(
            [rank_col, "building_id"],
            kind="stable",
        ).head(budget_count)

        selected_indices = selected["node_index"].to_numpy(dtype=np.int64)

    elif allocation == "region_stratified":
        quotas = calculate_region_quotas(candidates, budget_count)

        for region, quota in quotas.items():
            if quota == 0:
                continue

            regional = candidates[candidates["_region_key"] == region]

            selected = regional.sort_values(
                [rank_col, "building_id"],
                kind="stable",
            ).head(quota)

            selected_indices.extend(
                selected["node_index"].to_numpy(dtype=np.int64)
            )

    else:
        raise ValueError(f"Unknown allocation: {allocation}")

    selected_indices = np.asarray(selected_indices, dtype=np.int64)

    require(len(selected_indices) == budget_count, "Selection count mismatch.")

    require(
        len(np.unique(selected_indices)) == budget_count,
        "Duplicate selections.",
    )

    mask = np.zeros(len(candidates), dtype=bool)
    mask[selected_indices] = True

    return mask, budget_count


def build_policies(candidates):
    print("\n[4/10] Building policies...")

    policies = [{
        "policy_id": "no_inspection",
        "strategy": "no_inspection",
        "allocation": "none",
        "budget_fraction": 0.0,
        "budget_buildings": 0,
        "selected_mask": np.zeros(len(candidates), dtype=bool),
    }]

    for strategy in STRATEGIES:
        for allocation in ALLOCATIONS:
            for budget in INSPECTION_BUDGETS:
                mask, count = build_selection_mask(
                    candidates,
                    strategy,
                    allocation,
                    budget,
                )

                policies.append({
                    "policy_id": (
                        f"{strategy}__{allocation}__budget_{budget:.2f}"
                    ),
                    "strategy": strategy,
                    "allocation": allocation,
                    "budget_fraction": budget,
                    "budget_buildings": count,
                    "selected_mask": mask,
                })

    expected = (
        1
        + len(STRATEGIES)
        * len(ALLOCATIONS)
        * len(INSPECTION_BUDGETS)
    )

    require(len(policies) == expected, "Unexpected policy count.")

    for policy in policies:
        require(
            int(policy["selected_mask"].sum()) == policy["budget_buildings"],
            f"Policy selection mismatch: {policy['policy_id']}",
        )

    print("Policies including baseline:", len(policies))
    print("Intervention policies:", len(policies) - 1)
    print("Policy validation: PASSED")

    return policies
    # ============================================================
# 7. REPEATED-TRANSMISSION SIMULATOR
# ============================================================

def simulate_one_policy(
    indptr,
    adjacency,
    node_count,
    seed_nodes,
    edge_uniform_by_age,
    containment_uniform,
    transmission_probability,
    containment_probability,
    policy,
    infectious_duration,
):
    """
    Discrete-time synchronous propagation.

    Each infected, uncontained node receives `infectious_duration`
    transmission opportunities. A failed directed-edge attempt can be
    retried at the next infectious age.

    A successful infection is counted immediately, but the newly
    infected node starts transmitting in the next step.

    A selected building is contained once it becomes affected if its
    shared node-level random draw is below q. It remains affected but
    never transmits.
    """

    affected = np.zeros(node_count, dtype=bool)
    affected[seed_nodes] = True

    contained = (
        policy["selected_mask"]
        & (containment_uniform < containment_probability)
    )

    initial_active = seed_nodes[~contained[seed_nodes]]

    cohorts = []

    if len(initial_active):
        cohorts.append((initial_active, 0))

    last_active_step = 0
    extinction_step = 0 if not cohorts else None

    for step in range(1, MAX_PROPAGATION_STEPS + 1):

        if not cohorts:
            break

        # All cohorts attempt against the same pre-step affected state.
        # This prevents within-step source-order bias.
        successful_target_parts = []
        next_cohorts = []

        for cohort_nodes, age in cohorts:

            if age >= infectious_duration:
                continue

            starts = indptr[cohort_nodes]
            ends = indptr[cohort_nodes + 1]
            lengths = ends - starts

            valid = lengths > 0

            if valid.any():

                edge_positions = np.concatenate([
                    np.arange(
                        start,
                        start + length,
                        dtype=np.int64,
                    )
                    for start, length in zip(
                        starts[valid],
                        lengths[valid],
                    )
                ])

                neighbors = adjacency[edge_positions]

                eligible = ~affected[neighbors]

                if eligible.any():

                    eligible_positions = edge_positions[eligible]
                    eligible_neighbors = neighbors[eligible]

                    success = (
                        edge_uniform_by_age[age][eligible_positions]
                        < transmission_probability
                    )

                    if success.any():
                        successful_target_parts.append(
                            eligible_neighbors[success]
                        )

            # Existing infected nodes receive another attempt if duration remains.
            if age + 1 < infectious_duration:
                next_cohorts.append((cohort_nodes, age + 1))

        if successful_target_parts:

            newly_affected = np.unique(
                np.concatenate(successful_target_parts)
            )

            # The eligibility mask was evaluated before any new infections
            # from this time step were committed.
            affected[newly_affected] = True

            last_active_step = step

            newly_infected_uncontained = newly_affected[
                ~contained[newly_affected]
            ]

            if len(newly_infected_uncontained):
                next_cohorts.append(
                    (newly_infected_uncontained, 0)
                )

        cohorts = next_cohorts

        if not cohorts:
            extinction_step = step
            break

    horizon_truncated = bool(cohorts)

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
        "extinct_by_maximum_horizon": not horizon_truncated,
        "horizon_truncated": horizon_truncated,
    }


# ============================================================
# 8. RUN PAIRED EXPERIMENT
# ============================================================

def run_experiment(nodes, indptr, adjacency, policies):
    print("\n[5/10] Running repeated-transmission sensitivity experiment...")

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

                rng = np.random.default_rng(
                    RANDOM_SEED
                    + scenario_number * 100000
                    + run_number
                )

                # Preserve the original sensitivity experiment's RNG sequence:
                # seed set, first-age edge draws, then containment draws.
                seed_nodes = rng.choice(
                    node_count,
                    size=seed_count,
                    replace=False,
                )

                first_age_draws = rng.random(len(adjacency))

                containment_uniform = rng.random(node_count)

                # Additional age-specific draws are generated only after
                # the original D=1 random inputs, preserving exact D=1
                # reproduction.
                extra_age_draws = [
                    rng.random(len(adjacency))
                    for _ in range(max(INFECTIOUS_DURATIONS) - 1)
                ]

                all_age_draws = [
                    first_age_draws
                ] + extra_age_draws

                for duration in INFECTIOUS_DURATIONS:

                    edge_draws = all_age_draws[:duration]

                    baseline_result = simulate_one_policy(
                        indptr,
                        adjacency,
                        node_count,
                        seed_nodes,
                        edge_draws,
                        containment_uniform,
                        transmission_probability,
                        0.0,
                        baseline_policy,
                        duration,
                    )

                    baseline_count = baseline_result["affected_buildings"]

                    for q in CONTAINMENT_PROBABILITIES:

                        # One baseline record per q keeps the output structure
                        # directly comparable with the prior sensitivity CSV.
                        records.append({
                            "scenario_id": scenario_id,
                            "seed_fraction": seed_fraction,
                            "transmission_probability": transmission_probability,
                            "run": run_number,
                            "initial_seed_count": seed_count,
                            "infectious_duration": duration,
                            "containment_success_probability": q,
                            **baseline_result,
                            "baseline_affected_buildings": baseline_count,
                            "absolute_impact_reduction": 0,
                            "relative_impact_reduction": 0.0,
                        })

                        for policy in intervention_policies:

                            result = simulate_one_policy(
                                indptr,
                                adjacency,
                                node_count,
                                seed_nodes,
                                edge_draws,
                                containment_uniform,
                                transmission_probability,
                                q,
                                policy,
                                duration,
                            )

                            reduction = (
                                baseline_count
                                - result["affected_buildings"]
                            )

                            relative = (
                                reduction / baseline_count
                                if baseline_count
                                else 0.0
                            )

                            # Containment only blocks paths; it cannot create
                            # new infection paths absent from the paired baseline.
                            require(
                                result["affected_buildings"] <= baseline_count,
                                "Intervention affected more nodes than paired baseline.",
                            )

                            records.append({
                                "scenario_id": scenario_id,
                                "seed_fraction": seed_fraction,
                                "transmission_probability": transmission_probability,
                                "run": run_number,
                                "initial_seed_count": seed_count,
                                "infectious_duration": duration,
                                "containment_success_probability": q,
                                **result,
                                "baseline_affected_buildings": baseline_count,
                                "absolute_impact_reduction": reduction,
                                "relative_impact_reduction": relative,
                            })

            print("Completed paired runs:", RUNS_PER_SCENARIO)

    run_df = pd.DataFrame(records)

    expected_rows = (
        total_scenarios
        * RUNS_PER_SCENARIO
        * len(policies)
        * len(CONTAINMENT_PROBABILITIES)
        * len(INFECTIOUS_DURATIONS)
    )

    require(
        len(run_df) == expected_rows,
        f"Unexpected row count {len(run_df)}; expected {expected_rows}",
    )

    print("\nTotal repeated-transmission records:", len(run_df))

    return run_df


# ============================================================
# 9. SUMMARIES AND INTEGRITY CHECKS
# ============================================================

def summarize_results(run_df):
    print("\n[6/10] Summarizing results...")

    group_cols = [
        "infectious_duration",
        "containment_success_probability",
        "scenario_id",
        "seed_fraction",
        "transmission_probability",
        "strategy",
        "allocation",
        "budget_fraction",
        "budget_buildings",
    ]

    scenario_summary = (
        run_df.groupby(group_cols, dropna=False)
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
            horizon_truncation_fraction=(
                "horizon_truncated",
                "mean",
            ),
        )
        .reset_index()
    )

    require(
        scenario_summary["runs"].eq(RUNS_PER_SCENARIO).all(),
        "Scenario summary run counts are invalid.",
    )

    paired_keys = [
        "infectious_duration",
        "containment_success_probability",
        "scenario_id",
        "run",
    ]

    baseline_counts = (
        run_df.groupby(paired_keys)["baseline_affected_buildings"].nunique()
    )

    require(
        baseline_counts.eq(1).all(),
        "Paired baseline values disagree.",
    )

    baseline_rows = run_df[
        run_df["strategy"] == "no_inspection"
    ]

    expected_baselines = (
        len(SEED_FRACTIONS)
        * len(TRANSMISSION_PROBABILITIES)
        * RUNS_PER_SCENARIO
        * len(CONTAINMENT_PROBABILITIES)
        * len(INFECTIOUS_DURATIONS)
    )

    require(
        len(baseline_rows) == expected_baselines,
        "Unexpected number of baseline records.",
    )

    # Verify the reported reductions exactly match paired baselines.
    expected_absolute = (
        run_df["baseline_affected_buildings"]
        - run_df["affected_buildings"]
    )

    require(
        np.array_equal(
            expected_absolute.to_numpy(),
            run_df["absolute_impact_reduction"].to_numpy(),
        ),
        "Absolute reduction arithmetic mismatch.",
    )

    require(
        run_df["relative_impact_reduction"].notna().all(),
        "Missing relative reductions.",
    )

    require(
        np.isfinite(run_df["relative_impact_reduction"]).all(),
        "Non-finite relative reductions.",
    )

    print("Paired baseline validation: PASSED")
    print("Impact reduction arithmetic: PASSED")
    print("Scenario summary validation: PASSED")

    intervention = run_df[
        run_df["strategy"] != "no_inspection"
    ]

    overall = (
        intervention.groupby(
            [
                "infectious_duration",
                "containment_success_probability",
                "strategy",
                "allocation",
                "budget_fraction",
            ],
            as_index=False,
        )
        .agg(
            paired_records=("run", "count"),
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
            std_relative_reduction=(
                "relative_impact_reduction",
                "std",
            ),
            positive_reduction_fraction=(
                "absolute_impact_reduction",
                lambda x: float((x > 0).mean()),
            ),
            horizon_truncation_fraction=(
                "horizon_truncated",
                "mean",
            ),
        )
    )

    best = (
        overall.sort_values(
            [
                "infectious_duration",
                "containment_success_probability",
                "allocation",
                "budget_fraction",
                "mean_relative_reduction",
            ],
            ascending=[True, True, True, True, False],
        )
        .groupby(
            [
                "infectious_duration",
                "containment_success_probability",
                "allocation",
                "budget_fraction",
            ],
            as_index=False,
        )
        .head(1)
        .reset_index(drop=True)
    )

    return scenario_summary, overall, best
    # ============================================================
# 10. DURATION=1 REPRODUCIBILITY CHECK
# ============================================================

def validate_duration_one_reproduction(run_df):
    print(
        "\n[7/10] Validating duration=1 against completed "
        "containment experiment..."
    )

    if not PREVIOUS_PATH.exists():
        print(
            "Previous sensitivity CSV not found; "
            "exact reproduction check SKIPPED."
        )

        return {
            "performed": False,
            "reason": "Previous CSV not found.",
        }

    previous = pd.read_csv(PREVIOUS_PATH)

    current = run_df[
        run_df["infectious_duration"] == 1
    ].copy()

    keys = [
        "scenario_id",
        "run",
        "policy_id",
        "containment_success_probability",
    ]

    compare_cols = [
        "affected_buildings",
        "last_active_step",
        "extinction_step",
        "horizon_truncated",
    ]

    for col in keys + compare_cols:
        require(
            col in previous.columns,
            f"Previous CSV missing column: {col}",
        )

        require(
            col in current.columns,
            f"Current results missing column: {col}",
        )

    require(
        previous[keys].duplicated().sum() == 0,
        "Duplicate keys in previous sensitivity output.",
    )

    require(
        current[keys].duplicated().sum() == 0,
        "Duplicate keys in duration=1 results.",
    )

    merged = current[keys + compare_cols].merge(
        previous[keys + compare_cols],
        on=keys,
        how="outer",
        suffixes=("_current", "_previous"),
        indicator=True,
    )

    require(
        merged["_merge"].eq("both").all(),
        "Duration=1 and previous sensitivity keys do not match.",
    )

    mismatches = np.zeros(len(merged), dtype=bool)

    for col in [
        "affected_buildings",
        "last_active_step",
        "horizon_truncated",
    ]:
        mismatches |= (
            merged[f"{col}_current"].astype(str)
            != merged[f"{col}_previous"].astype(str)
        )

    current_ext = pd.to_numeric(
        merged["extinction_step_current"],
        errors="coerce",
    ).fillna(-1)

    previous_ext = pd.to_numeric(
        merged["extinction_step_previous"],
        errors="coerce",
    ).fillna(-1)

    mismatches |= (
        current_ext.to_numpy()
        != previous_ext.to_numpy()
    )

    mismatch_count = int(mismatches.sum())

    print("Compared records:", len(merged))
    print("Mismatched records:", mismatch_count)

    require(
        mismatch_count == 0,
        "Duration=1 failed exact reproduction of the completed sensitivity experiment.",
    )

    print("Duration=1 exact reproduction: PASSED")

    return {
        "performed": True,
        "matched": True,
        "compared_records": int(len(merged)),
        "mismatched_records": mismatch_count,
        "previous_file": str(PREVIOUS_PATH),
    }


# ============================================================
# 11. SAVE OUTPUTS AND REPORT
# ============================================================

def save_outputs(
    run_df,
    scenario_summary,
    overall,
    best,
    policies,
    candidates,
    reproduction,
):
    print("\n[8/10] Saving outputs...")

    run_path = (
        OUTPUT_DIR / "repeated_transmission_run_metrics.csv"
    )

    scenario_path = (
        OUTPUT_DIR / "repeated_transmission_scenario_summary.csv"
    )

    overall_path = (
        OUTPUT_DIR / "repeated_transmission_overall_summary.csv"
    )

    best_path = (
        OUTPUT_DIR / "repeated_transmission_best_policy.csv"
    )

    policy_path = (
        OUTPUT_DIR / "repeated_transmission_policy_selection.csv"
    )

    config_path = (
        OUTPUT_DIR / "repeated_transmission_config.json"
    )

    run_df.to_csv(run_path, index=False)
    scenario_summary.to_csv(scenario_path, index=False)
    overall.to_csv(overall_path, index=False)
    best.to_csv(best_path, index=False)

    policy_records = []

    for policy in policies:

        selected_rows = candidates.loc[
            policy["selected_mask"],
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
            "selected_buildings": int(
                policy["selected_mask"].sum()
            ),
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
            "Repeated-transmission infectious-duration sensitivity"
        ),
        "graph": "building_graph_radius_50m",
        "building_count": EXPECTED_BUILDINGS,
        "undirected_edges": EXPECTED_UNDIRECTED_EDGES,
        "strategies": STRATEGIES,
        "allocations": ALLOCATIONS,
        "inspection_budgets": INSPECTION_BUDGETS,
        "seed_fractions": SEED_FRACTIONS,
        "transmission_probabilities": TRANSMISSION_PROBABILITIES,
        "containment_success_probabilities": CONTAINMENT_PROBABILITIES,
        "infectious_durations": INFECTIOUS_DURATIONS,
        "runs_per_scenario": RUNS_PER_SCENARIO,
        "scenario_count": (
            len(SEED_FRACTIONS)
            * len(TRANSMISSION_PROBABILITIES)
        ),
        "policy_count_including_baseline": len(policies),
        "expected_run_metric_rows": len(run_df),
        "maximum_propagation_steps": MAX_PROPAGATION_STEPS,
        "random_seed": RANDOM_SEED,

        "transmission_model": {
            "description": (
                "Each infected, uncontained node gets D synchronous "
                "transmission opportunities. Each directed edge receives "
                "a fresh Bernoulli trial at each infectious age. Failed "
                "attempts may be retried at later ages while the target "
                "remains unaffected."
            ),
            "infectious_duration_definition": (
                "D is the maximum number of propagation rounds in which "
                "a node can attempt to transmit after becoming infected."
            ),
            "newly_infected_timing": (
                "A node infected in a round begins transmitting in "
                "the next round."
            ),
            "synchrony": (
                "All active cohorts evaluate against the affected state "
                "at the start of the round; new infections are committed "
                "simultaneously."
            ),
            "common_random_numbers": (
                "Same seed set, per-age directed-edge random arrays and "
                "node containment draws are shared across policies, q "
                "values and durations. The first-age draws and containment "
                "draws preserve the prior experiment's random-number sequence."
            ),
        },

        "containment_model": {
            "inspection_timing": "Before simulated disruption",
            "rule": (
                "A selected building that becomes affected is prevented "
                "from transmitting if its shared node-level draw is below q."
            ),
            "important": (
                "A contained building remains affected; containment only "
                "blocks onward transmission."
            ),
            "selected_seed_buildings": (
                "Can be contained at the initial seed stage using "
                "the same rule."
            ),
        },

        "duration_one_reproduction_check": reproduction,

        "important_limitations": [
            "All transmission and containment probabilities are hypothetical, not empirically calibrated.",
            "The graph is a nearby-building proximity graph, not a verified infrastructure dependency network.",
            "This is not a validated earthquake damage propagation model.",
            "The infectious duration is a modelling sensitivity parameter, not an empirically measured building failure duration.",
            "The model does not establish real-world emergency-response or earthquake-risk reduction.",
            "Policies are fixed rankings; inspection observations do not update beliefs or adapt later decisions.",
            "Spatial degree is local building-neighbor connectivity, not verified critical-infrastructure centrality.",
            "Twenty runs per scenario provide limited Monte Carlo precision.",
            "Regional allocation is proportional to dataset representation, not measured regional need.",
            "Common random numbers improve paired comparisons but do not validate model assumptions.",
        ],
    }

    with open(config_path, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=4)

    for path in [
        run_path,
        scenario_path,
        overall_path,
        best_path,
        policy_path,
        config_path,
    ]:
        print("Saved:", path)


def print_report(run_df, overall, best, reproduction):
    print("\n[9/10] Final report")
    print("=" * 110)
    print("SEISMOTWIN: REPEATED-TRANSMISSION SENSITIVITY")
    print("=" * 110)

    print("\nOVERALL POLICY COMPARISON")

    print(
        overall.sort_values(
            [
                "infectious_duration",
                "containment_success_probability",
                "budget_fraction",
                "mean_relative_reduction",
            ],
            ascending=[True, True, True, False],
        )
        .round(4)
        .to_string(index=False)
    )

    print(
        "\nBEST POLICY BY DURATION, CONTAINMENT PROBABILITY, "
        "ALLOCATION AND BUDGET"
    )

    print(best.round(4).to_string(index=False))

    print("\nHORIZON CHECK")

    trunc = run_df.groupby(
        [
            "infectious_duration",
            "containment_success_probability",
        ]
    )["horizon_truncated"].mean()

    if (trunc == 0).all():
        print(
            "All trajectories extinguished within the configured horizon."
        )
    else:
        print(
            "WARNING: Some trajectories reached the maximum horizon."
        )

        print(trunc[trunc > 0].to_string())

    print("\nDURATION=1 REPRODUCIBILITY")

    print(json.dumps(reproduction, indent=4))

    print("\nInterpretation cautions:")
    print(
        "- Duration D means up to D transmission attempts per "
        "infected uncontained building."
    )
    print(
        "- Failed edge attempts can be retried in later infectious rounds."
    )
    print("- Contained buildings remain counted as affected.")
    print(
        "- Findings are conditional on hypothetical transmission "
        "and containment assumptions."
    )
    print(
        "- The graph measures building proximity, not verified "
        "infrastructure dependencies."
    )

    print("\nOutput directory:")
    print(OUTPUT_DIR)


# ============================================================
# 12. MAIN
# ============================================================

def main():
    nodes, source, target = load_graph()

    indptr, adjacency = build_adjacency(
        len(nodes),
        source,
        target,
    )

    candidates = load_candidates(nodes)

    policies = build_policies(candidates)

    run_df = run_experiment(
        nodes,
        indptr,
        adjacency,
        policies,
    )

    scenario_summary, overall, best = summarize_results(run_df)

    # Important: this must pass before results are interpreted.
    reproduction = validate_duration_one_reproduction(run_df)

    save_outputs(
        run_df,
        scenario_summary,
        overall,
        best,
        policies,
        candidates,
        reproduction,
    )

    print_report(
        run_df,
        overall,
        best,
        reproduction,
    )

    print(
        "\nREPEATED-TRANSMISSION SENSITIVITY ANALYSIS: PASSED"
    )


if __name__ == "__main__":
    main()
    