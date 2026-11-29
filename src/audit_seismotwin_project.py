
from __future__ import annotations

import csv
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd


# ============================================================
# CONFIGURATION
# ============================================================

PROJECT_ROOT = Path(r"C:\Projects\SeismoTwin")

OUTPUT_DIR = PROJECT_ROOT / "experiments" / "final_project_audit"

CORRECTED_RESULTS = (
    PROJECT_ROOT
    / "experiments"
    / "repeated_transmission_sensitivity_horizon_extension"
    / "corrected_complete_results"
)

STATISTICS_DIR = (
    PROJECT_ROOT
    / "experiments"
    / "repeated_transmission_statistics"
)

CONTAINMENT_STATISTICS_DIR = (
    PROJECT_ROOT
    / "experiments"
    / "containment_sensitivity_statistics"
)

EXPECTED_BUILDINGS = 30122
EXPECTED_EDGES = 351434
EXPECTED_REPEATED_RUNS = 79920

EXPECTED_DURATIONS = {1, 2, 4}
EXPECTED_CONTAINMENT = {0.30, 0.50, 0.70, 0.90}

EXPECTED_REPEATED_FILES = [
    "horizon_corrected_run_metrics.csv",
    "horizon_corrected_scenario_summary.csv",
    "horizon_corrected_overall_summary.csv",
    "horizon_corrected_best_policy.csv",
    "horizon_corrected_config.json",
]

EXPECTED_STATS_FILES = [
    "repeated_transmission_paired_max_t_results.csv",
    "repeated_transmission_max_t_family_summary.csv",
    "STATISTICAL_ANALYSIS_REPORT.txt",
    "repeated_transmission_statistics_config.json",
]

EXPECTED_CONTAINMENT_STATS_FILES = [
    "containment_policy_confidence_intervals.csv",
    "containment_paired_strategy_comparisons.csv",
    "containment_scenario_consistency.csv",
    "containment_strategy_win_counts.csv",
    "containment_statistics_config.json",
]


# ============================================================
# AUDIT STATE
# ============================================================

checks = []
file_records = []
warnings = []


def add_check(name, passed, details=""):
    checks.append({
        "check": name,
        "status": "PASS" if passed else "FAIL",
        "details": str(details),
    })


def add_warning(message):
    warnings.append(str(message))


def sha256_file(path):
    digest = hashlib.sha256()

    with open(path, "rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)

    return digest.hexdigest()


def count_csv_rows(path):
    """Count CSV data rows without loading the entire file."""
    with open(path, "r", encoding="utf-8-sig", newline="") as file:
        reader = csv.reader(file)
        header = next(reader, None)

        if header is None:
            return 0

        return sum(1 for _ in reader)


def inspect_file(path):
    record = {
        "relative_path": str(path.relative_to(PROJECT_ROOT)),
        "size_bytes": path.stat().st_size,
        "modified": datetime.fromtimestamp(
            path.stat().st_mtime
        ).isoformat(timespec="seconds"),
        "sha256": sha256_file(path),
        "rows": None,
        "columns": None,
        "error": None,
    }

    suffix = path.suffix.lower()

    try:
        if suffix == ".csv":
            record["rows"] = count_csv_rows(path)

            header = pd.read_csv(path, nrows=0)
            record["columns"] = list(header.columns)

        elif suffix == ".json":
            with open(path, "r", encoding="utf-8") as file:
                json.load(file)

    except Exception as exc:
        record["error"] = repr(exc)

    file_records.append(record)
    return record


def validate_expected_files(directory, filenames, label):
    for filename in filenames:
        path = directory / filename
        exists = path.is_file()

        add_check(
            f"{label}: {filename}",
            exists,
            path if exists else f"Missing: {path}",
        )

        if exists:
            inspect_file(path)


# ============================================================
# PROJECT ROOT
# ============================================================

print("=" * 75)
print("SEISMOTWIN FINAL PROJECT AUDIT")
print("=" * 75)

print(f"Project: {PROJECT_ROOT}")
print(f"Python: {sys.version}")

add_check(
    "Project root exists",
    PROJECT_ROOT.is_dir(),
    PROJECT_ROOT,
)

if not PROJECT_ROOT.is_dir():
    raise SystemExit("Project root does not exist. Audit stopped.")


# ============================================================
# IMPORTANT SOURCE SCRIPTS
# ============================================================

IMPORTANT_SCRIPTS = [
    "src/infrastructure/build_building_graph.py",
    "src/inspection/build_inspection_candidate_scores.py",
    "src/inspection/run_inspection_voi_simulation.py",
    "src/inspection/run_inspection_robustness_audit.py",
    "src/simulation/run_spatial_disruption_simulation.py",
    "src/simulation/audit_spatial_disruption_horizon_extended.py",
    "src/simulation/run_inspection_informed_disruption_comparison.py",
    "src/simulation/run_containment_sensitivity_analysis.py",
    "src/simulation/analyze_containment_sensitivity_statistics.py",
    "src/simulation/run_repeated_transmission_sensitivity.py",
    "src/simulation/extend_repeated_transmission_horizon.py",
    "src/simulation/build_horizon_corrected_dataset.py",
    "src/simulation/analyze_repeated_transmission_statistics.py",
]

for relative_path in IMPORTANT_SCRIPTS:
    path = PROJECT_ROOT / relative_path

    add_check(
        f"Source script exists: {relative_path}",
        path.is_file(),
        path,
    )

    if path.is_file():
        inspect_file(path)


# ============================================================
# KEY DATA AND GRAPH ARTIFACTS
# ============================================================

IMPORTANT_DATA = [
    "data/processed/buildings_modeling.parquet",
    "data/processed/building_graph_nodes_50m.parquet",
    "data/processed/building_graph_edges_50m.parquet",
    "data/processed/building_graph_radius_50m.pt",
]

for relative_path in IMPORTANT_DATA:
    path = PROJECT_ROOT / relative_path

    add_check(
        f"Data artifact exists: {relative_path}",
        path.is_file(),
        path,
    )

    if path.is_file():
        inspect_file(path)


# ============================================================
# GRAPH INTEGRITY
# ============================================================

nodes_path = (
    PROJECT_ROOT
    / "data/processed/building_graph_nodes_50m.parquet"
)

edges_path = (
    PROJECT_ROOT
    / "data/processed/building_graph_edges_50m.parquet"
)

if nodes_path.is_file() and edges_path.is_file():
    nodes = pd.read_parquet(nodes_path)
    edges = pd.read_parquet(edges_path)

    add_check(
        "50m graph node count",
        len(nodes) == EXPECTED_BUILDINGS,
        f"Observed {len(nodes)}, expected {EXPECTED_BUILDINGS}",
    )

    add_check(
        "50m graph edge count",
        len(edges) == EXPECTED_EDGES,
        f"Observed {len(edges)}, expected {EXPECTED_EDGES}",
    )

    required_node_columns = {
        "building_id",
        "region",
        "damage_lev",
        "node_index",
    }

    required_edge_columns = {
        "source_node",
        "target_node",
        "distance_m",
    }

    add_check(
        "Node table required columns",
        required_node_columns.issubset(nodes.columns),
        list(nodes.columns),
    )

    add_check(
        "Edge table required columns",
        required_edge_columns.issubset(edges.columns),
        list(edges.columns),
    )

    if "building_id" in nodes.columns:
        add_check(
            "Unique building IDs",
            nodes["building_id"].is_unique,
            f"Unique: {nodes['building_id'].nunique()}",
        )

    if "node_index" in nodes.columns:
        expected_indices = set(range(len(nodes)))
        actual_indices = set(nodes["node_index"].astype(int))

        add_check(
            "Contiguous node indices",
            actual_indices == expected_indices,
            f"Observed {len(actual_indices)} indices",
        )

    if required_edge_columns.issubset(edges.columns):
        add_check(
            "No self-loop edges",
            bool(
                (edges["source_node"] != edges["target_node"]).all()
            ),
            "Checked undirected edge table",
        )

        add_check(
            "No duplicate undirected edges",
            not edges.assign(
                low=edges[["source_node", "target_node"]].min(axis=1),
                high=edges[["source_node", "target_node"]].max(axis=1),
            ).duplicated(["low", "high"]).any(),
            "Checked canonicalized edge pairs",
        )

        add_check(
            "Edge endpoints within node range",
            bool(
                edges["source_node"].between(
                    0, len(nodes) - 1
                ).all()
                and edges["target_node"].between(
                    0, len(nodes) - 1
                ).all()
            ),
            "Checked node-index boundaries",
        )

        if "region" in nodes.columns:
            region_lookup = (
                nodes.set_index("node_index")["region"]
                .to_dict()
            )

            source_regions = edges["source_node"].map(region_lookup)
            target_regions = edges["target_node"].map(region_lookup)

            add_check(
                "No cross-region graph edges",
                bool((source_regions == target_regions).all()),
                "Compared source and target region labels",
            )

else:
    add_warning(
        "Graph integrity checks skipped because graph files are missing."
    )


# ============================================================
# HORIZON-CORRECTED REPEATED-TRANSMISSION RESULTS
# ============================================================

validate_expected_files(
    CORRECTED_RESULTS,
    EXPECTED_REPEATED_FILES,
    "Corrected repeated-transmission results",
)

run_metrics_path = (
    CORRECTED_RESULTS / "horizon_corrected_run_metrics.csv"
)

if run_metrics_path.is_file():
    run_metrics = pd.read_csv(run_metrics_path)

    add_check(
        "Corrected run record count",
        len(run_metrics) == EXPECTED_REPEATED_RUNS,
        f"Observed {len(run_metrics)}, expected {EXPECTED_REPEATED_RUNS}",
    )

    required_columns = {
        "scenario_id",
        "run",
        "infectious_duration",
        "containment_success_probability",
        "policy_id",
        "horizon_truncated",
        "simulation_horizon",
    }

    add_check(
        "Corrected run metrics required columns",
        required_columns.issubset(run_metrics.columns),
        list(run_metrics.columns),
    )

    if required_columns.issubset(run_metrics.columns):
        durations = set(
            run_metrics["infectious_duration"].astype(int).unique()
        )

        add_check(
            "All three infectious durations present",
            durations == EXPECTED_DURATIONS,
            durations,
        )

        q_values = set(
            run_metrics[
                "containment_success_probability"
            ].round(2).unique()
        )

        add_check(
            "All containment probabilities present",
            q_values == EXPECTED_CONTAINMENT,
            q_values,
        )

        truncated = (
            run_metrics["horizon_truncated"]
            .astype(str)
            .str.lower()
            .isin(["true", "1"])
        )

        add_check(
            "No horizon-truncated corrected runs",
            not truncated.any(),
            f"Truncated records: {int(truncated.sum())}",
        )

        horizons = (
            run_metrics.groupby("infectious_duration")[
                "simulation_horizon"
            ].value_counts().to_dict()
        )

        print("\nSimulation horizons:")
        for key, count in sorted(horizons.items()):
            print(f"  Duration/horizon {key}: {count:,} records")

        # D1 and D2 should remain at the original horizon.
        for duration in [1, 2]:
            observed = set(
                run_metrics.loc[
                    run_metrics["infectious_duration"] == duration,
                    "simulation_horizon",
                ].astype(int)
            )

            add_check(
                f"D={duration} original horizon preserved",
                observed == {256},
                observed,
            )

        # D4 has original and extended records.
        d4_horizons = set(
            run_metrics.loc[
                run_metrics["infectious_duration"] == 4,
                "simulation_horizon",
            ].astype(int)
        )

        add_check(
            "D=4 original and extended horizons present",
            d4_horizons == {256, 1024},
            d4_horizons,
        )

        key_columns = [
            "scenario_id",
            "run",
            "infectious_duration",
            "containment_success_probability",
            "policy_id",
        ]

        add_check(
            "No duplicate corrected run keys",
            not run_metrics.duplicated(key_columns).any(),
            "Scenario/run/duration/q/policy uniqueness",
        )

        if "relative_impact_reduction" in run_metrics.columns:
            values = run_metrics[
                "relative_impact_reduction"
            ].dropna()

            add_check(
                "Relative reduction values finite",
                bool(values.map(lambda x: pd.notna(x)).all()),
                f"Non-null records: {len(values)}",
            )

    del run_metrics


# ============================================================
# REPEATED-TRANSMISSION STATISTICS
# ============================================================

validate_expected_files(
    STATISTICS_DIR,
    EXPECTED_STATS_FILES,
    "Repeated-transmission statistics",
)

max_t_path = (
    STATISTICS_DIR
    / "repeated_transmission_paired_max_t_results.csv"
)

if max_t_path.is_file():
    max_t = pd.read_csv(max_t_path)

    add_check(
        "Max-T result file is nonempty",
        len(max_t) > 0,
        f"Rows: {len(max_t)}",
    )

    print("\nRepeated-transmission max-T columns:")
    print(list(max_t.columns))

    print("\nRepeated-transmission max-T row count:")
    print(len(max_t))


# ============================================================
# CONTAINMENT STATISTICS
# ============================================================

validate_expected_files(
    CONTAINMENT_STATISTICS_DIR,
    EXPECTED_CONTAINMENT_STATS_FILES,
    "Containment statistics",
)

containment_max_t_path = (
    CONTAINMENT_STATISTICS_DIR
    / "containment_paired_strategy_comparisons.csv"
)

if containment_max_t_path.is_file():
    containment_comparisons = pd.read_csv(
        containment_max_t_path
    )

    add_check(
        "Containment paired comparisons nonempty",
        len(containment_comparisons) > 0,
        f"Rows: {len(containment_comparisons)}",
    )


# ============================================================
# EXPERIMENT DIRECTORY INVENTORY
# ============================================================

experiments_dir = PROJECT_ROOT / "experiments"

experiment_directories = []

if experiments_dir.is_dir():
    experiment_directories = sorted(
        path for path in experiments_dir.iterdir()
        if path.is_dir()
    )

print("\nExperiment directories:")
for directory in experiment_directories:
    print(f"  {directory.name}")


# ============================================================
# SOURCE AND EXPERIMENT INVENTORY
# ============================================================

for directory in experiment_directories:
    for path in sorted(directory.rglob("*")):
        if not path.is_file():
            continue

        if path.suffix.lower() not in {
            ".csv", ".json", ".txt", ".parquet", ".pt"
        }:
            continue

        # Avoid re-hashing files already inspected.
        if any(
            record["relative_path"]
            == str(path.relative_to(PROJECT_ROOT))
            for record in file_records
        ):
            continue

        try:
            inspect_file(path)
        except Exception as exc:
            add_warning(
                f"Could not inventory {path}: {repr(exc)}"
            )


# ============================================================
# SUMMARY
# ============================================================

passed = sum(
    1 for item in checks if item["status"] == "PASS"
)

failed = sum(
    1 for item in checks if item["status"] == "FAIL"
)

summary = {
    "project": "SeismoTwin",
    "audit_timestamp": datetime.now().isoformat(),
    "project_root": str(PROJECT_ROOT),
    "python_version": sys.version,
    "checks_passed": passed,
    "checks_failed": failed,
    "files_inventoried": len(file_records),
    "warnings": warnings,
    "checks": checks,
    "files": file_records,
}

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

json_path = OUTPUT_DIR / "final_audit_report.json"
csv_path = OUTPUT_DIR / "final_audit_checks.csv"
txt_path = OUTPUT_DIR / "FINAL_AUDIT_SUMMARY.txt"
inventory_path = OUTPUT_DIR / "final_file_inventory.csv"

with open(json_path, "w", encoding="utf-8") as file:
    json.dump(summary, file, indent=2, default=str)

pd.DataFrame(checks).to_csv(csv_path, index=False)

pd.DataFrame(file_records).to_csv(
    inventory_path,
    index=False,
)

with open(txt_path, "w", encoding="utf-8") as file:
    file.write("SEISMOTWIN FINAL PROJECT AUDIT\n")
    file.write("=" * 65 + "\n\n")

    file.write(f"Project: {PROJECT_ROOT}\n")
    file.write(f"Audit time: {summary['audit_timestamp']}\n")
    file.write(f"Python: {sys.version}\n\n")

    file.write(f"Checks passed: {passed}\n")
    file.write(f"Checks failed: {failed}\n")
    file.write(f"Files inventoried: {len(file_records)}\n\n")

    file.write("CHECK RESULTS\n")
    file.write("-" * 65 + "\n")

    for item in checks:
        file.write(
            f"[{item['status']}] {item['check']}\n"
        )
        if item["details"]:
            file.write(f"    {item['details']}\n")

    file.write("\nWARNINGS\n")
    file.write("-" * 65 + "\n")

    if warnings:
        for warning in warnings:
            file.write(f"- {warning}\n")
    else:
        file.write("None\n")

print("\n" + "=" * 75)
print("FINAL AUDIT SUMMARY")
print("=" * 75)

print(f"Checks passed: {passed}")
print(f"Checks failed: {failed}")
print(f"Files inventoried: {len(file_records)}")

print("\nReports saved:")
print(json_path)
print(csv_path)
print(txt_path)
print(inventory_path)

if failed:
    print("\nAUDIT STATUS: REVIEW REQUIRED")
else:
    print("\nAUDIT STATUS: ALL IMPLEMENTED CHECKS PASSED")

print(
    "\nNote: Passing integrity checks does not establish "
    "physical validity or real-world predictive accuracy."
)
