
from pathlib import Path
import importlib.util
import json

import numpy as np
import pandas as pd


# ============================================================
# 1. PATHS AND CONFIGURATION
# ============================================================

ROOT = Path(__file__).resolve().parents[2]

ORIGINAL_SCRIPT = (
    ROOT / "src" / "simulation"
    / "run_repeated_transmission_sensitivity.py"
)

ORIGINAL_RESULTS = (
    ROOT / "experiments" / "repeated_transmission_sensitivity"
    / "repeated_transmission_run_metrics.csv"
)

OUTPUT_DIR = (
    ROOT / "experiments"
    / "repeated_transmission_sensitivity_horizon_extension"
)

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

ORIGINAL_HORIZON = 256
EXTENDED_HORIZON = 1024
TARGET_DURATION = 4

COMPARISON_COLUMNS = [
    "affected_buildings",
    "last_active_step",
    "extinction_step",
    "horizon_truncated",
]


def require(condition, message):
    if not condition:
        raise ValueError(message)


# ============================================================
# 2. LOAD THE ORIGINAL SIMULATOR MODULE
# ============================================================

def load_original_module():
    require(
        ORIGINAL_SCRIPT.exists(),
        f"Original simulator not found: {ORIGINAL_SCRIPT}",
    )

    spec = importlib.util.spec_from_file_location(
        "seismotwin_original_repeated_simulator",
        ORIGINAL_SCRIPT,
    )

    require(spec is not None, "Could not load original module specification.")
    require(spec.loader is not None, "Could not load original module loader.")

    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    return module


# ============================================================
# 3. IDENTIFY AFFECTED SCENARIO/RUN PAIRS
# ============================================================

def identify_target_runs(original):
    required_columns = [
        "scenario_id",
        "seed_fraction",
        "transmission_probability",
        "run",
        "infectious_duration",
        "containment_success_probability",
        "policy_id",
        "horizon_truncated",
    ]

    missing = [
        col for col in required_columns
        if col not in original.columns
    ]

    require(not missing, f"Missing original columns: {missing}")

    d4 = original[
        original["infectious_duration"] == TARGET_DURATION
    ].copy()

    truncated = d4[
        d4["horizon_truncated"].astype(str).str.lower().isin(
            ["true", "1"]
        )
    ].copy()

    require(len(truncated) > 0, "No truncated D=4 records found.")

    targets = (
        truncated[
            [
                "scenario_id",
                "seed_fraction",
                "transmission_probability",
                "run",
            ]
        ]
        .drop_duplicates()
        .sort_values(["scenario_id", "run"])
        .reset_index(drop=True)
    )

    print("\nTARGETED HORIZON EXTENSION")
    print("=" * 75)
    print("Original D=4 records:", len(d4))
    print("Truncated D=4 records:", len(truncated))
    print("Unique affected scenario/run pairs:", len(targets))

    print("\nTarget runs:")
    print(targets.to_string(index=False))

    return targets


# ============================================================
# 4. REGENERATE EXACT RANDOM INPUTS
# ============================================================

def regenerate_random_inputs(
    module,
    scenario_number,
    run_number,
    node_count,
    directed_edge_count,
    seed_count,
):
    rng = np.random.default_rng(
        module.RANDOM_SEED
        + scenario_number * 100000
        + run_number
    )

    # Preserve the exact original random-number sequence.
    seed_nodes = rng.choice(
        node_count,
        size=seed_count,
        replace=False,
    )

    first_age_draws = rng.random(directed_edge_count)

    containment_uniform = rng.random(node_count)

    extra_age_draws = [
        rng.random(directed_edge_count)
        for _ in range(module.INFECTIOUS_DURATIONS[-1] - 1)
    ]

    all_age_draws = [first_age_draws] + extra_age_draws

    require(
        len(all_age_draws) == TARGET_DURATION,
        "Incorrect number of age-specific random arrays.",
    )

    return seed_nodes, all_age_draws, containment_uniform


# ============================================================
# 5. RE-RUN TARGETS AT A SPECIFIED HORIZON
# ============================================================

def run_targeted_conditions(
    module,
    nodes,
    indptr,
    adjacency,
    policies,
    targets,
    horizon,
):
    module.MAX_PROPAGATION_STEPS = horizon

    node_count = len(nodes)

    baseline_policy = next(
        p for p in policies
        if p["strategy"] == "no_inspection"
    )

    intervention_policies = [
        p for p in policies
        if p["strategy"] != "no_inspection"
    ]

    records = []

    # Reconstruct the original scenario numbering exactly.
    scenario_lookup = {}
    scenario_number = 0

    for seed_fraction in module.SEED_FRACTIONS:
        for transmission_probability in module.TRANSMISSION_PROBABILITIES:
            scenario_number += 1

            scenario_id = (
                f"seed_{seed_fraction:.3f}"
                f"_transmission_{transmission_probability:.2f}"
            )

            scenario_lookup[scenario_id] = {
                "scenario_number": scenario_number,
                "seed_fraction": seed_fraction,
                "transmission_probability": transmission_probability,
            }

    for target_index, target in targets.iterrows():

        scenario_id = target["scenario_id"]
        run_number = int(target["run"])

        require(
            scenario_id in scenario_lookup,
            f"Unknown scenario: {scenario_id}",
        )

        scenario = scenario_lookup[scenario_id]

        seed_fraction = float(scenario["seed_fraction"])
        transmission_probability = float(
            scenario["transmission_probability"]
        )

        scenario_number = int(scenario["scenario_number"])

        seed_count = max(
            1,
            int(np.ceil(node_count * seed_fraction)),
        )

        seed_nodes, all_age_draws, containment_uniform = (
            regenerate_random_inputs(
                module=module,
                scenario_number=scenario_number,
                run_number=run_number,
                node_count=node_count,
                directed_edge_count=len(adjacency),
                seed_count=seed_count,
            )
        )

        edge_draws = all_age_draws[:TARGET_DURATION]

        # Baseline is independent of q and is simulated once.
        baseline_result = module.simulate_one_policy(
            indptr,
            adjacency,
            node_count,
            seed_nodes,
            edge_draws,
            containment_uniform,
            transmission_probability,
            0.0,
            baseline_policy,
            TARGET_DURATION,
        )

        baseline_count = baseline_result["affected_buildings"]

        for q in module.CONTAINMENT_PROBABILITIES:

            records.append({
                "scenario_id": scenario_id,
                "seed_fraction": seed_fraction,
                "transmission_probability": transmission_probability,
                "run": run_number,
                "initial_seed_count": seed_count,
                "infectious_duration": TARGET_DURATION,
                "containment_success_probability": q,
                **baseline_result,
                "baseline_affected_buildings": baseline_count,
                "absolute_impact_reduction": 0,
                "relative_impact_reduction": 0.0,
                "simulation_horizon": horizon,
            })

            for policy in intervention_policies:

                result = module.simulate_one_policy(
                    indptr,
                    adjacency,
                    node_count,
                    seed_nodes,
                    edge_draws,
                    containment_uniform,
                    transmission_probability,
                    q,
                    policy,
                    TARGET_DURATION,
                )

                affected = result["affected_buildings"]

                require(
                    affected <= baseline_count,
                    "Intervention exceeded paired baseline impact.",
                )

                absolute_reduction = baseline_count - affected

                relative_reduction = (
                    absolute_reduction / baseline_count
                    if baseline_count > 0
                    else 0.0
                )

                records.append({
                    "scenario_id": scenario_id,
                    "seed_fraction": seed_fraction,
                    "transmission_probability": transmission_probability,
                    "run": run_number,
                    "initial_seed_count": seed_count,
                    "infectious_duration": TARGET_DURATION,
                    "containment_success_probability": q,
                    **result,
                    "baseline_affected_buildings": baseline_count,
                    "absolute_impact_reduction": absolute_reduction,
                    "relative_impact_reduction": relative_reduction,
                    "simulation_horizon": horizon,
                })

        print(
            f"Completed target {target_index + 1}/{len(targets)}: "
            f"{scenario_id}, run {run_number}, horizon {horizon}"
        )

    result_df = pd.DataFrame(records)

    expected = (
        len(targets)
        * len(module.CONTAINMENT_PROBABILITIES)
        * len(policies)
    )

    require(
        len(result_df) == expected,
        f"Unexpected result count: {len(result_df)}; expected {expected}",
    )

    require(
        not result_df.duplicated(
            [
                "scenario_id",
                "run",
                "containment_success_probability",
                "policy_id",
            ]
        ).any(),
        "Duplicate result keys.",
    )

    return result_df


# ============================================================
# 6. VERIFY EXACT REPRODUCTION AT 256 STEPS
# ============================================================

def validate_original_horizon(original, reproduced):
    print("\nVALIDATING ORIGINAL 256-STEP REPRODUCTION")
    print("=" * 75)

    keys = [
        "scenario_id",
        "run",
        "containment_success_probability",
        "policy_id",
    ]

    original_d4 = original[
        (original["infectious_duration"] == TARGET_DURATION)
        & original["scenario_id"].isin(
            reproduced["scenario_id"].unique()
        )
        & original["run"].isin(
            reproduced["run"].unique()
        )
    ].copy()

    # Use exact scenario/run keys, not independent membership filters.
    target_pairs = reproduced[
        ["scenario_id", "run"]
    ].drop_duplicates()

    original_d4 = original_d4.merge(
        target_pairs,
        on=["scenario_id", "run"],
        how="inner",
        validate="many_to_one",
    )

    merged = reproduced.merge(
        original_d4[keys + COMPARISON_COLUMNS],
        on=keys,
        how="outer",
        suffixes=("_new", "_old"),
        indicator=True,
        validate="one_to_one",
    )

    require(
        merged["_merge"].eq("both").all(),
        "Original and reproduced keys do not match.",
    )

    mismatch_count = 0

    for col in [
        "affected_buildings",
        "last_active_step",
        "horizon_truncated",
    ]:
        a = merged[f"{col}_new"].astype(str)
        b = merged[f"{col}_old"].astype(str)
        mismatch_count += int((a != b).sum())

    new_extinction = pd.to_numeric(
        merged["extinction_step_new"],
        errors="coerce",
    ).fillna(-1)

    old_extinction = pd.to_numeric(
        merged["extinction_step_old"],
        errors="coerce",
    ).fillna(-1)

    mismatch_count += int(
        (new_extinction != old_extinction).sum()
    )

    print("Compared records:", len(merged))
    print("Metric mismatches:", mismatch_count)

    require(
        mismatch_count == 0,
        "The 256-step reproduction did not match the original experiment.",
    )

    print("Exact 256-step reproduction: PASSED")


# ============================================================
# 7. COMPARE ORIGINAL AND EXTENDED RESULTS
# ============================================================

def build_extension_comparison(original_256, extended_1024):
    keys = [
        "scenario_id",
        "run",
        "containment_success_probability",
        "policy_id",
    ]

    comparison = original_256[
        keys + COMPARISON_COLUMNS
    ].merge(
        extended_1024[
            keys + COMPARISON_COLUMNS
        ],
        on=keys,
        how="inner",
        suffixes=("_256", "_1024"),
        validate="one_to_one",
    )

    require(
        len(comparison) == len(extended_1024),
        "Incomplete 256-versus-1024 comparison.",
    )

    comparison["additional_affected_buildings"] = (
        comparison["affected_buildings_1024"]
        - comparison["affected_buildings_256"]
    )

    comparison["last_active_step_change"] = (
        comparison["last_active_step_1024"]
        - comparison["last_active_step_256"]
    )

    comparison["resolved_at_1024"] = (
        comparison["horizon_truncated_256"].astype(bool)
        & ~comparison["horizon_truncated_1024"].astype(bool)
    )

    return comparison


# ============================================================
# 8. SUMMARIZE EXTENDED RESULTS
# ============================================================

def summarize_extension(extended, comparison):
    grouping = [
        "containment_success_probability",
        "strategy",
        "allocation",
        "budget_fraction",
    ]

    summary = (
        extended.groupby(grouping, dropna=False)
        .agg(
            paired_records=("run", "count"),
            mean_affected_buildings=("affected_buildings", "mean"),
            mean_baseline_affected=("baseline_affected_buildings", "mean"),
            mean_absolute_reduction=("absolute_impact_reduction", "mean"),
            mean_relative_reduction=("relative_impact_reduction", "mean"),
            truncation_fraction=("horizon_truncated", "mean"),
        )
        .reset_index()
    )

    comparison_summary = (
        comparison.groupby(
            ["horizon_truncated_256", "horizon_truncated_1024"],
            dropna=False,
        )
        .agg(
            records=("policy_id", "count"),
            mean_additional_affected=(
                "additional_affected_buildings",
                "mean",
            ),
            maximum_additional_affected=(
                "additional_affected_buildings",
                "max",
            ),
        )
        .reset_index()
    )

    return summary, comparison_summary


# ============================================================
# 9. MAIN
# ============================================================

def main():
    print("=" * 75)
    print("SEISMOTWIN D=4 TARGETED HORIZON EXTENSION")
    print("=" * 75)

    require(ORIGINAL_RESULTS.exists(), "Original result CSV is missing.")

    original = pd.read_csv(ORIGINAL_RESULTS)

    module = load_original_module()

    targets = identify_target_runs(original)

    print("\nLoading graph and inspection rankings...")
    nodes, source, target = module.load_graph()

    indptr, adjacency = module.build_adjacency(
        len(nodes),
        source,
        target,
    )

    candidates = module.load_candidates(nodes)
    policies = module.build_policies(candidates)

    require(len(policies) == 37, "Unexpected policy count.")

    # First reproduce the original 256-step output.
    reproduced_256 = run_targeted_conditions(
        module,
        nodes,
        indptr,
        adjacency,
        policies,
        targets,
        ORIGINAL_HORIZON,
    )

    reproduced_256.to_csv(
        OUTPUT_DIR / "d4_targeted_reproduction_256.csv",
        index=False,
    )

    validate_original_horizon(original, reproduced_256)

    # Then rerun identical random conditions with a longer horizon.
    extended_1024 = run_targeted_conditions(
        module,
        nodes,
        indptr,
        adjacency,
        policies,
        targets,
        EXTENDED_HORIZON,
    )

    comparison = build_extension_comparison(
        reproduced_256,
        extended_1024,
    )

    summary, comparison_summary = summarize_extension(
        extended_1024,
        comparison,
    )

    # Save all outputs separately. Never overwrite the original experiment.
    extended_1024.to_csv(
        OUTPUT_DIR / "d4_targeted_results_1024.csv",
        index=False,
    )

    comparison.to_csv(
        OUTPUT_DIR / "d4_horizon_comparison_256_vs_1024.csv",
        index=False,
    )

    summary.to_csv(
        OUTPUT_DIR / "d4_extended_policy_summary.csv",
        index=False,
    )

    comparison_summary.to_csv(
        OUTPUT_DIR / "d4_horizon_resolution_summary.csv",
        index=False,
    )

    config = {
        "project": "SeismoTwin",
        "experiment": "Targeted D=4 propagation horizon extension",
        "original_horizon": ORIGINAL_HORIZON,
        "extended_horizon": EXTENDED_HORIZON,
        "infectious_duration": TARGET_DURATION,
        "target_scenario_run_pairs": len(targets),
        "policies_including_baseline": len(policies),
        "containment_probabilities": module.CONTAINMENT_PROBABILITIES,
        "random_seed": module.RANDOM_SEED,
        "random_number_generation": (
            "Original simulator module and exact seed, edge-draw, "
            "containment-draw generation order reused."
        ),
        "original_256_step_reproduction_required": True,
        "original_experiment_modified": False,
    }

    with open(
        OUTPUT_DIR / "d4_horizon_extension_config.json",
        "w",
        encoding="utf-8",
    ) as f:
        json.dump(config, f, indent=4)

    print("\n" + "=" * 75)
    print("EXTENSION RESULTS")
    print("=" * 75)

    print("Extended records:", len(extended_1024))
    print(
        "Truncated at 256:",
        int(reproduced_256["horizon_truncated"].sum()),
    )
    print(
        "Truncated at 1024:",
        int(extended_1024["horizon_truncated"].sum()),
    )
    print(
        "Previously truncated trajectories resolved:",
        int(comparison["resolved_at_1024"].sum()),
    )
    print(
        "Mean additional affected buildings:",
        round(
            float(comparison["additional_affected_buildings"].mean()),
            4,
        ),
    )
    print(
        "Maximum additional affected buildings:",
        int(comparison["additional_affected_buildings"].max()),
    )

    print("\nEXTENDED POLICY SUMMARY")
    print(summary.round(5).to_string(index=False))

    if extended_1024["horizon_truncated"].any():
        print(
            "\nWARNING: Some trajectories remain active at 1024 steps. "
            "A further extension will be required."
        )
    else:
        print("\nAll targeted trajectories extinguished by 1024 steps.")

    print("\nOutput directory:")
    print(OUTPUT_DIR)

    print("\nTARGETED D=4 HORIZON EXTENSION: COMPLETED")


if __name__ == "__main__":
    main()
