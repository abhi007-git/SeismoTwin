from pathlib import Path
import numpy as np
import pandas as pd


INPUT = Path("experiments/containment_sensitivity/containment_sensitivity_run_metrics.csv")
OUT = Path("experiments/statistical_robustness")
OUT.mkdir(parents=True, exist_ok=True)

BOOTSTRAPS = 3000
RNG = np.random.default_rng(20261130)

df = pd.read_csv(INPUT)

# Verify the expected experiment structure before analysis.
assert df.shape[0] == 26640, f"Unexpected row count: {len(df)}"
assert df.duplicated([
    "containment_success_probability", "scenario_id", "run", "policy_id"
]).sum() == 0

containments = sorted(df.containment_success_probability.unique())
scenarios = sorted(df.scenario_id.unique())
runs = sorted(df.run.unique())

assert len(containments) == 4
assert len(scenarios) == 9
assert len(runs) == 20

PERMUTATIONS = 200_000
PERMUTATION_RNG = np.random.default_rng(20261201)

def paired_test(values):
   
   
    """
    One-sided, scenario-stratified paired sign-flip permutation test.

    H1: Mean paired difference > 0.
    Each matched scenario/run difference receives an independent
    random sign flip under the null hypothesis.
    """
    values = values.copy()

    matrix = values.unstack("run").reindex(
        index=scenarios,
        columns=runs
    ).to_numpy(dtype=float)

    if matrix.shape != (9, 20) or np.isnan(matrix).any():
        raise ValueError(
            "Incomplete 9x20 paired observations for permutation test."
        )

    observed = matrix.mean()

    if np.allclose(matrix, 0):
        return 1.0

    permutations = PERMUTATIONS
    batch_size = 500
    exceedances = 0

    for start in range(0, permutations, batch_size):
        batch = min(batch_size, permutations - start)

        signs = RNG.choice(
            [-1.0, 1.0],
            size=(batch, 9, 20)
        )

        permuted_means = (matrix * signs).mean(axis=(1, 2))

        exceedances += np.count_nonzero(
            permuted_means >= observed
        )

    return (exceedances + 1) / (permutations + 1)
def bootstrap_ci(series):
    # Preserve the nine scenario strata and resample their 20 runs.
    matrix = series.unstack("run").reindex(
        index=scenarios, columns=runs
    ).to_numpy(dtype=float)

    if matrix.shape != (9, 20) or np.isnan(matrix).any():
        raise ValueError("Incomplete paired scenario/run observations.")

    indices = RNG.integers(0, 20, size=(BOOTSTRAPS, 9, 20))
    sampled = matrix[np.arange(9)[None, :, None], indices]
    means = sampled.mean(axis=(1, 2))

    return (
        float(np.quantile(means, 0.025)),
        float(np.quantile(means, 0.975))
    )

def holm_adjust(pvalues):
    p = np.asarray(pvalues, dtype=float)
    n = len(p)
    order = np.argsort(p)
    adjusted = np.empty(n)
    running_max = 0.0

    for rank, idx in enumerate(order):
        value = min(1.0, (n - rank) * p[idx])
        running_max = max(running_max, value)
        adjusted[idx] = running_max

    return adjusted

baseline_rows = []
degree_rows = []
ranking_rows = []

for c in containments:
    part = df[df.containment_success_probability == c].copy()

    baseline = part[part.strategy == "no_inspection"].set_index(
        ["scenario_id", "run"]
    )["affected_buildings"]

    policies = part[part.strategy != "no_inspection"]

    # 1. Every inspection policy versus its matched no-inspection baseline.
    for (strategy, allocation, budget), group in policies.groupby(
        ["strategy", "allocation", "budget_fraction"]
    ):
        actual = group.set_index(["scenario_id", "run"])["affected_buildings"]
        actual = actual.sort_index()
        base = baseline.reindex(actual.index)

        if base.isna().any() or len(actual) != 180:
            raise ValueError("Missing matched baseline observations.")

        reduction = base - actual
        low, high = bootstrap_ci(reduction)

        baseline_rows.append({
            "containment_probability": c,
            "strategy": strategy,
            "allocation": allocation,
            "budget_fraction": budget,
            "budget_buildings": int(group.budget_buildings.iloc[0]),
            "runs": len(reduction),
            "mean_affected": actual.mean(),
            "mean_baseline": base.mean(),
            "mean_reduction": reduction.mean(),
            "reduction_ci95_low": low,
            "reduction_ci95_high": high,
            "median_reduction": reduction.median(),
            "positive_reduction_fraction": (reduction > 0).mean(),
            "mean_relative_reduction": (
                reduction / base.replace(0, np.nan)
            ).mean(),
            "paired_permutation_p": paired_test(reduction)
        })

    # 2. Compare highest spatial degree against each other strategy,
    # matching containment, allocation, budget, scenario and run.
    for allocation in ["global", "region_stratified"]:
        for budget in [0.01, 0.05, 0.10]:
            subset = policies[
                (policies.allocation == allocation) &
                (policies.budget_fraction == budget)
            ]

            degree = subset[
                subset.strategy == "highest_spatial_degree"
            ].set_index(["scenario_id", "run"])["affected_buildings"]

            for competitor in sorted(
                subset.strategy.unique()
            ):
                if competitor == "highest_spatial_degree":
                    continue

                other = subset[
                    subset.strategy == competitor
                ].set_index(["scenario_id", "run"])["affected_buildings"]

                other = other.reindex(degree.index)
                advantage = other - degree

                if len(advantage) != 180 or advantage.isna().any():
                    raise ValueError("Incomplete paired strategy comparison.")

                low, high = bootstrap_ci(advantage)

                degree_rows.append({
                    "containment_probability": c,
                    "allocation": allocation,
                    "budget_fraction": budget,
                    "reference_strategy": "highest_spatial_degree",
                    "compared_strategy": competitor,
                    "runs": len(advantage),
                    "mean_degree_advantage": advantage.mean(),
                    "advantage_ci95_low": low,
                    "advantage_ci95_high": high,
                    "median_advantage": advantage.median(),
                    "degree_win_fraction": (advantage > 0).mean(),
                    "tie_fraction": (advantage == 0).mean(),
                    "paired_permutation_p": paired_test(advantage)
                })

    # 3. Rank all six strategies by mean affected buildings.
    means = policies.groupby(
        ["allocation", "budget_fraction", "strategy"]
    ).affected_buildings.mean().reset_index()

    means["containment_probability"] = c
    means["rank"] = means.groupby(
        ["allocation", "budget_fraction"]
    ).affected_buildings.rank(method="min", ascending=True)

    ranking_rows.extend(means.to_dict("records"))

baseline_result = pd.DataFrame(baseline_rows)
degree_result = pd.DataFrame(degree_rows)
ranking_result = pd.DataFrame(ranking_rows)

# Correct the two hypothesis-testing families separately.
baseline_result["holm_adjusted_p"] = holm_adjust(
    baseline_result.paired_permutation_p
)
degree_result["holm_adjusted_p"] = holm_adjust(
    degree_result.paired_permutation_p
)

baseline_result["significant_holm_05"] = (
    baseline_result.holm_adjusted_p < 0.05
)
degree_result["significant_holm_05"] = (
    degree_result.holm_adjusted_p < 0.05
)

baseline_result.to_csv(OUT / "policy_vs_baseline.csv", index=False)
degree_result.to_csv(OUT / "degree_vs_other_strategies.csv", index=False)
ranking_result.to_csv(OUT / "strategy_rankings.csv", index=False)

# Human-readable summary.
lines = [
    "SEISMOTWIN — STATISTICAL ROBUSTNESS ANALYSIS",
    "=" * 65,
    f"Input records: {len(df):,}",
    f"Containment probabilities: {containments}",
    f"Propagation scenarios: {len(scenarios)}",
    f"Runs per scenario: {len(runs)}",
    f"Bootstrap repetitions: {BOOTSTRAPS}",
    "",
    "POLICY VERSUS BASELINE",
    "-" * 65,
    f"Comparisons: {len(baseline_result)}",
    f"Holm-significant improvements: "
    f"{int(baseline_result.significant_holm_05.sum())}",
    f"Policies with positive mean reduction: "
    f"{int((baseline_result.mean_reduction > 0).sum())}",
    "",
    "HIGHEST SPATIAL DEGREE VERSUS OTHER STRATEGIES",
    "-" * 65,
    f"Paired comparisons: {len(degree_result)}",
    f"Holm-significant degree advantages: "
    f"{int(degree_result.significant_holm_05.sum())}",
    f"Comparisons with positive mean degree advantage: "
    f"{int((degree_result.mean_degree_advantage > 0).sum())}",
    "",
    "BEST STRATEGY BY CONTAINMENT / ALLOCATION / BUDGET",
    "-" * 65
]

best = ranking_result[ranking_result["rank"] == 1].sort_values(
    ["containment_probability", "allocation", "budget_fraction"]
)

for _, row in best.iterrows():
    lines.append(
        f"c={row.containment_probability:.1f} | "
        f"{row.allocation} | budget={row.budget_fraction:.0%} | "
        f"{row.strategy} | mean affected={row.affected_buildings:.2f}"
    )

lines += [
    "",
    "INTERPRETATION LIMITATIONS",
    "-" * 65,
    "Results describe the specified stochastic simulation, not real-world",
    "earthquake transmission or proven intervention effectiveness.",
    "Paired tests use 200,000 scenario-stratified sign-flip ",
    "permutations over matched scenario/run differences.",
    "Permutation tests preserve the paired observations and ",
    "the nine scenario strata.",
    "Holm correction controls family-wise error within each stated family.",
    "Bootstrap intervals resample runs within each of the nine scenarios.",
    "No causal or external-validity claim is made."
]

(OUT / "statistical_analysis_report.txt").write_text(
    "\n".join(lines), encoding="utf-8"
)

print("\n".join(lines))
print("\nFILES CREATED:")
for path in sorted(OUT.iterdir()):
    print(path)
