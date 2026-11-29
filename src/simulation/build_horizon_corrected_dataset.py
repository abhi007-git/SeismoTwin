
from pathlib import Path
import importlib.util
import json

import pandas as pd


ROOT = Path(__file__).resolve().parents[2]

ORIGINAL_SCRIPT = (
    ROOT / "src" / "simulation"
    / "run_repeated_transmission_sensitivity.py"
)

ORIGINAL_CSV = (
    ROOT / "experiments" / "repeated_transmission_sensitivity"
    / "repeated_transmission_run_metrics.csv"
)

EXTENSION_DIR = (
    ROOT / "experiments"
    / "repeated_transmission_sensitivity_horizon_extension"
)

EXTENDED_CSV = EXTENSION_DIR / "d4_targeted_results_1024.csv"

OUTPUT_DIR = EXTENSION_DIR / "corrected_complete_results"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

DURATION = 4

KEYS = [
    "scenario_id",
    "run",
    "infectious_duration",
    "containment_success_probability",
    "policy_id",
]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load_module():
    spec = importlib.util.spec_from_file_location(
        "seismotwin_repeated_sensitivity",
        ORIGINAL_SCRIPT,
    )

    require(spec is not None, "Could not load original script.")
    require(spec.loader is not None, "Could not load original script loader.")

    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    return module


def main():
    print("=" * 75)
    print("BUILDING HORIZON-CORRECTED COMPLETE DATASET")
    print("=" * 75)

    require(ORIGINAL_CSV.exists(), "Original CSV not found.")
    require(EXTENDED_CSV.exists(), "Extended D=4 CSV not found.")

    original = pd.read_csv(ORIGINAL_CSV)
    extended = pd.read_csv(EXTENDED_CSV)

    print("Original records:", len(original))
    print("Extended records:", len(extended))

    require(len(original) == 79920, "Unexpected original row count.")
    require(len(extended) == 592, "Unexpected extension row count.")

    for col in KEYS:
        require(col in original.columns, f"Original missing {col}.")
        require(col in extended.columns, f"Extension missing {col}.")

    # The extension must contain D=4 only.
    require(
        extended["infectious_duration"].eq(DURATION).all(),
        "Extension contains an unexpected infectious duration.",
    )

    # Identify the four scenario/run pairs that were extended.
    target_pairs = (
        extended[["scenario_id", "run"]]
        .drop_duplicates()
        .copy()
    )

    require(
        len(target_pairs) == 4,
        f"Expected four target pairs, found {len(target_pairs)}.",
    )

    # Extract precisely the original records being replaced.
    original_d4 = original[
        original["infectious_duration"] == DURATION
    ]

    old_targeted = original_d4.merge(
        target_pairs,
        on=["scenario_id", "run"],
        how="inner",
        validate="many_to_one",
    )

    print("Original records to replace:", len(old_targeted))

    require(
        len(old_targeted) == len(extended),
        "Original and extended replacement row counts differ.",
    )

    # Validate exact policy/q/run key coverage.
    old_keys = old_targeted[KEYS].sort_values(KEYS).reset_index(drop=True)
    new_keys = extended[KEYS].sort_values(KEYS).reset_index(drop=True)

    require(
        old_keys.equals(new_keys),
        "The original and extended replacement keys do not match.",
    )

    require(
        not extended.duplicated(KEYS).any(),
        "Duplicate keys in extended records.",
    )

    # Preserve the original experiment and replace only the targeted rows.
    original_with_pairs = original.merge(
        target_pairs.assign(_replace=True),
        on=["scenario_id", "run"],
        how="left",
        validate="many_to_one",
    )

    replacement_mask = (
        original_with_pairs["_replace"].fillna(False)
        & original_with_pairs["infectious_duration"].eq(DURATION)
    )

    untouched = original_with_pairs.loc[
        ~replacement_mask
    ].drop(columns=["_replace"])

    # Record the horizon used for each record.
    untouched["simulation_horizon"] = 256
    extended = extended.copy()
    extended["simulation_horizon"] = 1024

    corrected = pd.concat(
        [untouched, extended],
        ignore_index=True,
        sort=False,
    )

    print("\nChecking complete dataset...")

    require(
        len(corrected) == len(original),
        "Corrected dataset row count changed.",
    )

    require(
        not corrected.duplicated(KEYS).any(),
        "Duplicate records in corrected dataset.",
    )

    require(
        corrected["infectious_duration"].isin([1, 2, 4]).all(),
        "Unexpected duration in corrected dataset.",
    )

    corrected_d4 = corrected[
        corrected["infectious_duration"] == DURATION
    ]

    remaining_truncated = int(
        corrected_d4["horizon_truncated"]
        .astype(str)
        .str.lower()
        .isin(["true", "1"])
        .sum()
    )

    require(
        remaining_truncated == 0,
        f"{remaining_truncated} D=4 records remain truncated.",
    )

    # Verify D=1 and D=2 were not modified.
    common_columns = list(original.columns)

    for duration in [1, 2]:
        before = (
            original[original["infectious_duration"] == duration]
            [common_columns]
            .sort_values(KEYS)
            .reset_index(drop=True)
        )

        after = (
            corrected[corrected["infectious_duration"] == duration]
            [common_columns]
            .sort_values(KEYS)
            .reset_index(drop=True)
        )

        pd.testing.assert_frame_equal(before, after)

        print(f"D={duration} original records unchanged: PASSED")

    print("D=4 remaining truncated records:", remaining_truncated)

    # Reuse the original project's validated summary implementation.
    module = load_module()

    print("\nRecomputing complete summaries...")

    scenario_summary, overall, best = module.summarize_results(
        corrected
    )

    corrected_path = OUTPUT_DIR / "horizon_corrected_run_metrics.csv"
    scenario_path = OUTPUT_DIR / "horizon_corrected_scenario_summary.csv"
    overall_path = OUTPUT_DIR / "horizon_corrected_overall_summary.csv"
    best_path = OUTPUT_DIR / "horizon_corrected_best_policy.csv"

    corrected.to_csv(corrected_path, index=False)
    scenario_summary.to_csv(scenario_path, index=False)
    overall.to_csv(overall_path, index=False)
    best.to_csv(best_path, index=False)

    config = {
        "project": "SeismoTwin",
        "experiment": "Repeated-transmission sensitivity",
        "original_record_count": len(original),
        "corrected_record_count": len(corrected),
        "replaced_record_count": len(extended),
        "targeted_scenario_run_pairs": len(target_pairs),
        "D1_and_D2_preserved": True,
        "D4_targeted_records_extended_to": 1024,
        "all_D4_trajectories_extinguished": True,
        "remaining_D4_truncated_records": remaining_truncated,
        "original_experiment_files_modified": False,
        "correction_method": (
            "Replace only the four affected D=4 scenario/run pairs "
            "with exact-RNG reproduced 1024-step records."
        ),
    }

    with open(
        OUTPUT_DIR / "horizon_corrected_config.json",
        "w",
        encoding="utf-8",
    ) as f:
        json.dump(config, f, indent=4)

    print("\n" + "=" * 75)
    print("CORRECTED DATASET VALIDATION")
    print("=" * 75)

    print("Final records:", len(corrected))
    print("Replaced records:", len(extended))
    print("D=4 remaining truncation:", remaining_truncated)

    print("\nOVERALL POLICY SUMMARY")
    print(
        overall.sort_values(
            [
                "infectious_duration",
                "containment_success_probability",
                "budget_fraction",
                "mean_relative_reduction",
            ],
            ascending=[True, True, True, False],
        ).round(5).to_string(index=False)
    )

    print("\nBEST POLICY SUMMARY")
    print(best.round(5).to_string(index=False))

    print("\nSaved outputs:")
    print(corrected_path)
    print(scenario_path)
    print(overall_path)
    print(best_path)

    print("\nHORIZON-CORRECTED DATASET: PASSED")


if __name__ == "__main__":
    main()
