from pathlib import Path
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

OUTPUT_DIR = (
    ROOT / "experiments"
    / "spatial_disruption_horizon_audit"
)

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

EXPECTED_BUILDINGS = 30122

SEED_FRACTIONS = [0.001, 0.005, 0.010]

TRANSMISSION_PROBABILITIES = [0.01, 0.03, 0.05]

RUNS_PER_SCENARIO = 20

HORIZON_CHECKPOINTS = [8, 12, 16, 24]

MAX_HORIZON = max(HORIZON_CHECKPOINTS)

RANDOM_SEED = 20261129


# ============================================================
# 2. VALIDATION
# ============================================================

def require(condition, message):
    if not condition:
        raise ValueError(message)


# ============================================================
# 3. LOAD GRAPH
# ============================================================

def load_graph():

    print("\n[1/6] Loading and validating graph...")

    require(NODE_PATH.exists(), f"Missing node file: {NODE_PATH}")
    require(EDGE_PATH.exists(), f"Missing edge file: {EDGE_PATH}")

    nodes = pd.read_parquet(NODE_PATH)
    edges = pd.read_parquet(EDGE_PATH)

    require(len(nodes) == EXPECTED_BUILDINGS,
            "Unexpected node count.")

    require(nodes["building_id"].is_unique,
            "Duplicate building IDs.")

    require(nodes["node_index"].is_unique,
            "Duplicate node indices.")

    nodes = nodes.sort_values(
        "node_index"
    ).reset_index(drop=True)

    node_indices = nodes["node_index"].to_numpy(dtype=int)

    require(
        np.array_equal(node_indices, np.arange(len(nodes))),
        "Node indices are not contiguous and 0-based."
    )

    source = edges["source_node"].to_numpy(dtype=int)
    target = edges["target_node"].to_numpy(dtype=int)

    require(
        np.all((source >= 0) & (source < len(nodes))),
        "Invalid source indices."
    )

    require(
        np.all((target >= 0) & (target < len(nodes))),
        "Invalid target indices."
    )

    require(
        np.all(source != target),
        "Self-loops detected."
    )

    pairs = np.column_stack([
        np.minimum(source, target),
        np.maximum(source, target),
    ])

    pairs = np.unique(pairs, axis=0)

    source = pairs[:, 0]
    target = pairs[:, 1]

    regions = nodes["region"].astype(str).to_numpy()

    require(
        np.all(regions[source] == regions[target]),
        "Cross-region graph edges detected."
    )

    print("Buildings:", len(nodes))
    print("Unique undirected edges:", len(source))
    print("Graph validation: PASSED")

    return nodes, source, target


# ============================================================
# 4. BUILD ADJACENCY
# ============================================================

def build_adjacency(node_count, source, target):

    print("\n[2/6] Building adjacency...")

    directed_source = np.concatenate([source, target])
    directed_target = np.concatenate([target, source])

    order = np.argsort(directed_source, kind="stable")

    directed_source = directed_source[order]
    adjacency = directed_target[order]

    degrees = np.bincount(
        directed_source,
        minlength=node_count
    )

    indptr = np.zeros(node_count + 1, dtype=np.int64)
    indptr[1:] = np.cumsum(degrees)

    require(
        indptr[-1] == len(adjacency),
        "Adjacency construction failed."
    )

    print("Directed adjacency entries:", len(adjacency))
    print("Mean degree:", round(float(degrees.mean()), 3))

    return indptr, adjacency


# ============================================================
# 5. ONE COMMON-RANDOM-NUMBER SIMULATION
# ============================================================

def simulate_to_maximum_horizon(
    indptr,
    adjacency,
    node_count,
    seed_count,
    transmission_probability,
    rng,
):

    seed_nodes = rng.choice(
        node_count,
        size=seed_count,
        replace=False
    )

    affected = np.zeros(node_count, dtype=bool)
    affected[seed_nodes] = True

    frontier = seed_nodes.copy()

    snapshots = {}

    extinction_step = None
    last_active_step = 0

    for step in range(1, MAX_HORIZON + 1):

        if len(frontier) == 0:
            extinction_step = step - 1
            break

        chunks = [
            adjacency[indptr[node]:indptr[node + 1]]
            for node in frontier
            if indptr[node + 1] > indptr[node]
        ]

        if not chunks:
            frontier = np.empty(0, dtype=int)
            extinction_step = step
            break

        neighbors = np.concatenate(chunks)

        susceptible = neighbors[~affected[neighbors]]

        if len(susceptible) == 0:
            frontier = np.empty(0, dtype=int)
            extinction_step = step
            break

        successful = (
            rng.random(len(susceptible))
            < transmission_probability
        )

        newly_affected = np.unique(
            susceptible[successful]
        )

        if len(newly_affected) == 0:
            frontier = np.empty(0, dtype=int)
            extinction_step = step
            break

        affected[newly_affected] = True
        frontier = newly_affected

        last_active_step = step

        if step in HORIZON_CHECKPOINTS:
            snapshots[step] = int(affected.sum())

    # If extinction happened before a checkpoint, the
    # affected count remains unchanged at later checkpoints.

    if extinction_step is not None:
        final_count = int(affected.sum())

        for horizon in HORIZON_CHECKPOINTS:
            snapshots.setdefault(horizon, final_count)

    else:
        # The process was still active at the maximum horizon.
        for horizon in HORIZON_CHECKPOINTS:
            if horizon <= MAX_HORIZON:
                snapshots.setdefault(
                    horizon,
                    int(affected.sum())
                    if horizon == MAX_HORIZON
                    else None
                )

    return {
        "seed_count": seed_count,
        "snapshots": snapshots,
        "extinction_step": extinction_step,
        "last_active_step": last_active_step,
        "extinct_by_maximum_horizon":
            extinction_step is not None,
        "final_affected_count": int(affected.sum()),
    }


# ============================================================
# 6. RUN HORIZON AUDIT
# ============================================================

def run_audit(nodes, indptr, adjacency):

    print("\n[3/6] Running horizon sensitivity audit...")

    node_count = len(nodes)

    run_records = []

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

            for run_number in range(1, RUNS_PER_SCENARIO + 1):

                # One trajectory per run is evaluated at every
                # horizon checkpoint. This avoids comparing
                # unrelated random trajectories.

                rng = np.random.default_rng(
                    RANDOM_SEED
                    + scenario_number * 100000
                    + run_number
                )

                result = simulate_to_maximum_horizon(
                    indptr=indptr,
                    adjacency=adjacency,
                    node_count=node_count,
                    seed_count=seed_count,
                    transmission_probability=probability,
                    rng=rng,
                )

                for horizon in HORIZON_CHECKPOINTS:

                    affected_count = result["snapshots"].get(
                        horizon
                    )

                    require(
                        affected_count is not None,
                        f"Missing horizon snapshot at step {horizon}."
                    )

                    run_records.append({
                        "scenario_id": scenario_id,
                        "seed_fraction": seed_fraction,
                        "transmission_probability": probability,
                        "run": run_number,
                        "horizon_steps": horizon,
                        "initial_seed_count": seed_count,
                        "affected_buildings": affected_count,
                        "affected_fraction":
                            affected_count / node_count,
                        "extinction_step":
                            result["extinction_step"],
                        "last_active_step":
                            result["last_active_step"],
                        "extinct_by_maximum_horizon":
                            result["extinct_by_maximum_horizon"],
                    })

            print("Completed runs:", RUNS_PER_SCENARIO)

    return pd.DataFrame(run_records)


# ============================================================
# 7. SUMMARIZE AND VALIDATE
# ============================================================

def summarize_results(run_df, node_count):

    print("\n[4/6] Summarizing horizon results...")

    summary = (
        run_df
        .groupby(
            [
                "scenario_id",
                "seed_fraction",
                "transmission_probability",
                "horizon_steps",
            ],
            as_index=False,
        )
        .agg(
            runs=("run", "count"),
            mean_affected_buildings=(
                "affected_buildings", "mean"
            ),
            median_affected_buildings=(
                "affected_buildings", "median"
            ),
            p90_affected_buildings=(
                "affected_buildings",
                lambda x: x.quantile(0.90)
            ),
            mean_affected_fraction=(
                "affected_fraction", "mean"
            ),
            extinct_by_maximum_horizon_fraction=(
                "extinct_by_maximum_horizon", "mean"
            ),
            mean_last_active_step=(
                "last_active_step", "mean"
            ),
        )
    )

    require(
        len(run_df)
        == len(SEED_FRACTIONS)
        * len(TRANSMISSION_PROBABILITIES)
        * RUNS_PER_SCENARIO
        * len(HORIZON_CHECKPOINTS),
        "Unexpected run-level output count."
    )

    require(
        run_df["affected_buildings"].between(
            0, node_count
        ).all(),
        "Invalid affected-building count."
    )

    # Check that affected counts never decrease as the
    # horizon increases within the same Monte Carlo run.

    ordered = run_df.sort_values([
        "scenario_id",
        "run",
        "horizon_steps",
    ])

    differences = (
        ordered
        .groupby(["scenario_id", "run"])[
            "affected_buildings"
        ]
        .diff()
        .dropna()
    )

    require(
        (differences >= 0).all(),
        "Affected-building count decreased across horizons."
    )

    print("Horizon output validation: PASSED")

    return summary


# ============================================================
# 8. SAVE OUTPUTS
# ============================================================

def save_outputs(run_df, summary):

    print("\n[5/6] Saving audit outputs...")

    run_path = OUTPUT_DIR / "horizon_run_metrics.csv"
    summary_path = OUTPUT_DIR / "horizon_scenario_summary.csv"
    config_path = OUTPUT_DIR / "horizon_audit_config.json"

    run_df.to_csv(run_path, index=False)
    summary.to_csv(summary_path, index=False)

    config = {
        "project": "SeismoTwin",
        "audit": "Spatial disruption propagation horizon sensitivity",
        "horizon_checkpoints": HORIZON_CHECKPOINTS,
        "maximum_horizon": MAX_HORIZON,
        "runs_per_scenario": RUNS_PER_SCENARIO,
        "seed_fractions": SEED_FRACTIONS,
        "transmission_probabilities":
            TRANSMISSION_PROBABILITIES,
        "random_seed": RANDOM_SEED,
        "comparison_method": (
            "Each Monte Carlo run is simulated once to the "
            "maximum horizon. Cumulative affected counts are "
            "recorded at each checkpoint using the same "
            "stochastic trajectory."
        ),
        "extinction_definition": (
            "A run is extinct when a propagation step produces "
            "zero newly affected buildings."
        ),
        "limitations": [
            "Transmission probabilities are hypothetical.",
            "The graph represents nearby-building proximity.",
            "The simulation is not a validated earthquake damage model.",
            "Finite Monte Carlo runs introduce sampling uncertainty.",
            "A run still active at the maximum horizon is right-censored."
        ],
    }

    with open(config_path, "w", encoding="utf-8") as file:
        import json
        json.dump(config, file, indent=4)

    print("Saved:", run_path.name)
    print("Saved:", summary_path.name)
    print("Saved:", config_path.name)


# ============================================================
# 9. FINAL REPORT
# ============================================================

def print_report(summary):

    print("\n[6/6] Final horizon sensitivity report")

    print("=" * 110)

    print("SEISMOTWIN: PROPAGATION HORIZON AUDIT")

    print("=" * 110)

    columns = [
        "seed_fraction",
        "transmission_probability",
        "horizon_steps",
        "mean_affected_buildings",
        "p90_affected_buildings",
        "extinct_by_maximum_horizon_fraction",
        "mean_last_active_step",
    ]

    print(
        summary[columns]
        .round(4)
        .to_string(index=False)
    )

    print("\nOutput directory:")
    print(OUTPUT_DIR)

    print("\nSPATIAL DISRUPTION HORIZON AUDIT: PASSED")


# ============================================================
# 10. MAIN
# ============================================================

def main():

    nodes, source, target = load_graph()

    indptr, adjacency = build_adjacency(
        len(nodes),
        source,
        target,
    )

    run_df = run_audit(
        nodes,
        indptr,
        adjacency,
    )

    summary = summarize_results(
        run_df,
        len(nodes),
    )

    save_outputs(
        run_df,
        summary,
    )

    print_report(summary)


if __name__ == "__main__":
    main()