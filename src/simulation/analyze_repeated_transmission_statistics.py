
from pathlib import Path
import json
import numpy as np
import pandas as pd


# ============================================================
# CONFIGURATION
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

INPUT_FILE = (
    PROJECT_ROOT
    / "experiments"
    / "repeated_transmission_sensitivity_horizon_extension"
    / "corrected_complete_results"
    / "horizon_corrected_run_metrics.csv"
)

OUTPUT_DIR = (
    PROJECT_ROOT
    / "experiments"
    / "repeated_transmission_statistics"
)

BOOTSTRAP_REPLICATES = 5000
CONFIDENCE_LEVEL = 0.95
RANDOM_SEED = 20261130

REFERENCE_STRATEGY = "highest_spatial_degree"

COMPETING_STRATEGIES = [
    "random",
    "highest_uncertainty",
    "uncertainty_x_connectivity",
    "voi_unweighted_q75",
    "voi_spatial_weighted_q75",
]

DURATIONS = [1, 2, 4]
ALLOCATIONS = ["global", "region_stratified"]
BUDGETS = [0.01, 0.05, 0.10]
CONTAINMENT_PROBABILITIES = [0.30, 0.50, 0.70, 0.90]

METRICS = [
    "relative_impact_reduction",
    "absolute_impact_reduction",
]

PAIR_KEYS = [
    "scenario_id",
    "run",
    "containment_success_probability",
    "infectious_duration",
    "allocation",
    "budget_fraction",
]


# ============================================================
# VALIDATION
# ============================================================

def require(condition, message):
    if not condition:
        raise ValueError(message)


def load_data():
    require(INPUT_FILE.exists(), f"Input file missing: {INPUT_FILE}")

    df = pd.read_csv(INPUT_FILE)

    required_columns = set(
        PAIR_KEYS
        + [
            "strategy",
            "policy_id",
            "relative_impact_reduction",
            "absolute_impact_reduction",
            "horizon_truncated",
        ]
    )

    missing = required_columns - set(df.columns)

    require(
        not missing,
        f"Missing required columns: {sorted(missing)}",
    )

    require(len(df) == 79920, f"Unexpected record count: {len(df)}")

    require(
        set(df["infectious_duration"].unique()) == set(DURATIONS),
        "Unexpected infectious durations.",
    )

    require(
        set(df["containment_success_probability"].unique())
        == set(CONTAINMENT_PROBABILITIES),
        "Unexpected containment probabilities.",
    )

    require(
        df["horizon_truncated"].sum() == 0,
        "Horizon-truncated records remain in the corrected dataset.",
    )

    require(
        df["relative_impact_reduction"].notna().all(),
        "Missing relative impact reduction values.",
    )

    require(
        df["absolute_impact_reduction"].notna().all(),
        "Missing absolute impact reduction values.",
    )

    print("Input validation: PASSED")
    print("Records:", len(df))
    print("Scenarios:", df["scenario_id"].nunique())
    print("Policies:", df["policy_id"].nunique())
    print("Horizon truncation:", int(df["horizon_truncated"].sum()))

    return df


# ============================================================
# BUILD PAIRED CONTRASTS
# ============================================================

def build_duration_contrasts(df, duration, metric):
    duration_df = df[
        df["infectious_duration"] == duration
    ].copy()

    require(
        duration_df["scenario_id"].nunique() == 9,
        f"Duration {duration}: expected 9 scenarios.",
    )

    require(
        duration_df.groupby("scenario_id")["run"].nunique().eq(20).all(),
        f"Duration {duration}: expected 20 runs per scenario.",
    )

    contrasts = {}
    metadata = []

    comparison_number = 0

    for q in CONTAINMENT_PROBABILITIES:
        for allocation in ALLOCATIONS:
            for budget in BUDGETS:

                condition = duration_df[
                    (duration_df["containment_success_probability"] == q)
                    & (duration_df["allocation"] == allocation)
                    & (duration_df["budget_fraction"] == budget)
                ].copy()

                expected_strategies = [
                    REFERENCE_STRATEGY
                ] + COMPETING_STRATEGIES

                condition = condition[
                    condition["strategy"].isin(expected_strategies)
                ]

                # Every strategy must have one record per scenario/run.
                duplicate_check = condition.duplicated(
                    ["scenario_id", "run", "strategy"]
                )

                require(
                    not duplicate_check.any(),
                    f"Duplicate paired records: D={duration}, q={q}, "
                    f"allocation={allocation}, budget={budget}",
                )

                pivot = condition.pivot(
                    index=["scenario_id", "run"],
                    columns="strategy",
                    values=metric,
                )

                require(
                    set(pivot.columns) == set(expected_strategies),
                    f"Missing strategies in D={duration}, q={q}, "
                    f"allocation={allocation}, budget={budget}",
                )

                require(
                    len(pivot) == 180,
                    f"Expected 180 paired runs; got {len(pivot)}.",
                )

                require(
                    not pivot.isna().any().any(),
                    "Missing values in paired strategy records.",
                )

                for competitor in COMPETING_STRATEGIES:
                    comparison_number += 1

                    comparison_id = (
                        f"D{duration}_q{q:.2f}_{allocation}_"
                        f"B{budget:.2f}_{competitor}"
                    )

                    difference = (
                        pivot[REFERENCE_STRATEGY]
                        - pivot[competitor]
                    )

                    contrasts[comparison_id] = difference

                    metadata.append({
                        "comparison_id": comparison_id,
                        "infectious_duration": duration,
                        "containment_success_probability": q,
                        "allocation": allocation,
                        "budget_fraction": budget,
                        "reference_strategy": REFERENCE_STRATEGY,
                        "competitor_strategy": competitor,
                        "paired_runs": len(difference),
                    })

    require(
        len(contrasts) == 120,
        f"Expected 120 contrasts for D={duration}; got {len(contrasts)}.",
    )

    contrast_df = pd.DataFrame(contrasts)

    require(
        contrast_df.shape == (180, 120),
        f"Unexpected contrast matrix shape: {contrast_df.shape}",
    )

    require(
        contrast_df.index.is_unique,
        "Paired scenario/run index is not unique.",
    )

    print(
        f"D={duration}: constructed {contrast_df.shape[1]} contrasts "
        f"across {contrast_df.shape[0]} paired runs."
    )

    return contrast_df, pd.DataFrame(metadata)


# ============================================================
# STRATIFIED MAX-T BOOTSTRAP
# ============================================================

def stratified_max_t(contrast_df, duration, metric, rng):
    """
    Resample 20 runs independently within each of the nine scenarios.

    The same bootstrap resample is used for all 120 contrasts,
    preserving their dependence for the max-T adjustment.
    """

    values = contrast_df.to_numpy(dtype=float)

    scenario_values = contrast_df.index.get_level_values(
        "scenario_id"
    )

    scenarios = sorted(scenario_values.unique())

    scenario_positions = {
        scenario: np.flatnonzero(scenario_values == scenario)
        for scenario in scenarios
    }

    require(
        len(scenarios) == 9,
        "Expected exactly nine scenario groups.",
    )

    for scenario, positions in scenario_positions.items():
        require(
            len(positions) == 20,
            f"Scenario {scenario} does not have 20 paired runs.",
        )

    point_estimates = values.mean(axis=0)

    bootstrap_means = np.empty(
        (BOOTSTRAP_REPLICATES, values.shape[1]),
        dtype=float,
    )

    # One resampling scheme per replicate, shared across contrasts.
    for b in range(BOOTSTRAP_REPLICATES):
        sampled_positions = []

        for scenario in scenarios:
            positions = scenario_positions[scenario]

            sampled = rng.choice(
                positions,
                size=len(positions),
                replace=True,
            )

            sampled_positions.extend(sampled.tolist())

        bootstrap_means[b] = values[
            sampled_positions
        ].mean(axis=0)

    standard_errors = bootstrap_means.std(
        axis=0,
        ddof=1,
    )

    require(
        np.isfinite(standard_errors).all(),
        "Non-finite bootstrap standard errors.",
    )

    require(
        (standard_errors > 0).all(),
        "Zero bootstrap standard error encountered.",
    )

    standardized_deviations = (
        bootstrap_means - point_estimates
    ) / standard_errors

    max_t_statistics = np.max(
        np.abs(standardized_deviations),
        axis=1,
    )

    critical_value = float(
        np.quantile(
            max_t_statistics,
            CONFIDENCE_LEVEL,
            method="higher",
        )
    )

    lower = point_estimates - critical_value * standard_errors
    upper = point_estimates + critical_value * standard_errors

    # Ordinary paired-run sign frequency, descriptive only.
    positive_fractions = (values > 0).mean(axis=0)

    summary = pd.DataFrame({
        "comparison_id": contrast_df.columns,
        "infectious_duration": duration,
        "metric": metric,
        "mean_paired_difference": point_estimates,
        "bootstrap_standard_error": standard_errors,
        "simultaneous_ci95_lower": lower,
        "simultaneous_ci95_upper": upper,
        "positive_paired_difference_fraction": positive_fractions,
        "max_t_critical_value": critical_value,
        "bootstrap_replicates": BOOTSTRAP_REPLICATES,
        "family_size": values.shape[1],
        "familywise_confidence_level": CONFIDENCE_LEVEL,
    })

    summary["simultaneous_interval_above_zero"] = (
        summary["simultaneous_ci95_lower"] > 0
    )

    summary["simultaneous_interval_below_zero"] = (
        summary["simultaneous_ci95_upper"] < 0
    )

    summary["simultaneous_interval_includes_zero"] = (
        (summary["simultaneous_ci95_lower"] <= 0)
        & (summary["simultaneous_ci95_upper"] >= 0)
    )

    return summary, critical_value


# ============================================================
# MAIN
# ============================================================

def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    df = load_data()

    rng = np.random.default_rng(RANDOM_SEED)

    all_summaries = []
    all_metadata = []

    for duration in DURATIONS:
        for metric in METRICS:

            print("\n" + "=" * 75)
            print(
                f"ANALYSIS: D={duration}, metric={metric}"
            )
            print("=" * 75)

            contrast_df, metadata = build_duration_contrasts(
                df,
                duration,
                metric,
            )

            summary, critical_value = stratified_max_t(
                contrast_df,
                duration,
                metric,
                rng,
            )

            summary = summary.merge(
                metadata,
                on=[
                    "comparison_id",
                    "infectious_duration",
                ],
                how="left",
                validate="one_to_one",
            )

            all_summaries.append(summary)
            all_metadata.append(metadata)

            print("Max-T critical value:", round(critical_value, 4))
            print(
                "Simultaneous intervals above zero:",
                int(summary["simultaneous_interval_above_zero"].sum()),
                "/",
                len(summary),
            )
            print(
                "Simultaneous intervals including zero:",
                int(summary["simultaneous_interval_includes_zero"].sum()),
            )
            print(
                "Simultaneous intervals below zero:",
                int(summary["simultaneous_interval_below_zero"].sum()),
            )

    result = pd.concat(
        all_summaries,
        ignore_index=True,
    )

    result.to_csv(
        OUTPUT_DIR / "repeated_transmission_paired_max_t_results.csv",
        index=False,
    )

    # Compact duration/metric summary.
    family_summary = (
        result.groupby(
            ["infectious_duration", "metric"],
            as_index=False,
        )
        .agg(
            comparisons=("comparison_id", "count"),
            intervals_above_zero=(
                "simultaneous_interval_above_zero",
                "sum",
            ),
            intervals_including_zero=(
                "simultaneous_interval_includes_zero",
                "sum",
            ),
            intervals_below_zero=(
                "simultaneous_interval_below_zero",
                "sum",
            ),
            mean_paired_difference=(
                "mean_paired_difference",
                "mean",
            ),
        )
    )

    family_summary.to_csv(
        OUTPUT_DIR / "repeated_transmission_max_t_family_summary.csv",
        index=False,
    )

    # Save a compact report.
    report_path = OUTPUT_DIR / "STATISTICAL_ANALYSIS_REPORT.txt"

    with open(report_path, "w", encoding="utf-8") as f:
        f.write("REPEATED-TRANSMISSION STATISTICAL ROBUSTNESS\n")
        f.write("=" * 75 + "\n\n")

        f.write(f"Input records: {len(df)}\n")
        f.write(f"Bootstrap replicates: {BOOTSTRAP_REPLICATES}\n")
        f.write(f"Confidence level: {CONFIDENCE_LEVEL}\n")
        f.write("Bootstrap: stratified by scenario, paired across policies\n")
        f.write("Multiple comparison method: max-T\n")
        f.write("Comparison family: 120 contrasts per duration and metric\n")
        f.write("Horizon-truncated records: 0\n\n")

        f.write(family_summary.to_string(index=False))
        f.write("\n\n")

        for duration in DURATIONS:
            for metric in METRICS:
                subset = result[
                    (result["infectious_duration"] == duration)
                    & (result["metric"] == metric)
                ]

                f.write(
                    f"\nD={duration}, metric={metric}\n"
                )

                f.write(
                    "Highest-degree intervals above zero: "
                    f"{subset['simultaneous_interval_above_zero'].sum()}/"
                    f"{len(subset)}\n"
                )

                f.write(
                    "Mean paired difference: "
                    f"{subset['mean_paired_difference'].mean():.6f}\n"
                )

    config = {
        "project": "SeismoTwin",
        "analysis": "Repeated-transmission paired max-T bootstrap",
        "input": str(INPUT_FILE),
        "output_directory": str(OUTPUT_DIR),
        "records": len(df),
        "durations": DURATIONS,
        "scenarios": int(df["scenario_id"].nunique()),
        "runs_per_scenario": 20,
        "containment_probabilities": CONTAINMENT_PROBABILITIES,
        "reference_strategy": REFERENCE_STRATEGY,
        "competitors": COMPETING_STRATEGIES,
        "allocations": ALLOCATIONS,
        "budgets": BUDGETS,
        "metrics": METRICS,
        "bootstrap_replicates": BOOTSTRAP_REPLICATES,
        "confidence_level": CONFIDENCE_LEVEL,
        "method": (
            "Scenario-stratified paired bootstrap with a shared "
            "resampling scheme and max-T simultaneous intervals."
        ),
        "random_seed": RANDOM_SEED,
        "horizon_truncated_records": int(
            df["horizon_truncated"].sum()
        ),
        "limitations": [
            "Inference is conditional on the simulated graph and propagation model.",
            "Bootstrap uncertainty does not represent physical-model uncertainty.",
            "The nine simulated scenarios are treated as fixed strata.",
            "The max-T adjustment is applied separately for each duration and metric.",
            "Results do not establish real-world earthquake risk reduction.",
        ],
    }

    with open(
        OUTPUT_DIR / "repeated_transmission_statistics_config.json",
        "w",
        encoding="utf-8",
    ) as f:
        json.dump(config, f, indent=2)

    print("\n" + "=" * 75)
    print("REPEATED-TRANSMISSION STATISTICAL ANALYSIS: PASSED")
    print("=" * 75)
    print("Output directory:", OUTPUT_DIR)
    print("Files created:")
    print("- repeated_transmission_paired_max_t_results.csv")
    print("- repeated_transmission_max_t_family_summary.csv")
    print("- STATISTICAL_ANALYSIS_REPORT.txt")
    print("- repeated_transmission_statistics_config.json")


if __name__ == "__main__":
    main()
