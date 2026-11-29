from pathlib import Path
import json

import numpy as np
import pandas as pd


# ============================================================
# 1. CONFIGURATION
# ============================================================

ROOT = Path(__file__).resolve().parents[2]

INPUT_PATH = (
    ROOT / "experiments"
    / "containment_sensitivity"
    / "containment_sensitivity_run_metrics.csv"
)

OUTPUT_DIR = (
    ROOT / "experiments"
    / "containment_sensitivity_statistics"
)

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

CONTAINMENT_PROBABILITIES = [0.30, 0.50, 0.70, 0.90]

ALLOCATIONS = ["global", "region_stratified"]

BUDGETS = [0.01, 0.05, 0.10]

STRATEGIES = [
    "random",
    "highest_uncertainty",
    "highest_spatial_degree",
    "uncertainty_x_connectivity",
    "voi_unweighted_q75",
    "voi_spatial_weighted_q75",
]

REFERENCE_STRATEGY = "highest_spatial_degree"

EXPECTED_SCENARIOS = 9
EXPECTED_RUNS_PER_SCENARIO = 20

BOOTSTRAP_REPLICATES = 5000
BOOTSTRAP_SEED = 20261130

CONFIDENCE_LEVEL = 0.95


# ============================================================
# 2. VALIDATION
# ============================================================

def require(condition, message):
    if not condition:
        raise ValueError(message)


def load_and_validate():
    print("\n[1/7] Loading and validating sensitivity results...")

    require(
        INPUT_PATH.exists(),
        f"Missing input file: {INPUT_PATH}",
    )

    df = pd.read_csv(INPUT_PATH)

    required = [
        "scenario_id",
        "seed_fraction",
        "transmission_probability",
        "run",
        "containment_success_probability",
        "policy_id",
        "strategy",
        "allocation",
        "budget_fraction",
        "affected_buildings",
        "baseline_affected_buildings",
        "absolute_impact_reduction",
        "relative_impact_reduction",
        "horizon_truncated",
    ]

    for column in required:
        require(
            column in df.columns,
            f"Missing required column: {column}",
        )

    require(
        len(df) == (
            len(CONTAINMENT_PROBABILITIES)
            * EXPECTED_SCENARIOS
            * EXPECTED_RUNS_PER_SCENARIO
            * (1 + len(STRATEGIES) * len(ALLOCATIONS) * len(BUDGETS))
        ),
        f"Unexpected row count: {len(df)}",
    )

    require(
        df["policy_id"].notna().all(),
        "Missing policy IDs.",
    )

    require(
        df["scenario_id"].notna().all(),
        "Missing scenario IDs.",
    )

    numeric_columns = [
        "run",
        "containment_success_probability",
        "budget_fraction",
        "affected_buildings",
        "baseline_affected_buildings",
        "absolute_impact_reduction",
        "relative_impact_reduction",
    ]

    for column in numeric_columns:
        df[column] = pd.to_numeric(
            df[column],
            errors="coerce",
        )

        require(
            df[column].notna().all(),
            f"Invalid numeric values in {column}.",
        )

        require(
            np.isfinite(df[column].to_numpy(dtype=float)).all(),
            f"Non-finite values in {column}.",
        )

    require(
        set(df["containment_success_probability"].unique())
        == set(CONTAINMENT_PROBABILITIES),
        "Unexpected containment probabilities.",
    )

    require(
        set(df["strategy"].unique())
        == set(STRATEGIES + ["no_inspection"]),
        "Unexpected strategy labels.",
    )

    require(
        set(df["allocation"].unique())
        == set(ALLOCATIONS + ["none"]),
        "Unexpected allocation labels.",
    )

    require(
        df["horizon_truncated"].astype(bool).sum() == 0,
        "Some trajectories are horizon-truncated. Resolve that first.",
    )

    keys = [
        "containment_success_probability",
        "scenario_id",
        "run",
        "policy_id",
    ]

    require(
        not df.duplicated(keys).any(),
        "Duplicate policy/scenario/run records detected.",
    )

    print("Rows:", len(df))
    print("Scenarios:", df["scenario_id"].nunique())
    print("Containment probabilities:", sorted(
        df["containment_success_probability"].unique()
    ))
    print("Input validation: PASSED")

    return df


# ============================================================
# 3. VERIFY PAIRED BASELINES AND REDUCTIONS
# ============================================================

def validate_paired_data(df):
    print("\n[2/7] Validating paired simulation records...")

    baseline = df[
        df["strategy"] == "no_inspection"
    ].copy()

    intervention = df[
        df["strategy"] != "no_inspection"
    ].copy()

    baseline_keys = [
        "containment_success_probability",
        "scenario_id",
        "run",
    ]

    baseline_counts = baseline.groupby(
        baseline_keys
    ).size()

    require(
        baseline_counts.eq(1).all(),
        "Expected exactly one baseline per q/scenario/run.",
    )

    require(
        len(baseline) == (
            len(CONTAINMENT_PROBABILITIES)
            * EXPECTED_SCENARIOS
            * EXPECTED_RUNS_PER_SCENARIO
        ),
        "Unexpected baseline record count.",
    )

    baseline_values = baseline[
        baseline_keys + ["affected_buildings"]
    ].rename(
        columns={
            "affected_buildings": "_verified_baseline"
        }
    )

    paired = intervention.merge(
        baseline_values,
        on=baseline_keys,
        how="left",
        validate="many_to_one",
    )

    require(
        paired["_verified_baseline"].notna().all(),
        "Some intervention records lack a paired baseline.",
    )

    baseline_match = np.isclose(
        paired["baseline_affected_buildings"],
        paired["_verified_baseline"],
    )

    require(
        baseline_match.all(),
        "Stored baseline counts do not match paired baseline records.",
    )

    expected_absolute = (
        paired["_verified_baseline"]
        - paired["affected_buildings"]
    )

    absolute_match = np.isclose(
        paired["absolute_impact_reduction"],
        expected_absolute,
    )

    require(
        absolute_match.all(),
        "Absolute reduction calculation is inconsistent.",
    )

    expected_relative = (
        expected_absolute
        / paired["_verified_baseline"].replace(0, np.nan)
    ).fillna(0.0)

    relative_match = np.isclose(
        paired["relative_impact_reduction"],
        expected_relative,
    )

    require(
        relative_match.all(),
        "Relative reduction calculation is inconsistent.",
    )

    expected_policy_runs = (
        len(CONTAINMENT_PROBABILITIES)
        * EXPECTED_SCENARIOS
        * EXPECTED_RUNS_PER_SCENARIO
        * len(STRATEGIES)
        * len(ALLOCATIONS)
        * len(BUDGETS)
    )

    require(
        len(paired) == expected_policy_runs,
        "Unexpected intervention record count.",
    )

    print("Baseline pairing: PASSED")
    print("Absolute reduction verification: PASSED")
    print("Relative reduction verification: PASSED")

    return paired


# ============================================================
# 4. STRATIFIED BOOTSTRAP CONFIDENCE INTERVAL
# ============================================================

def bootstrap_mean_ci(
    frame,
    value_column,
    rng,
):
    """
    Resample runs with replacement independently within each
    scenario. This preserves the scenario composition while
    estimating uncertainty across the paired Monte Carlo runs.
    """

    matrix = (
        frame.pivot(
            index="scenario_id",
            columns="run",
            values=value_column,
        )
        .sort_index()
        .sort_index(axis=1)
    )

    require(
        matrix.shape == (
            EXPECTED_SCENARIOS,
            EXPECTED_RUNS_PER_SCENARIO,
        ),
        (
            f"Unexpected bootstrap matrix shape for {value_column}: "
            f"{matrix.shape}"
        ),
    )

    values = matrix.to_numpy(dtype=np.float64)

    require(
        np.isfinite(values).all(),
        f"Non-finite bootstrap input: {value_column}",
    )

    scenario_count, run_count = values.shape

    sampled_indices = rng.integers(
        0,
        run_count,
        size=(
            BOOTSTRAP_REPLICATES,
            scenario_count,
            run_count,
        ),
    )

    scenario_indices = np.arange(
        scenario_count
    )[None, :, None]

    sampled_values = values[
        scenario_indices,
        sampled_indices,
    ]

    bootstrap_means = sampled_values.mean(
        axis=(1, 2)
    )

    alpha = 1.0 - CONFIDENCE_LEVEL

    lower = float(
        np.quantile(
            bootstrap_means,
            alpha / 2,
        )
    )

    upper = float(
        np.quantile(
            bootstrap_means,
            1 - alpha / 2,
        )
    )

    return lower, upper


# ============================================================
# 5. POLICY-LEVEL CONFIDENCE INTERVALS
# ============================================================

def build_policy_statistics(paired):
    print("\n[3/7] Computing policy confidence intervals...")

    rng = np.random.default_rng(
        BOOTSTRAP_SEED
    )

    group_columns = [
        "containment_success_probability",
        "allocation",
        "budget_fraction",
        "strategy",
    ]

    records = []

    for group_key, group in paired.groupby(
        group_columns,
        sort=True,
    ):
        q, allocation, budget, strategy = group_key

        require(
            len(group) == (
                EXPECTED_SCENARIOS
                * EXPECTED_RUNS_PER_SCENARIO
            ),
            f"Unexpected run count for {group_key}.",
        )

        abs_ci = bootstrap_mean_ci(
            group,
            "absolute_impact_reduction",
            rng,
        )

        rel_ci = bootstrap_mean_ci(
            group,
            "relative_impact_reduction",
            rng,
        )

        records.append({
            "containment_success_probability": q,
            "allocation": allocation,
            "budget_fraction": budget,
            "strategy": strategy,
            "paired_runs": len(group),
            "mean_affected_buildings":
                group["affected_buildings"].mean(),
            "mean_absolute_reduction":
                group["absolute_impact_reduction"].mean(),
            "absolute_reduction_ci95_lower": abs_ci[0],
            "absolute_reduction_ci95_upper": abs_ci[1],
            "mean_relative_reduction":
                group["relative_impact_reduction"].mean(),
            "relative_reduction_ci95_lower": rel_ci[0],
            "relative_reduction_ci95_upper": rel_ci[1],
            "std_relative_reduction":
                group["relative_impact_reduction"].std(),
            "fraction_of_runs_with_positive_reduction":
                (
                    group["relative_impact_reduction"] > 0
                ).mean(),
        })

    result = pd.DataFrame(records)

    require(
        len(result) == (
            len(CONTAINMENT_PROBABILITIES)
            * len(ALLOCATIONS)
            * len(BUDGETS)
            * len(STRATEGIES)
        ),
        "Unexpected policy statistics row count.",
    )

    return result


# ============================================================
# 6. PAIRED STRATEGY COMPARISONS
# ============================================================

def build_pairwise_comparisons(paired):
    print("\n[4/7] Comparing spatial-degree policy with alternatives...")

    rng = np.random.default_rng(
        BOOTSTRAP_SEED + 1
    )

    records = []

    comparison_columns = [
        "containment_success_probability",
        "allocation",
        "budget_fraction",
    ]

    for group_key, group in paired.groupby(
        comparison_columns,
        sort=True,
    ):
        q, allocation, budget = group_key

        reference = group[
            group["strategy"] == REFERENCE_STRATEGY
        ][
            [
                "scenario_id",
                "run",
                "relative_impact_reduction",
                "absolute_impact_reduction",
            ]
        ].rename(
            columns={
                "relative_impact_reduction": "_reference_relative",
                "absolute_impact_reduction": "_reference_absolute",
            }
        )

        require(
            len(reference) == (
                EXPECTED_SCENARIOS
                * EXPECTED_RUNS_PER_SCENARIO
            ),
            f"Reference strategy run count mismatch: {group_key}",
        )

        for comparator in STRATEGIES:
            if comparator == REFERENCE_STRATEGY:
                continue

            other = group[
                group["strategy"] == comparator
            ][
                [
                    "scenario_id",
                    "run",
                    "relative_impact_reduction",
                    "absolute_impact_reduction",
                ]
            ].rename(
                columns={
                    "relative_impact_reduction": "_other_relative",
                    "absolute_impact_reduction": "_other_absolute",
                }
            )

            merged = reference.merge(
                other,
                on=["scenario_id", "run"],
                how="inner",
                validate="one_to_one",
            )

            require(
                len(merged) == (
                    EXPECTED_SCENARIOS
                    * EXPECTED_RUNS_PER_SCENARIO
                ),
                f"Paired comparison incomplete: {comparator}",
            )

            merged["relative_difference"] = (
                merged["_reference_relative"]
                - merged["_other_relative"]
            )

            merged["absolute_difference"] = (
                merged["_reference_absolute"]
                - merged["_other_absolute"]
            )

            relative_ci = bootstrap_mean_ci(
                merged.rename(
                    columns={
                        "relative_difference":
                            "_bootstrap_relative_difference"
                    }
                ),
                "_bootstrap_relative_difference",
                rng,
            )

            absolute_ci = bootstrap_mean_ci(
                merged.rename(
                    columns={
                        "absolute_difference":
                            "_bootstrap_absolute_difference"
                    }
                ),
                "_bootstrap_absolute_difference",
                rng,
            )

            scenario_means = (
                merged.groupby("scenario_id")[
                    "relative_difference"
                ].mean()
            )

            records.append({
                "containment_success_probability": q,
                "allocation": allocation,
                "budget_fraction": budget,
                "reference_strategy": REFERENCE_STRATEGY,
                "comparator_strategy": comparator,
                "paired_runs": len(merged),
                "mean_relative_reduction_difference":
                    merged["relative_difference"].mean(),
                "relative_difference_ci95_lower":
                    relative_ci[0],
                "relative_difference_ci95_upper":
                    relative_ci[1],
                "mean_absolute_reduction_difference":
                    merged["absolute_difference"].mean(),
                "absolute_difference_ci95_lower":
                    absolute_ci[0],
                "absolute_difference_ci95_upper":
                    absolute_ci[1],
                "scenarios_favouring_reference":
                    int((scenario_means > 0).sum()),
                "scenarios_favouring_comparator":
                    int((scenario_means < 0).sum()),
                "scenarios_tied":
                    int(np.isclose(scenario_means, 0).sum()),
                "fraction_of_paired_runs_reference_better":
                    (
                        merged["relative_difference"] > 0
                    ).mean(),
                "fraction_of_paired_runs_comparator_better":
                    (
                        merged["relative_difference"] < 0
                    ).mean(),
                "fraction_of_paired_runs_tied":
                    np.isclose(
                        merged["relative_difference"],
                        0,
                    ).mean(),
            })

    return pd.DataFrame(records)


# ============================================================
# 7. SCENARIO CONSISTENCY AND RUN-LEVEL WINS
# ============================================================

def build_scenario_statistics(paired):
    print("\n[5/7] Measuring scenario consistency...")

    scenario = (
        paired.groupby(
            [
                "containment_success_probability",
                "scenario_id",
                "seed_fraction",
                "transmission_probability",
                "allocation",
                "budget_fraction",
                "strategy",
            ],
            as_index=False,
        )
        .agg(
            mean_relative_reduction=(
                "relative_impact_reduction",
                "mean",
            ),
            mean_absolute_reduction=(
                "absolute_impact_reduction",
                "mean",
            ),
            mean_affected_buildings=(
                "affected_buildings",
                "mean",
            ),
            runs=("run", "count"),
        )
    )

    require(
        scenario["runs"].eq(
            EXPECTED_RUNS_PER_SCENARIO
        ).all(),
        "Scenario-level run count mismatch.",
    )

    scenario["scenario_rank"] = (
        scenario.groupby(
            [
                "containment_success_probability",
                "scenario_id",
                "allocation",
                "budget_fraction",
            ]
        )["mean_relative_reduction"]
        .rank(
            method="min",
            ascending=False,
        )
    )

    return scenario


def build_win_statistics(paired):
    print("\n[6/7] Counting paired run-level and scenario-level wins...")

    condition_columns = [
        "containment_success_probability",
        "allocation",
        "budget_fraction",
    ]

    # --------------------------------------------------------
    # A. Run-level wins
    # --------------------------------------------------------

    run_wide = paired.pivot(
        index=condition_columns + ["scenario_id", "run"],
        columns="strategy",
        values="relative_impact_reduction",
    ).reset_index()

    require(
        run_wide[STRATEGIES].notna().all().all(),
        "Missing strategies in run-level win matrix.",
    )

    records = []

    for condition, group in run_wide.groupby(
        condition_columns,
        sort=True,
    ):
        q, allocation, budget = condition

        values = group[STRATEGIES].to_numpy(
            dtype=np.float64,
        )

        maximum = values.max(axis=1)

        winners = np.isclose(
            values,
            maximum[:, None],
            atol=1e-12,
            rtol=0,
        )

        opportunities = len(group)

        for index, strategy in enumerate(STRATEGIES):
            records.append({
                "level": "paired_run",
                "containment_success_probability": q,
                "allocation": allocation,
                "budget_fraction": budget,
                "strategy": strategy,
                "opportunities": opportunities,
                "wins": int(winners[:, index].sum()),
                "fractional_wins": float(
                    (
                        winners[:, index]
                        / winners.sum(axis=1)
                    ).sum()
                ),
                "win_fraction": float(
                    winners[:, index].mean()
                ),
            })

    # --------------------------------------------------------
    # B. Scenario-mean wins
    # --------------------------------------------------------

    scenario_means = (
        paired.groupby(
            condition_columns + [
                "scenario_id",
                "strategy",
            ],
            as_index=False,
        )["relative_impact_reduction"]
        .mean()
    )

    scenario_wide = scenario_means.pivot(
        index=condition_columns + ["scenario_id"],
        columns="strategy",
        values="relative_impact_reduction",
    ).reset_index()

    require(
        scenario_wide[STRATEGIES].notna().all().all(),
        "Missing strategies in scenario-level win matrix.",
    )

    for condition, group in scenario_wide.groupby(
        condition_columns,
        sort=True,
    ):
        q, allocation, budget = condition

        values = group[STRATEGIES].to_numpy(
            dtype=np.float64,
        )

        maximum = values.max(axis=1)

        winners = np.isclose(
            values,
            maximum[:, None],
            atol=1e-12,
            rtol=0,
        )

        opportunities = len(group)

        require(
            opportunities == EXPECTED_SCENARIOS,
            "Unexpected scenario count in win analysis.",
        )

        for index, strategy in enumerate(STRATEGIES):
            records.append({
                "level": "scenario_mean",
                "containment_success_probability": q,
                "allocation": allocation,
                "budget_fraction": budget,
                "strategy": strategy,
                "opportunities": opportunities,
                "wins": int(winners[:, index].sum()),
                "fractional_wins": float(
                    (
                        winners[:, index]
                        / winners.sum(axis=1)
                    ).sum()
                ),
                "win_fraction": float(
                    winners[:, index].mean()
                ),
            })

    result = pd.DataFrame(records)

    expected_rows = (
        len(CONTAINMENT_PROBABILITIES)
        * len(ALLOCATIONS)
        * len(BUDGETS)
        * len(STRATEGIES)
        * 2
    )

    require(
        len(result) == expected_rows,
        "Unexpected win statistics row count.",
    )

    return result


# ============================================================
# 8. SAVE OUTPUTS
# ============================================================

def save_outputs(
    policy_statistics,
    pairwise,
    scenario_statistics,
    wins,
):
    print("\n[7/7] Saving statistical analysis...")

    outputs = {
        "containment_policy_confidence_intervals.csv":
            policy_statistics,
        "containment_paired_strategy_comparisons.csv":
            pairwise,
        "containment_scenario_consistency.csv":
            scenario_statistics,
        "containment_strategy_win_counts.csv":
            wins,
    }

    for filename, frame in outputs.items():
        path = OUTPUT_DIR / filename

        frame.to_csv(
            path,
            index=False,
        )

        print("Saved:", path.name)

    config = {
        "project": "SeismoTwin",
        "analysis": "Paired statistical analysis of containment sensitivity",
        "input": str(INPUT_PATH),
        "output_directory": str(OUTPUT_DIR),
        "reference_strategy": REFERENCE_STRATEGY,
        "bootstrap_method": (
            "Stratified bootstrap: resample runs with replacement "
            "within each of the nine scenarios."
        ),
        "bootstrap_replicates": BOOTSTRAP_REPLICATES,
        "confidence_level": CONFIDENCE_LEVEL,
        "bootstrap_seed": BOOTSTRAP_SEED,
        "expected_scenarios": EXPECTED_SCENARIOS,
        "runs_per_scenario": EXPECTED_RUNS_PER_SCENARIO,
        "interpretation": [
            "Confidence intervals quantify Monte Carlo uncertainty under the simulated scenarios.",
            "They do not validate the physical realism of the graph or propagation model.",
            "Paired differences use identical scenario/run conditions.",
            "A confidence interval crossing zero indicates that the estimated difference is inconclusive at this interval level.",
            "The comparisons are exploratory and are not adjusted for multiple comparisons.",
            "Scenario consistency is reported separately from pooled averages.",
        ],
    }

    with open(
        OUTPUT_DIR / "containment_statistics_config.json",
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(
            config,
            file,
            indent=4,
        )


# ============================================================
# 9. PRINT IMPORTANT RESULTS
# ============================================================

def print_report(
    policy_statistics,
    pairwise,
    scenario_statistics,
    wins,
):
    print("\n" + "=" * 110)
    print("SEISMOTWIN: PAIRED CONTAINMENT STATISTICAL VALIDATION")
    print("=" * 110)

    print("\nHIGHEST SPATIAL DEGREE POLICY")

    reference = policy_statistics[
        policy_statistics["strategy"] == REFERENCE_STRATEGY
    ].sort_values(
        [
            "containment_success_probability",
            "allocation",
            "budget_fraction",
        ]
    )

    print(
        reference[
            [
                "containment_success_probability",
                "allocation",
                "budget_fraction",
                "mean_relative_reduction",
                "relative_reduction_ci95_lower",
                "relative_reduction_ci95_upper",
            ]
        ].round(4).to_string(index=False)
    )

    print("\nPAIRED COMPARISONS AGAINST ALTERNATIVES")

    print(
        pairwise[
            [
                "containment_success_probability",
                "allocation",
                "budget_fraction",
                "comparator_strategy",
                "mean_relative_reduction_difference",
                "relative_difference_ci95_lower",
                "relative_difference_ci95_upper",
                "scenarios_favouring_reference",
                "scenarios_favouring_comparator",
            ]
        ].round(4).to_string(index=False)
    )

    print("\nSCENARIO-LEVEL WIN COUNTS")

    print(
        wins[
            wins["level"] == "scenario_mean"
        ].sort_values(
            "fractional_wins",
            ascending=False,
        ).to_string(index=False)
    )

    print("\nREFERENCE STRATEGY SCENARIO CONSISTENCY")

    reference_scenarios = scenario_statistics[
        scenario_statistics["strategy"] == REFERENCE_STRATEGY
    ]

    consistency = (
        reference_scenarios.groupby(
            [
                "containment_success_probability",
                "allocation",
                "budget_fraction",
            ],
            as_index=False,
        )
        .agg(
            scenarios_won=(
                "scenario_rank",
                lambda x: int((x == 1).sum()),
            ),
            scenarios_tested=(
                "scenario_id",
                "count",
            ),
        )
    )

    print(consistency.to_string(index=False))

    print("\nOutput directory:")
    print(OUTPUT_DIR)


# ============================================================
# 10. MAIN
# ============================================================

def main():
    df = load_and_validate()

    paired = validate_paired_data(df)

    policy_statistics = build_policy_statistics(
        paired
    )

    pairwise = build_pairwise_comparisons(
        paired
    )

    scenario_statistics = build_scenario_statistics(
        paired
    )

    wins = build_win_statistics(
        paired
    )

    save_outputs(
        policy_statistics,
        pairwise,
        scenario_statistics,
        wins,
    )

    print_report(
        policy_statistics,
        pairwise,
        scenario_statistics,
        wins,
    )

    print("\nCONTAINMENT STATISTICAL VALIDATION: PASSED")


if __name__ == "__main__":
    main()