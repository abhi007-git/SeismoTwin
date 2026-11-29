from pathlib import Path
import json
import math

import numpy as np
import pandas as pd


# ============================================================
# 1. PROJECT CONFIGURATION
# ============================================================

ROOT = Path(__file__).resolve().parents[2]

NODE_PATH = (
    ROOT
    / "data"
    / "processed"
    / "building_graph_nodes_50m.parquet"
)

EDGE_PATH = (
    ROOT
    / "data"
    / "processed"
    / "building_graph_edges_50m.parquet"
)

OUTPUT_DIR = (
    ROOT
    / "experiments"
    / "spatial_disruption_simulation"
)

OUTPUT_DIR.mkdir(
    parents=True,
    exist_ok=True,
)

EXPECTED_BUILDINGS = 30122

SEED_FRACTIONS = [
    0.001,
    0.005,
    0.010,
]

TRANSMISSION_PROBABILITIES = [
    0.01,
    0.03,
    0.05,
]

RUNS_PER_SCENARIO = 20

MAX_PROPAGATION_STEPS = 8

RANDOM_SEED = 20261129


# ============================================================
# 2. VALIDATION HELPERS
# ============================================================

def require(condition, message):

    if not condition:
        raise ValueError(message)


def validate_numeric_array(values, name):

    values = np.asarray(values, dtype=float)

    require(
        np.isfinite(values).all(),
        f"Non-finite values found in {name}.",
    )

    return values


# ============================================================
# 3. LOAD AND VALIDATE INPUT DATA
# ============================================================

def load_graph_data():

    print("\n[1/8] Loading graph nodes and edges...")

    require(
        NODE_PATH.exists(),
        f"Node file missing: {NODE_PATH}",
    )

    require(
        EDGE_PATH.exists(),
        f"Edge file missing: {EDGE_PATH}",
    )

    nodes = pd.read_parquet(NODE_PATH)

    edges = pd.read_parquet(EDGE_PATH)

    print("Loaded nodes:", len(nodes))
    print("Loaded edges:", len(edges))

    required_node_columns = {
        "building_id",
        "region",
        "node_index",
    }

    required_edge_columns = {
        "source_node",
        "target_node",
        "distance_m",
    }

    require(
        required_node_columns.issubset(nodes.columns),
        "Required node columns are missing.",
    )

    require(
        required_edge_columns.issubset(edges.columns),
        "Required edge columns are missing.",
    )

    require(
        len(nodes) == EXPECTED_BUILDINGS,
        "Unexpected number of graph nodes.",
    )

    require(
        nodes["building_id"].is_unique,
        "Duplicate building IDs found.",
    )

    require(
        nodes["node_index"].is_unique,
        "Duplicate node indices found.",
    )

    require(
        nodes["region"].notna().all(),
        "Missing region values.",
    )

    # Node index must match array position.

    nodes = nodes.sort_values(
        "node_index"
    ).reset_index(drop=True)

    node_indices = nodes[
        "node_index"
    ].to_numpy(dtype=int)

    require(
        np.array_equal(
            node_indices,
            np.arange(len(nodes)),
        ),
        "Node indices must be contiguous and 0-based.",
    )

    # Validate building identity.

    require(
        nodes["building_id"].notna().all(),
        "Missing building IDs.",
    )

    # Validate graph edges.

    source = edges[
        "source_node"
    ].to_numpy(dtype=int)

    target = edges[
        "target_node"
    ].to_numpy(dtype=int)

    distance = validate_numeric_array(
        edges["distance_m"].to_numpy(),
        "edge distance",
    )

    require(
        np.all((source >= 0) & (source < len(nodes))),
        "Invalid source node index.",
    )

    require(
        np.all((target >= 0) & (target < len(nodes))),
        "Invalid target node index.",
    )

    require(
        np.all(source != target),
        "Self-loops detected.",
    )

    require(
        np.all(distance > 0),
        "Invalid non-positive edge distances.",
    )

    # Convert to unique undirected edges.

    edge_pairs = np.column_stack([
        np.minimum(source, target),
        np.maximum(source, target),
    ])

    edge_pairs = np.unique(
        edge_pairs,
        axis=0,
    )

    source = edge_pairs[:, 0]
    target = edge_pairs[:, 1]

    require(
        len(source) > 0,
        "No valid graph edges.",
    )

    # Validate that edges do not connect different regions.

    region_values = nodes[
        "region"
    ].astype(str).to_numpy()

    cross_region_edges = (
        region_values[source]
        != region_values[target]
    )

    require(
        not cross_region_edges.any(),
        "Cross-region graph edges detected.",
    )

    print("Unique undirected edges:", len(source))
    print("Cross-region edges: 0")

    return nodes, source, target


# ============================================================
# 4. BUILD ADJACENCY STRUCTURE
# ============================================================

def build_adjacency(
    node_count,
    source,
    target,
):

    print("\n[2/8] Building adjacency structure...")

    # Convert undirected edges into directed adjacency entries.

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

    adjacency_indices = directed_target[order]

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
        indptr[-1] == len(adjacency_indices),
        "Adjacency construction failed.",
    )

    print("Directed adjacency entries:", len(adjacency_indices))
    print("Mean degree:", round(float(degrees.mean()), 3))
    print("Maximum degree:", int(degrees.max()))
    print("Isolated nodes:", int((degrees == 0).sum()))

    return indptr, adjacency_indices, degrees


# ============================================================
# 5. RUN ONE STOCHASTIC DISRUPTION SIMULATION
# ============================================================

def simulate_one_run(
    indptr,
    adjacency_indices,
    node_count,
    seed_count,
    transmission_probability,
    rng,
):

    # Initial disruption seeds are selected uniformly at random.

    seed_nodes = rng.choice(
        node_count,
        size=seed_count,
        replace=False,
    )

    affected = np.zeros(
        node_count,
        dtype=bool,
    )

    affected[seed_nodes] = True

    frontier = seed_nodes.copy()

    propagation_steps = 0

    # Newly affected buildings spread disruption only
    # in the following propagation step.

    for step in range(1, MAX_PROPAGATION_STEPS + 1):

        if len(frontier) == 0:
            break

        neighbor_chunks = [
            adjacency_indices[
                indptr[node]:indptr[node + 1]
            ]
            for node in frontier
            if indptr[node + 1] > indptr[node]
        ]

        if not neighbor_chunks:
            break

        neighbors = np.concatenate(
            neighbor_chunks
        )

        # Only currently unaffected buildings can be reached.

        susceptible_neighbors = neighbors[
            ~affected[neighbors]
        ]

        if len(susceptible_neighbors) == 0:
            break

        # Each active-to-susceptible edge receives an
        # independent transmission attempt.

        successful_attempts = (
            rng.random(len(susceptible_neighbors))
            < transmission_probability
        )

        newly_affected = np.unique(
            susceptible_neighbors[
                successful_attempts
            ]
        )

        if len(newly_affected) == 0:
            break

        affected[newly_affected] = True

        frontier = newly_affected

        propagation_steps = step

    cascade_mask = affected.copy()

    cascade_mask[seed_nodes] = False

    return {
        "seed_nodes": seed_nodes,
        "affected_mask": affected,
        "cascade_mask": cascade_mask,
        "affected_count": int(affected.sum()),
        "cascade_count": int(cascade_mask.sum()),
        "propagation_steps": propagation_steps,
    }


# ============================================================
# 6. RUN ALL SCENARIOS
# ============================================================

def run_all_scenarios(
    nodes,
    indptr,
    adjacency_indices,
):

    print("\n[3/8] Running Monte Carlo scenarios...")

    node_count = len(nodes)

    regions = (
        nodes["region"]
        .astype(str)
        .to_numpy()
    )

    unique_regions = sorted(
        np.unique(regions)
    )

    run_records = []

    regional_run_records = []

    node_probability_frames = []

    scenario_number = 0

    total_scenarios = (
        len(SEED_FRACTIONS)
        * len(TRANSMISSION_PROBABILITIES)
    )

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

            affected_frequency = np.zeros(
                node_count,
                dtype=np.int32,
            )

            cascade_frequency = np.zeros(
                node_count,
                dtype=np.int32,
            )

            for run_number in range(
                1,
                RUNS_PER_SCENARIO + 1,
            ):

                rng = np.random.default_rng(
                    RANDOM_SEED
                    + scenario_number * 100000
                    + run_number
                )

                result = simulate_one_run(
                    indptr=indptr,
                    adjacency_indices=adjacency_indices,
                    node_count=node_count,
                    seed_count=seed_count,
                    transmission_probability=transmission_probability,
                    rng=rng,
                )

                affected_mask = result[
                    "affected_mask"
                ]

                cascade_mask = result[
                    "cascade_mask"
                ]

                affected_frequency += (
                    affected_mask.astype(np.int32)
                )

                cascade_frequency += (
                    cascade_mask.astype(np.int32)
                )

                affected_by_region = {}

                for region in unique_regions:

                    region_mask = (
                        regions == region
                    )

                    affected_region_count = int(
                        (
                            affected_mask
                            & region_mask
                        ).sum()
                    )

                    regional_run_records.append({
                        "scenario_id": scenario_id,
                        "seed_fraction": seed_fraction,
                        "transmission_probability":
                            transmission_probability,
                        "run": run_number,
                        "region": region,
                        "region_building_count":
                            int(region_mask.sum()),
                        "affected_buildings":
                            affected_region_count,
                        "affected_fraction":
                            (
                                affected_region_count
                                / int(region_mask.sum())
                            ),
                    })

                    affected_by_region[region] = (
                        affected_region_count
                    )

                affected_count = result[
                    "affected_count"
                ]

                cascade_count = result[
                    "cascade_count"
                ]

                run_records.append({
                    "scenario_id": scenario_id,
                    "seed_fraction": seed_fraction,
                    "transmission_probability":
                        transmission_probability,
                    "run": run_number,
                    "initial_seed_count": seed_count,
                    "affected_buildings": affected_count,
                    "additional_cascade_buildings":
                        cascade_count,
                    "affected_fraction":
                        affected_count / node_count,
                    "cascade_fraction":
                        cascade_count / node_count,
                    "propagation_steps":
                        result["propagation_steps"],
                    "regional_affected_counts":
                        json.dumps(affected_by_region),
                })

            # Node-level empirical impact probabilities.

            node_frame = pd.DataFrame({
                "scenario_id": scenario_id,
                "seed_fraction": seed_fraction,
                "transmission_probability":
                    transmission_probability,
                "building_id": nodes["building_id"].to_numpy(),
                "node_index": nodes["node_index"].to_numpy(),
                "region": regions,
                "probability_affected":
                    affected_frequency / RUNS_PER_SCENARIO,
                "probability_additional_cascade":
                    cascade_frequency / RUNS_PER_SCENARIO,
            })

            node_probability_frames.append(
                node_frame
            )

            print(
                "Mean affected buildings:",
                round(
                    float(
                        affected_frequency.sum()
                        / RUNS_PER_SCENARIO
                    ),
                    2,
                ),
            )

            print(
                "Mean additional cascade buildings:",
                round(
                    float(
                        cascade_frequency.sum()
                        / RUNS_PER_SCENARIO
                    ),
                    2,
                ),
            )

    print("\nAll Monte Carlo scenarios completed.")

    return (
        pd.DataFrame(run_records),
        pd.DataFrame(regional_run_records),
        pd.concat(
            node_probability_frames,
            ignore_index=True,
        ),
    )


# ============================================================
# 7. AGGREGATE RESULTS
# ============================================================

def summarize_results(
    run_df,
    regional_run_df,
):

    print("\n[4/8] Aggregating scenario results...")

    scenario_summary = (
        run_df
        .groupby(
            [
                "scenario_id",
                "seed_fraction",
                "transmission_probability",
            ],
            as_index=False,
        )
        .agg(
            runs=("run", "count"),
            initial_seed_count=(
                "initial_seed_count",
                "mean",
            ),
            mean_affected_buildings=(
                "affected_buildings",
                "mean",
            ),
            median_affected_buildings=(
                "affected_buildings",
                "median",
            ),
            std_affected_buildings=(
                "affected_buildings",
                "std",
            ),
            p90_affected_buildings=(
                "affected_buildings",
                lambda x: x.quantile(0.90),
            ),
            mean_additional_cascade_buildings=(
                "additional_cascade_buildings",
                "mean",
            ),
            mean_affected_fraction=(
                "affected_fraction",
                "mean",
            ),
            mean_cascade_fraction=(
                "cascade_fraction",
                "mean",
            ),
            mean_propagation_steps=(
                "propagation_steps",
                "mean",
            ),
        )
    )

    regional_summary = (
        regional_run_df
        .groupby(
            [
                "scenario_id",
                "seed_fraction",
                "transmission_probability",
                "region",
            ],
            as_index=False,
        )
        .agg(
            region_building_count=(
                "region_building_count",
                "first",
            ),
            mean_affected_buildings=(
                "affected_buildings",
                "mean",
            ),
            median_affected_buildings=(
                "affected_buildings",
                "median",
            ),
            p90_affected_buildings=(
                "affected_buildings",
                lambda x: x.quantile(0.90),
            ),
            mean_affected_fraction=(
                "affected_fraction",
                "mean",
            ),
        )
    )

    print(
        "Scenario summary rows:",
        len(scenario_summary),
    )

    print(
        "Regional summary rows:",
        len(regional_summary),
    )

    return scenario_summary, regional_summary


# ============================================================
# 8. VALIDATE AND SAVE RESULTS
# ============================================================

def validate_and_save(
    nodes,
    source,
    target,
    run_df,
    regional_run_df,
    scenario_summary,
    regional_summary,
    node_probability_df,
):

    print("\n[5/8] Validating simulation outputs...")

    expected_scenarios = (
        len(SEED_FRACTIONS)
        * len(TRANSMISSION_PROBABILITIES)
    )

    expected_runs = (
        expected_scenarios
        * RUNS_PER_SCENARIO
    )

    require(
        len(scenario_summary) == expected_scenarios,
        "Unexpected scenario summary count.",
    )

    require(
        len(run_df) == expected_runs,
        "Unexpected Monte Carlo run count.",
    )

    require(
        len(node_probability_df)
        == expected_scenarios * len(nodes),
        "Unexpected node probability row count.",
    )

    require(
        run_df["affected_buildings"].between(
            0,
            len(nodes),
        ).all(),
        "Invalid affected building count.",
    )

    require(
        run_df["additional_cascade_buildings"].between(
            0,
            len(nodes),
        ).all(),
        "Invalid cascade building count.",
    )

    require(
        (
            run_df["additional_cascade_buildings"]
            <= run_df["affected_buildings"]
        ).all(),
        "Cascade count exceeds total affected count.",
    )

    probability_columns = [
        "probability_affected",
        "probability_additional_cascade",
    ]

    for column in probability_columns:

        values = node_probability_df[
            column
        ].to_numpy(dtype=float)

        require(
            np.isfinite(values).all(),
            f"Non-finite values in {column}.",
        )

        require(
            np.all((values >= 0) & (values <= 1)),
            f"Invalid probabilities in {column}.",
        )

    require(
        (
            node_probability_df[
                "probability_additional_cascade"
            ]
            <= node_probability_df[
                "probability_affected"
            ]
        ).all(),
        "Cascade probability exceeds affected probability.",
    )

    print("Simulation output validation: PASSED")

    print("\n[6/8] Saving CSV outputs...")

    outputs = {
        "simulation_run_metrics.csv": run_df,
        "simulation_regional_run_metrics.csv": regional_run_df,
        "simulation_scenario_summary.csv": scenario_summary,
        "simulation_regional_summary.csv": regional_summary,
        "simulation_node_impact_probabilities.csv":
            node_probability_df,
    }

    for filename, frame in outputs.items():

        frame.to_csv(
            OUTPUT_DIR / filename,
            index=False,
        )

        print(
            "Saved:",
            filename,
            "| rows:",
            len(frame),
        )

    print("\n[7/8] Saving experiment configuration...")

    config = {
        "project": "SeismoTwin",

        "simulation": (
            "Hypothetical spatial disruption spillover "
            "on a building proximity graph"
        ),

        "graph": "building_graph_radius_50m",

        "building_count": len(nodes),

        "unique_undirected_edges": len(source),

        "seed_fractions": SEED_FRACTIONS,

        "transmission_probabilities":
            TRANSMISSION_PROBABILITIES,

        "runs_per_scenario": RUNS_PER_SCENARIO,

        "maximum_propagation_steps":
            MAX_PROPAGATION_STEPS,

        "random_seed": RANDOM_SEED,

        "propagation_model": {
            "type": "stochastic independent edge transmission",

            "rule": (
                "Each currently affected building independently "
                "attempts to affect each currently unaffected "
                "neighbor with the configured edge probability."
            ),

            "synchronous_steps": True,

            "affected_buildings_remain_affected": True,

            "newly_affected_buildings_spread_next_step": True,
        },

        "seed_selection": (
            "Uniform random selection without replacement "
            "from all graph buildings."
        ),

        "important_assumptions": [
            "Initial disruption seeds are hypothetical.",

            "Transmission probabilities are illustrative "
            "scenario parameters, not empirically calibrated values.",

            "Graph edges represent nearby-building proximity "
            "within the 50m graph.",

            "Graph edges do not represent verified physical "
            "infrastructure dependencies.",

            "Spatial propagation is not a validated earthquake "
            "damage propagation model.",

            "Damage labels are not used as ordinal severity values.",

            "No held-out damage labels are used to select seeds "
            "or drive propagation.",

            "Results are conditional on the selected graph, "
            "seed fractions, transmission assumptions and "
            "finite Monte Carlo runs.",

            "No real-world emergency-response benefit is established.",
        ],

        "interpretation": (
            "Outputs quantify hypothetical spatial spillover "
            "and graph exposure under specified assumptions. "
            "They must not be interpreted as real building "
            "failure probabilities or physical damage forecasts."
        ),
    }

    with open(
        OUTPUT_DIR / "simulation_config.json",
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            config,
            file,
            indent=4,
        )

    print("Saved: simulation_config.json")

    print("\n[8/8] Final simulation report")

    print("=" * 90)

    print("SEISMOTWIN: SPATIAL DISRUPTION SIMULATION")

    print("=" * 90)

    report_columns = [
        "seed_fraction",
        "transmission_probability",
        "mean_affected_buildings",
        "p90_affected_buildings",
        "mean_additional_cascade_buildings",
        "mean_affected_fraction",
        "mean_propagation_steps",
    ]

    print(
        scenario_summary[report_columns]
        .round(4)
        .to_string(index=False)
    )

    print("\nTotal simulation runs:", len(run_df))

    print(
        "Total node-level probability records:",
        len(node_probability_df),
    )

    print("\nOutput directory:")
    print(OUTPUT_DIR)

    print(
        "\nSPATIAL DISRUPTION SIMULATION: PASSED"
    )


# ============================================================
# 9. MAIN
# ============================================================

def main():

    nodes, source, target = load_graph_data()

    indptr, adjacency_indices, degrees = build_adjacency(
        len(nodes),
        source,
        target,
    )

    (
        run_df,
        regional_run_df,
        node_probability_df,
    ) = run_all_scenarios(
        nodes,
        indptr,
        adjacency_indices,
    )

    (
        scenario_summary,
        regional_summary,
    ) = summarize_results(
        run_df,
        regional_run_df,
    )

    validate_and_save(
        nodes=nodes,
        source=source,
        target=target,
        run_df=run_df,
        regional_run_df=regional_run_df,
        scenario_summary=scenario_summary,
        regional_summary=regional_summary,
        node_probability_df=node_probability_df,
    )


if __name__ == "__main__":
    main()