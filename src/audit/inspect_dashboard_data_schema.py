
from pathlib import Path
import json

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[2]

BASE = (
    ROOT / "data" / "processed" / "dashboard"
    / "experiment_data"
)

BUILDING_FILE = BASE / "buildings_experiment_integrated.parquet"

SIMULATION_FILES = {
    "run_metrics": (
        ROOT / "experiments"
        / "repeated_transmission_sensitivity_horizon_extension"
        / "corrected_complete_results"
        / "horizon_corrected_run_metrics.csv"
    ),
    "scenario_summary": (
        ROOT / "experiments"
        / "repeated_transmission_sensitivity_horizon_extension"
        / "corrected_complete_results"
        / "horizon_corrected_scenario_summary.csv"
    ),
    "overall_summary": (
        ROOT / "experiments"
        / "repeated_transmission_sensitivity_horizon_extension"
        / "corrected_complete_results"
        / "horizon_corrected_overall_summary.csv"
    ),
    "best_policy": (
        ROOT / "experiments"
        / "repeated_transmission_sensitivity_horizon_extension"
        / "corrected_complete_results"
        / "horizon_corrected_best_policy.csv"
    ),
    "statistical_comparisons": (
        ROOT / "experiments"
        / "repeated_transmission_statistics"
        / "repeated_transmission_paired_max_t_results.csv"
    ),
}

REPORT_DIR = ROOT / "experiments" / "dashboard_data_readiness"


def json_value(value):
    if isinstance(value, (np.integer,)):
        return int(value)

    if isinstance(value, (np.floating,)):
        return float(value)

    if isinstance(value, np.bool_):
        return bool(value)

    if pd.isna(value):
        return None

    return str(value)


def inspect_building_dataset():
    print("\n" + "=" * 76)
    print("BUILDING-LEVEL DATASET")
    print("=" * 76)

    if not BUILDING_FILE.exists():
        raise FileNotFoundError(BUILDING_FILE)

    frame = pd.read_parquet(BUILDING_FILE)

    print(f"Rows: {len(frame):,}")
    print(f"Columns: {len(frame.columns):,}")

    if "building_id" not in frame.columns:
        raise ValueError("building_id is missing")

    if frame["building_id"].duplicated().any():
        raise ValueError("Duplicate building IDs detected")

    print("\nCOLUMN INVENTORY")

    column_groups = {
        "base": [],
        "mlp": [],
        "gcn": [],
        "uncertainty": [],
        "inspection": [],
        "voi": [],
        "other": [],
    }

    for column in frame.columns:
        if column == "geometry":
            continue

        prefix = column.split("_", 1)[0].lower()

        if prefix in column_groups:
            column_groups[prefix].append(column)
        else:
            column_groups["other"].append(column)

    for group, columns in column_groups.items():
        if columns:
            print(f"\n[{group.upper()}] ({len(columns)} columns)")
            for column in columns:
                print(f"  {column}")

    null_summary = (
        frame.drop(columns=["geometry"], errors="ignore")
        .isna()
        .sum()
        .sort_values(ascending=False)
    )

    numeric_columns = frame.select_dtypes(
        include=[np.number]
    ).columns.tolist()

    numeric_summary = {}

    for column in numeric_columns:
        series = frame[column].dropna()

        if len(series) == 0:
            continue

        numeric_summary[column] = {
            "minimum": json_value(series.min()),
            "maximum": json_value(series.max()),
            "mean": json_value(series.mean()),
            "missing": int(frame[column].isna().sum()),
        }

    categorical_summary = {}

    for column in frame.columns:
        if column == "geometry":
            continue

        if (
            pd.api.types.is_object_dtype(frame[column])
            or isinstance(frame[column].dtype, pd.CategoricalDtype)
        ):
            categorical_summary[column] = {
                str(k): int(v)
                for k, v in frame[column]
                .value_counts(dropna=False)
                .head(15)
                .items()
            }

    print("\nMISSING VALUES")

    for column, count in null_summary.items():
        if count > 0:
            print(f"  {column}: {count:,}")

    if not (null_summary > 0).any():
        print("  No missing values in non-geometry columns.")

    report = {
        "rows": len(frame),
        "columns": len(frame.columns),
        "column_names": [
            column for column in frame.columns
            if column != "geometry"
        ],
        "column_groups": column_groups,
        "numeric_summary": numeric_summary,
        "categorical_summary": categorical_summary,
        "missing_values": {
            str(k): int(v)
            for k, v in null_summary.items()
        },
        "regions": (
            frame["region"].value_counts().to_dict()
            if "region" in frame.columns
            else {}
        ),
    }

    return report


def inspect_simulation_datasets():
    print("\n" + "=" * 76)
    print("SCENARIO-DEPENDENT SIMULATION DATASETS")
    print("=" * 76)

    reports = {}

    for name, path in SIMULATION_FILES.items():
        print(f"\n[{name}]")

        if not path.exists():
            print(f"  MISSING: {path}")
            reports[name] = {"exists": False}
            continue

        sample = pd.read_csv(path, nrows=1000)

        # Count lines without loading the entire file.
        with open(path, "r", encoding="utf-8-sig") as file:
            rows = sum(1 for _ in file) - 1

        columns = sample.columns.tolist()

        print(f"  Rows: {rows:,}")
        print(f"  Columns: {len(columns)}")

        for column in columns:
            print(f"    {column}")

        reports[name] = {
            "exists": True,
            "rows": rows,
            "columns": columns,
            "sample_dtypes": {
                column: str(sample[column].dtype)
                for column in sample.columns
            },
        }

    return reports


def main():
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    print("=" * 76)
    print("SEISMOTWIN DASHBOARD DATA SCHEMA INSPECTION")
    print("=" * 76)

    building_report = inspect_building_dataset()
    simulation_report = inspect_simulation_datasets()

    report = {
        "project": "SeismoTwin",
        "building_dataset": building_report,
        "simulation_datasets": simulation_report,
    }

    json_path = REPORT_DIR / "dashboard_schema_report.json"

    with open(json_path, "w", encoding="utf-8") as file:
        json.dump(report, file, indent=4, default=json_value)

    # Concise human-readable report.
    text_path = REPORT_DIR / "dashboard_schema_report.txt"

    with open(text_path, "w", encoding="utf-8") as file:
        file.write("SEISMOTWIN DASHBOARD DATA SCHEMA\n")
        file.write("=" * 72 + "\n\n")

        file.write(
            f"Building rows: {building_report['rows']:,}\n"
        )
        file.write(
            f"Building columns: {building_report['columns']:,}\n\n"
        )

        for group, columns in building_report[
            "column_groups"
        ].items():
            if columns:
                file.write(
                    f"\n[{group.upper()}] ({len(columns)} columns)\n"
                )
                for column in columns:
                    file.write(f"  {column}\n")

        file.write("\nSIMULATION DATASETS\n")

        for name, details in simulation_report.items():
            file.write(f"\n{name}\n")
            file.write(f"  Exists: {details.get('exists')}\n")

            if details.get("exists"):
                file.write(f"  Rows: {details['rows']:,}\n")
                for column in details["columns"]:
                    file.write(f"    {column}\n")

    print("\n" + "=" * 76)
    print("SCHEMA INSPECTION COMPLETE")
    print("=" * 76)
    print(f"JSON report: {json_path}")
    print(f"Text report: {text_path}")


if __name__ == "__main__":
    main()
