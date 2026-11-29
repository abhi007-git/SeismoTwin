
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
    / "containment_sensitivity"
    / "containment_sensitivity_run_metrics.csv"
)

OUTPUT_DIR = (
    PROJECT_ROOT
    / "experiments"
    / "containment_sensitivity_multiple_comparison"
)

BOOTSTRAP_REPLICATES = 5000
RANDOM_SEED = 20261130
CONFIDENCE_LEVEL = 0.95

REFERENCE_STRATEGY = "highest_spatial_degree"

COMPARATORS = [
    "random",
    "highest_uncertainty",
    "uncertainty_x_connectivity",
    "voi_unweighted_q75",
    "voi_spatial_weighted_q75",
]

METRICS = [
    "relative_impact_reduction",
    "absolute_impact_reduction",
]

ALLOCATIONS = ["global", "region_stratified"]
BUDGETS = [0.01, 0.05, 0.10]


# ============================================================
# VALIDATION
# ============================================================

def validate_input(df):
    required = {
        "scenario_id",
        "run",
        "containment_success_probability",
        "strategy",
        "allocation",
        "budget_fraction",
        "relative_impact_reduction",
        "absolute_impact_reduction",
        "horizon_truncated",
        "extinct_by_maximum_horizon",
    }

    missing = required - set(df.columns)

    if missing:
        raise ValueError(
            f"Missing required columns: {sorted(missing)}"
        )

    expected_rows = 4 * 9 * 20 * 37

    if len(df) != expected_rows:
        raise ValueError(
            f"Expected {expected_rows} rows, found {len(df)}"
        )

    key_columns = [
        "containment_success_probability",
        "scenario_id",
        "run",
        "strategy",
        "allocation",
        "budget_fraction",
    ]

    if df.duplicated(key_columns).any():
        raise ValueError("Duplicate policy/run records detected.")

    if df[METRICS].isna().any().any():
        raise ValueError("Missing outcome values detected.")

    if not np.isfinite(df[METRICS].to_numpy()).all():
        raise ValueError("Non-finite outcome values detected.")

    if df["horizon_truncated"].astype(bool).any():
        raise ValueError(
            "Some simulation trajectories were horizon-truncated."
        )

    if not df["extinct_by_maximum_horizon"].astype(bool).all():
        raise ValueError(
            "At least one trajectory did not become extinct."
        )

    if df["scenario_id"].nunique() != 9:
        raise ValueError("Expected exactly nine scenarios.")

    if df["run"].nunique() != 20:
        raise ValueError("Expected exactly 20 runs per scenario.")

    if df["containment_success_probability"].nunique() != 4:
        raise ValueError("Expected four containment probabilities.")

    print("Input validation: PASSED")
    print(f"Rows: {len(df):,}")
    print(f"Scenarios: {df['scenario_id'].nunique()}")
    print(f"Runs per scenario: {df['run'].nunique()}")
    print(f"Policies: {df['policy_id'].nunique()}")


# ============================================================
# BUILD PAIRED CONTRASTS
# ============================================================

def build_paired_contrasts(df):
    contrast_arrays = {metric: [] for metric in METRICS}
    metadata = []

    q_values = sorted(
        df["containment_success_probability"].unique()
    )

    for q in q_values:
        for allocation in ALLOCATIONS:
            for budget in BUDGETS:

                subset = df[
                    (df["containment_success_probability"] == q)
                    & (df["allocation"] == allocation)
                    & (df["budget_fraction"] == budget)
                    & (
                        df["strategy"].isin(
                            [REFERENCE_STRATEGY] + COMPARATORS
                        )
                    )
                ]

                scenarios = sorted(subset["scenario_id"].unique())

                if len(scenarios) != 9:
                    raise ValueError(
                        f"Unexpected scenario count: q={q}, "
                        f"allocation={allocation}, budget={budget}"
                    )

                pivots = {}

                for strategy in [REFERENCE_STRATEGY] + COMPARATORS:
                    strategy_data = subset[
                        subset["strategy"] == strategy
                    ]

                    if len(strategy_data) != 9 * 20:
                        raise ValueError(
                            f"Expected 180 rows for {strategy}; "
                            f"found {len(strategy_data)}"
                        )

                    pivots[strategy] = {}

                    for metric in METRICS:
                        table = strategy_data.pivot(
                            index="scenario_id",
                            columns="run",
                            values=metric,
                        )

                        table = table.reindex(
                            index=scenarios,
                            columns=range(1, 21),
                        )

                        if table.isna().any().any():
                            raise ValueError(
                                "Incomplete paired run data."
                            )

                        pivots[strategy][metric] = table.to_numpy()

                for comparator in COMPARATORS:
                    for metric in METRICS:
                        reference_values = pivots[
                            REFERENCE_STRATEGY
                        ][metric]

                        comparator_values = pivots[
                            comparator
                        ][metric]

                        difference = (
                            reference_values - comparator_values
                        )

                        contrast_arrays[metric].append(difference)

                    metadata.append({
                        "containment_success_probability": q,
                        "allocation": allocation,
                        "budget_fraction": budget,
                        "reference_strategy": REFERENCE_STRATEGY,
                        "comparator_strategy": comparator,
                    })

    for metric in METRICS:
        contrast_arrays[metric] = np.stack(
            contrast_arrays[metric],
            axis=0,
        )

    if len(metadata) != 120:
        raise ValueError(
            f"Expected 120 comparisons, found {len(metadata)}"
        )

    print("Paired contrast construction: PASSED")
    print("Comparison family size: 120")

    return contrast_arrays, metadata


# ============================================================
# STRATIFIED PAIRED MAX-T BOOTSTRAP
# ============================================================

def run_max_t_bootstrap(
    contrast_array,
    metadata,
    metric,
    random_seed,
):
    comparison_count, scenario_count, runs_per_scenario = (
        contrast_array.shape
    )

    estimates = contrast_array.mean(axis=(1, 2))

    rng = np.random.default_rng(random_seed)

    bootstrap_means = np.empty(
        (BOOTSTRAP_REPLICATES, comparison_count),
        dtype=np.float64,
    )

    batch_size = 250

    for start in range(
        0,
        BOOTSTRAP_REPLICATES,
        batch_size,
    ):
        batch_count = min(
            batch_size,
            BOOTSTRAP_REPLICATES - start,
        )

        # Resample runs independently within each scenario.
        # The same sampled run indices are used for every
        # strategy comparison, preserving pairing.
        sampled_indices = rng.integers(
            0,
            runs_per_scenario,
            size=(
                batch_count,
                scenario_count,
                runs_per_scenario,
            ),
        )

        sampled_values = contrast_array[
            :,
            np.arange(scenario_count)[None, :, None],
            sampled_indices,
        ]

        # Shape before mean: comparisons x bootstrap x scenarios x runs
        # Output shape after transpose: bootstrap x comparisons
        batch_means = sampled_values.mean(
            axis=(2, 3)
        ).T

        bootstrap_means[
            start:start + batch_count
        ] = batch_means
    standard_errors = bootstrap_means.std(
        axis=0,
        ddof=1,
    )

    safe_errors = np.where(
        standard_errors > 0,
        standard_errors,
        1.0,
    )

    standardized_deviations = np.abs(
        (bootstrap_means - estimates[None, :])
        / safe_errors[None, :]
    )

    # Maximum absolute studentized deviation across all
    # 120 comparisons for each bootstrap replicate.
    max_statistics = standardized_deviations.max(axis=1)

    critical_value = np.quantile(
        max_statistics,
        CONFIDENCE_LEVEL,
    )

    simultaneous_lower = (
        estimates - critical_value * standard_errors
    )

    simultaneous_upper = (
        estimates + critical_value * standard_errors
    )

    marginal_lower = np.quantile(
        bootstrap_means,
        (1 - CONFIDENCE_LEVEL) / 2,
        axis=0,
    )

    marginal_upper = np.quantile(
        bootstrap_means,
        1 - (1 - CONFIDENCE_LEVEL) / 2,
        axis=0,
    )

    result = pd.DataFrame(metadata)

    result["metric"] = metric
    result["paired_runs"] = scenario_count * runs_per_scenario
    result["mean_difference"] = estimates
    result["bootstrap_standard_error"] = standard_errors

    result["simultaneous_95_lower"] = simultaneous_lower
    result["simultaneous_95_upper"] = simultaneous_upper

    result["marginal_95_lower"] = marginal_lower
    result["marginal_95_upper"] = marginal_upper

    result["max_t_critical_value"] = critical_value

    result["simultaneous_interval_above_zero"] = (
        simultaneous_lower > 0
    )

    result["direction"] = np.where(
        estimates > 0,
        "favours_highest_spatial_degree",
        np.where(
            estimates < 0,
            "favours_comparator",
            "equal_mean",
        ),
    )

    if metric == "relative_impact_reduction":
        for column in [
            "mean_difference",
            "simultaneous_95_lower",
            "simultaneous_95_upper",
            "marginal_95_lower",
            "marginal_95_upper",
        ]:
            result[column + "_percentage_points"] = (
                result[column] * 100
            )

    return result


# ============================================================
# MAIN
# ============================================================

def main():
    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    if not INPUT_FILE.exists():
        raise FileNotFoundError(
            f"Input file not found: {INPUT_FILE}"
        )

    print("\nLoading run-level simulation results...")
    df = pd.read_csv(INPUT_FILE)

    validate_input(df)

    contrast_arrays, metadata = build_paired_contrasts(df)

    summaries = {}

    for index, metric in enumerate(METRICS):
        print(f"\nRunning max-T bootstrap: {metric}")

        result = run_max_t_bootstrap(
            contrast_array=contrast_arrays[metric],
            metadata=metadata,
            metric=metric,
            random_seed=RANDOM_SEED + index,
        )

        filename = (
            "multiple_comparison_"
            + metric
            + ".csv"
        )

        output_path = OUTPUT_DIR / filename

        result.to_csv(
            output_path,
            index=False,
        )

        positive_count = int(
            result["simultaneous_interval_above_zero"].sum()
        )

        summaries[metric] = {
            "comparisons": len(result),
            "simultaneous_intervals_above_zero": positive_count,
            "simultaneous_intervals_including_zero": (
                len(result) - positive_count
            ),
            "max_t_critical_value": float(
                result["max_t_critical_value"].iloc[0]
            ),
        }

        print(f"Saved: {output_path}")
        print(
            f"Positive simultaneous intervals: "
            f"{positive_count}/{len(result)}"
        )

    summary_path = (
        OUTPUT_DIR / "multiple_comparison_summary.json"
    )

    with open(summary_path, "w", encoding="utf-8") as file:
        json.dump(
            summaries,
            file,
            indent=4,
        )

    config = {
        "project": "SeismoTwin",
        "analysis": "Paired bootstrap max-T multiple-comparison robustness",
        "input_file": str(INPUT_FILE),
        "bootstrap_replicates": BOOTSTRAP_REPLICATES,
        "random_seed": RANDOM_SEED,
        "confidence_level": CONFIDENCE_LEVEL,
        "comparison_family_size": 120,
        "scenario_count": 9,
        "runs_per_scenario": 20,
        "resampling": (
            "Stratified by scenario; paired run indices shared "
            "across all strategy comparisons"
        ),
        "multiplicity_correction": (
            "Bootstrap max-T using maximum absolute studentized "
            "deviation across all 120 comparisons"
        ),
        "interpretation": (
            "Positive differences favour highest_spatial_degree. "
            "Relative and absolute outcomes are treated as "
            "separate comparison families."
        ),
        "limitations": [
            "Inference is conditional on the existing simulation model.",
            "Bootstrap intervals quantify Monte Carlo uncertainty.",
            "They do not quantify physical-model uncertainty.",
            "No correction across the two separate outcome families.",
            "The propagation graph is a building-proximity graph.",
            "The results are not real-world earthquake damage reductions."
        ],
        "results": summaries,
    }

    config_path = OUTPUT_DIR / "multiple_comparison_config.json"

    with open(config_path, "w", encoding="utf-8") as file:
        json.dump(
            config,
            file,
            indent=4,
        )

    print("\nSUMMARY")
    print(json.dumps(summaries, indent=4))

    print("\nMULTIPLE-COMPARISON ROBUSTNESS ANALYSIS: PASSED")


if __name__ == "__main__":
    main()
