
from pathlib import Path
import json
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]

OUT = ROOT / "experiments" / "repeated_transmission_sensitivity"
REPORT = OUT / "COMPACT_EXPERIMENT_REPORT.txt"

def main():
    overall_path = OUT / "repeated_transmission_overall_summary.csv"
    best_path = OUT / "repeated_transmission_best_policy.csv"
    scenario_path = OUT / "repeated_transmission_scenario_summary.csv"
    config_path = OUT / "repeated_transmission_config.json"
    run_path = OUT / "repeated_transmission_run_metrics.csv"

    for path in [overall_path, best_path, scenario_path, config_path, run_path]:
        if not path.exists():
            raise FileNotFoundError(f"Missing output: {path}")

    overall = pd.read_csv(overall_path)
    best = pd.read_csv(best_path)
    scenarios = pd.read_csv(scenario_path)
    runs = pd.read_csv(run_path)

    with open(config_path, "r", encoding="utf-8") as f:
        config = json.load(f)

    lines = []

    def add(text=""):
        lines.append(str(text))

    add("=" * 90)
    add("SEISMOTWIN - REPEATED TRANSMISSION SENSITIVITY")
    add("COMPACT EXPERIMENT REPORT")
    add("=" * 90)

    add("\n1. CONFIGURATION")
    add(json.dumps(config, indent=2))

    add("\n2. DATA VALIDATION")
    add(f"Run-level records: {len(runs)}")
    add(f"Overall summary rows: {len(overall)}")
    add(f"Scenario summary rows: {len(scenarios)}")
    add(f"Best-policy rows: {len(best)}")

    add("\nHorizon truncation:")
    add(
        runs.groupby(
            ["infectious_duration", "containment_success_probability"]
        )["horizon_truncated"].mean().to_string()
    )

    add("\nExtinction fraction:")
    add(
        runs.groupby(
            ["infectious_duration", "containment_success_probability"]
        )["extinct_by_maximum_horizon"].mean().to_string()
    )

    add("\n3. OVERALL STRATEGY RESULTS")

    display_cols = [
        "infectious_duration",
        "containment_success_probability",
        "strategy",
        "allocation",
        "budget_fraction",
        "mean_affected_buildings",
        "mean_absolute_reduction",
        "mean_relative_reduction",
        "positive_reduction_fraction",
        "horizon_truncation_fraction",
    ]

    display_cols = [c for c in display_cols if c in overall.columns]

    add(
        overall[display_cols]
        .sort_values(
            [
                "infectious_duration",
                "containment_success_probability",
                "allocation",
                "budget_fraction",
                "mean_relative_reduction",
            ],
            ascending=[True, True, True, True, False],
        )
        .round(5)
        .to_string(index=False)
    )

    add("\n4. BEST POLICY UNDER EACH CONDITION")

    best_cols = [
        "infectious_duration",
        "containment_success_probability",
        "allocation",
        "budget_fraction",
        "strategy",
        "mean_affected_buildings",
        "mean_absolute_reduction",
        "mean_relative_reduction",
    ]

    best_cols = [c for c in best_cols if c in best.columns]

    add(
        best[best_cols]
        .sort_values(
            [
                "infectious_duration",
                "containment_success_probability",
                "allocation",
                "budget_fraction",
            ]
        )
        .round(5)
        .to_string(index=False)
    )

    add("\n5. SCENARIO-LEVEL CONSISTENCY")

    scenario_cols = [
        "infectious_duration",
        "containment_success_probability",
        "scenario_id",
        "strategy",
        "allocation",
        "budget_fraction",
        "mean_affected_buildings",
        "mean_relative_impact_reduction",
        "horizon_truncation_fraction",
    ]

    scenario_cols = [c for c in scenario_cols if c in scenarios.columns]

    add(
        scenarios[scenario_cols]
        .sort_values(
            [
                "infectious_duration",
                "containment_success_probability",
                "scenario_id",
                "allocation",
                "budget_fraction",
                "mean_relative_impact_reduction",
            ],
            ascending=[True, True, True, True, True, False],
        )
        .round(5)
        .to_string(index=False)
    )

    add("\n6. DURATION COMPARISON: MEAN RELATIVE REDUCTION")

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
        )["mean_relative_reduction"].mean()
    )

    add(duration_comparison.round(5).to_string(index=False))

    add("\n7. BASELINE CHECK")

    baseline = runs[runs["strategy"] == "no_inspection"]

    add(f"Baseline records: {len(baseline)}")
    add(
        baseline.groupby(
            ["infectious_duration", "scenario_id"]
        )["affected_buildings"].mean().round(4).to_string()
    )

    add("\n" + "=" * 90)
    add("END OF COMPACT REPORT")
    add("=" * 90)

    REPORT.write_text("\n".join(lines), encoding="utf-8")

    print("Compact report created:")
    print(REPORT)
    print("Report size:", REPORT.stat().st_size, "bytes")
    print("\nOpen COMPACT_EXPERIMENT_REPORT.txt and paste its contents here.")

if __name__ == "__main__":
    main()
