
from pathlib import Path
import json
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "experiments" / "repeated_transmission_sensitivity"

def main():
    overall = pd.read_csv(
        OUT / "repeated_transmission_overall_summary.csv"
    )
    best = pd.read_csv(
        OUT / "repeated_transmission_best_policy.csv"
    )
    scenarios = pd.read_csv(
        OUT / "repeated_transmission_scenario_summary.csv"
    )
    runs = pd.read_csv(
        OUT / "repeated_transmission_run_metrics.csv"
    )

    with open(
        OUT / "repeated_transmission_config.json",
        "r",
        encoding="utf-8"
    ) as f:
        config = json.load(f)

    lines = []

    def add(value=""):
        lines.append(str(value))

    add("=" * 75)
    add("SEISMOTWIN - COMPACT REPEATED TRANSMISSION RESULTS")
    add("=" * 75)

    # --------------------------------------------------------
    # 1. Experiment configuration
    # --------------------------------------------------------

    add("\n1. EXPERIMENT CONFIGURATION")

    for key in [
        "building_count",
        "undirected_edges",
        "infectious_durations",
        "containment_success_probabilities",
        "inspection_budgets",
        "seed_fractions",
        "transmission_probabilities",
        "runs_per_scenario",
        "maximum_propagation_steps",
        "random_seed",
        "duration_one_reproduction_check",
    ]:
        add(f"{key}: {config.get(key)}")

    add(f"Run-level records: {len(runs)}")
    add(f"Overall summary rows: {len(overall)}")
    add(f"Best-policy rows: {len(best)}")
    add(f"Scenario summary rows: {len(scenarios)}")

    # --------------------------------------------------------
    # 2. Duration 1, 2, 4: global strategy comparison
    # --------------------------------------------------------

    add("\n2. GLOBAL ALLOCATION - ALL STRATEGIES")

    global_results = overall[
        overall["allocation"] == "global"
    ].copy()

    global_results = global_results.sort_values(
        [
            "infectious_duration",
            "containment_success_probability",
            "budget_fraction",
            "mean_relative_reduction",
        ],
        ascending=[True, True, True, False],
    )

    cols = [
        "infectious_duration",
        "containment_success_probability",
        "budget_fraction",
        "strategy",
        "mean_affected_buildings",
        "mean_absolute_reduction",
        "mean_relative_reduction",
        "positive_reduction_fraction",
        "horizon_truncation_fraction",
    ]

    cols = [c for c in cols if c in global_results.columns]

    add(global_results[cols].round(4).to_string(index=False))

    # --------------------------------------------------------
    # 3. Best strategy for each condition
    # --------------------------------------------------------

    add("\n3. BEST POLICY FOR EACH CONDITION")

    cols = [
        "infectious_duration",
        "containment_success_probability",
        "allocation",
        "budget_fraction",
        "strategy",
        "mean_affected_buildings",
        "mean_absolute_reduction",
        "mean_relative_reduction",
    ]

    cols = [c for c in cols if c in best.columns]

    add(
        best[cols]
        .sort_values(
            [
                "infectious_duration",
                "containment_success_probability",
                "allocation",
                "budget_fraction",
            ]
        )
        .round(4)
        .to_string(index=False)
    )

    # --------------------------------------------------------
    # 4. Region/scenario consistency
    # Count how often each strategy ranks first per condition.
    # --------------------------------------------------------

    add("\n4. SCENARIO-LEVEL WIN COUNTS")

    scenario_metric = "mean_relative_impact_reduction"

    if scenario_metric in scenarios.columns:

        keys = [
            "infectious_duration",
            "containment_success_probability",
            "allocation",
            "budget_fraction",
            "scenario_id",
        ]

        valid = scenarios.dropna(subset=[scenario_metric]).copy()

        idx = valid.groupby(keys)[scenario_metric].idxmax()

        winners = valid.loc[idx]

        win_counts = (
            winners.groupby(
                [
                    "infectious_duration",
                    "containment_success_probability",
                    "allocation",
                    "budget_fraction",
                    "strategy",
                ]
            )
            .size()
            .reset_index(name="scenario_wins")
        )

        add(win_counts.sort_values(
            [
                "infectious_duration",
                "containment_success_probability",
                "allocation",
                "budget_fraction",
                "scenario_wins",
            ],
            ascending=[True, True, True, True, False],
        ).to_string(index=False))

    else:
        add(f"Expected scenario metric not found: {scenario_metric}")
        add("Available columns: " + str(list(scenarios.columns)))

    # --------------------------------------------------------
    # 5. Baseline and horizon checks
    # --------------------------------------------------------

    add("\n5. BASELINE AND HORIZON CHECKS")

    baseline = runs[runs["strategy"] == "no_inspection"]

    add(f"Baseline records: {len(baseline)}")
    add(
        "Mean baseline affected buildings: "
        + str(round(baseline["affected_buildings"].mean(), 4))
    )

    horizon = (
        runs.groupby(
            ["infectious_duration", "containment_success_probability"]
        )
        .agg(
            truncation_fraction=("horizon_truncated", "mean"),
            extinction_fraction=("extinct_by_maximum_horizon", "mean"),
            mean_last_active_step=("last_active_step", "mean"),
        )
        .reset_index()
    )

    add(horizon.round(4).to_string(index=False))

    # --------------------------------------------------------
    # 6. Duration comparison
    # --------------------------------------------------------

    add("\n6. DIRECT DURATION COMPARISON")

    duration_comparison = (
        overall.groupby(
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
            mean_relative_reduction=("mean_relative_reduction", "mean"),
            mean_affected_buildings=("mean_affected_buildings", "mean"),
        )
    )

    add(
        duration_comparison.sort_values(
            [
                "containment_success_probability",
                "allocation",
                "budget_fraction",
                "strategy",
                "infectious_duration",
            ]
        )
        .round(4)
        .to_string(index=False)
    )

    # --------------------------------------------------------
    # 7. Limitations
    # --------------------------------------------------------

    add("\n7. EXPERIMENT LIMITATIONS")

    for item in config.get("important_limitations", []):
        add("- " + item)

    add("\n" + "=" * 75)
    add("END OF REPORT")
    add("=" * 75)

    output = OUT / "FINAL_COMPACT_REPORT.txt"
    output.write_text("\n".join(lines), encoding="utf-8")

    print("Created:", output)
    print("Size:", output.stat().st_size, "bytes")
    print("Lines:", len(lines))

if __name__ == "__main__":
    main()
