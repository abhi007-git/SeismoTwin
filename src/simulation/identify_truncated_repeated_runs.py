
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]

INPUT = (
    ROOT / "experiments" / "repeated_transmission_sensitivity"
    / "repeated_transmission_run_metrics.csv"
)

OUTPUT = (
    ROOT / "experiments" / "repeated_transmission_sensitivity"
    / "D4_TRUNCATED_RUNS.txt"
)

def main():
    df = pd.read_csv(INPUT)

    required = [
        "infectious_duration",
        "containment_success_probability",
        "scenario_id",
        "run",
        "policy_id",
        "strategy",
        "allocation",
        "budget_fraction",
        "horizon_truncated",
        "last_active_step",
        "affected_buildings",
    ]

    missing = [c for c in required if c not in df.columns]

    if missing:
        raise ValueError(f"Missing columns: {missing}")

    d4 = df[df["infectious_duration"] == 4].copy()

    d4["horizon_truncated"] = (
        d4["horizon_truncated"]
        .astype(str)
        .str.lower()
        .map({"true": True, "false": False})
    )

    if d4["horizon_truncated"].isna().any():
        raise ValueError("Could not parse horizon_truncated values.")

    truncated = d4[d4["horizon_truncated"]].copy()

    lines = []

    def add(value=""):
        lines.append(str(value))

    add("=" * 80)
    add("D=4 TRUNCATED TRAJECTORY AUDIT")
    add("=" * 80)

    add(f"Total D=4 records: {len(d4)}")
    add(f"Truncated D=4 records: {len(truncated)}")
    add(f"Truncation fraction: {len(truncated) / len(d4):.6f}")

    add("\nTRUNCATION BY SCENARIO AND CONTAINMENT PROBABILITY")

    summary = (
        d4.groupby(
            ["scenario_id", "containment_success_probability"]
        )
        .agg(
            records=("horizon_truncated", "size"),
            truncated=("horizon_truncated", "sum"),
            maximum_last_active_step=("last_active_step", "max"),
        )
        .reset_index()
    )

    summary["truncation_fraction"] = (
        summary["truncated"] / summary["records"]
    )

    add(summary.to_string(index=False))

    add("\nEXACT TRUNCATED RECORDS")

    if truncated.empty:
        add("No truncated D=4 records.")
    else:
        cols = [
            "scenario_id",
            "run",
            "containment_success_probability",
            "policy_id",
            "strategy",
            "allocation",
            "budget_fraction",
            "last_active_step",
            "affected_buildings",
        ]

        add(
            truncated[cols]
            .sort_values(
                [
                    "scenario_id",
                    "run",
                    "containment_success_probability",
                    "policy_id",
                ]
            )
            .to_string(index=False)
        )

    add("\nTRUNCATED STRATEGIES")

    if not truncated.empty:
        add(
            truncated.groupby(
                [
                    "containment_success_probability",
                    "strategy",
                    "allocation",
                    "budget_fraction",
                ]
            )
            .size()
            .reset_index(name="truncated_records")
            .to_string(index=False)
        )

    add("\n" + "=" * 80)

    OUTPUT.write_text("\n".join(lines), encoding="utf-8")

    print("Audit report created:", OUTPUT)
    print("Report size:", OUTPUT.stat().st_size, "bytes")
    print("Truncated records:", len(truncated))

if __name__ == "__main__":
    main()
