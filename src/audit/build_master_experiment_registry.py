
from pathlib import Path
import csv
import hashlib
import json
import platform
import sys
from datetime import datetime, timezone

import pandas as pd
import sklearn

try:
    import torch
    TORCH_VERSION = torch.__version__
    CUDA_AVAILABLE = torch.cuda.is_available()
except Exception:
    TORCH_VERSION = "Not available"
    CUDA_AVAILABLE = False


# ============================================================
# CONFIGURATION
# ============================================================

ROOT = Path(__file__).resolve().parents[2]

EXPERIMENTS = ROOT / "experiments"
PROCESSED = ROOT / "data" / "processed"
SOURCE = ROOT / "src"

OUTPUT = EXPERIMENTS / "master_reproducibility_audit"

KEY_FILES = [
    "data/processed/buildings_modeling.parquet",
    "data/processed/building_graph_nodes_50m.parquet",
    "data/processed/building_graph_edges_50m.parquet",

    "experiments/spatial_block/spatial_block_predictions.csv",

    "experiments/spatial_mlp_50m/mlp_predictions_with_ids.csv",
    "experiments/spatial_gcn_50m/gcn_predictions.csv",

    "experiments/uncertainty_audit/building_level_uncertainty.csv",
    "experiments/uncertainty_audit/uncertainty_audit_report.txt",

    "experiments/inspection_prioritization/inspection_candidate_scores.csv",
    "experiments/inspection_voi/inspection_voi_budget_comparison.csv",
    "experiments/inspection_voi_robustness/inspection_voi_robustness_metrics.csv",

    "experiments/spatial_disruption_simulation/simulation_run_metrics.csv",
    "experiments/inspection_informed_disruption/inspection_informed_run_metrics.csv",

    "experiments/containment_sensitivity/containment_sensitivity_run_metrics.csv",
    "experiments/containment_sensitivity_statistics/containment_paired_strategy_comparisons.csv",

    "experiments/repeated_transmission_sensitivity_horizon_extension/corrected_complete_results/horizon_corrected_run_metrics.csv",
    "experiments/repeated_transmission_statistics/repeated_transmission_paired_max_t_results.csv",

    "experiments/spatial_feature_ablation/feature_ablation_oof_predictions.csv",
    "experiments/spatial_feature_ablation/feature_ablation_summary.csv",
    "experiments/spatial_feature_ablation/feature_ablation_paired_summary.csv",
]

SOURCE_FILES = [
    "src/inspection/build_inspection_candidate_scores.py",
    "src/inspection/run_inspection_voi_simulation.py",
    "src/inspection/run_inspection_robustness_audit.py",
    "src/inspection/run_within_region_predictive_signal_audit.py",
    "src/inspection/run_spatial_feature_ablation.py",

    "src/simulation/run_spatial_disruption_simulation.py",
    "src/simulation/audit_spatial_disruption_horizon_extended.py",
    "src/simulation/run_inspection_informed_disruption_comparison.py",
    "src/simulation/run_containment_sensitivity_analysis.py",
    "src/simulation/analyze_containment_sensitivity_statistics.py",
    "src/simulation/analyze_containment_multiple_comparison_robustness.py",
    "src/simulation/run_repeated_transmission_sensitivity.py",
    "src/simulation/extend_repeated_transmission_horizon.py",
    "src/simulation/build_horizon_corrected_dataset.py",
    "src/simulation/analyze_repeated_transmission_statistics.py",
]


# ============================================================
# HELPERS
# ============================================================

def sha256_file(path):
    digest = hashlib.sha256()

    with open(path, "rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)

    return digest.hexdigest()


def count_csv_rows(path):
    with open(
        path,
        "r",
        encoding="utf-8-sig",
        newline="",
    ) as file:
        reader = csv.reader(file)
        header = next(reader, None)

        if header is None:
            return 0, []

        rows = sum(1 for _ in reader)

    return rows, header


def relative(path):
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def inspect_file(path):
    result = {
        "path": relative(path),
        "exists": path.exists(),
    }

    if not path.exists():
        return result

    result["size_bytes"] = path.stat().st_size
    result["sha256"] = sha256_file(path)

    suffix = path.suffix.lower()

    if suffix == ".csv":
        try:
            rows, columns = count_csv_rows(path)
            result["data_rows"] = rows
            result["column_count"] = len(columns)
            result["columns"] = columns
        except Exception as error:
            result["csv_read_error"] = str(error)

    elif suffix == ".json":
        try:
            with open(path, "r", encoding="utf-8") as file:
                content = json.load(file)

            result["json_valid"] = True
            result["json_top_level_type"] = type(content).__name__

        except Exception as error:
            result["json_valid"] = False
            result["json_error"] = str(error)

    return result


def collect_files(directories):
    records = []

    for directory in directories:
        if not directory.exists():
            continue

        for path in directory.rglob("*"):
            if not path.is_file():
                continue

            if OUTPUT in path.parents or path == OUTPUT:
                continue

            records.append(inspect_file(path))

    return records


# ============================================================
# MAIN AUDIT
# ============================================================

def main():
    print("=" * 78)
    print("SEISMOTWIN MASTER EXPERIMENT REPRODUCIBILITY REGISTRY")
    print("=" * 78)

    if not ROOT.exists():
        raise FileNotFoundError(ROOT)

    OUTPUT.mkdir(parents=True, exist_ok=True)

    # --------------------------------------------------------
    # Environment
    # --------------------------------------------------------

    environment = {
        "audit_timestamp_utc": datetime.now(
            timezone.utc
        ).isoformat(),
        "project_root": str(ROOT),
        "python_version": sys.version,
        "platform": platform.platform(),
        "pandas_version": pd.__version__,
        "scikit_learn_version": sklearn.__version__,
        "pytorch_version": TORCH_VERSION,
        "cuda_available": CUDA_AVAILABLE,
    }

    # --------------------------------------------------------
    # Full file inventory
    # --------------------------------------------------------

    print("\nScanning experiment and processed-data files...")

    inventory = collect_files([
        EXPERIMENTS,
        PROCESSED,
    ])

    inventory_df = pd.DataFrame(inventory)

    if not inventory_df.empty:
        inventory_df = inventory_df.sort_values(
            "path"
        )

    inventory_path = OUTPUT / "master_file_inventory.csv"

    inventory_df.to_csv(
        inventory_path,
        index=False,
    )

    print(f"Files inventoried: {len(inventory_df):,}")

    # --------------------------------------------------------
    # Key experiment files
    # --------------------------------------------------------

    print("\nChecking key experiment outputs...")

    key_results = []

    for relative_path in KEY_FILES:
        path = ROOT / relative_path
        record = inspect_file(path)
        key_results.append(record)

        status = "FOUND" if record["exists"] else "MISSING"

        print(
            f"[{status}] {relative_path}"
        )

    key_df = pd.DataFrame(key_results)

    key_path = OUTPUT / "master_key_file_audit.csv"

    key_df.to_csv(
        key_path,
        index=False,
    )

    # --------------------------------------------------------
    # Source code inventory
    # --------------------------------------------------------

    print("\nChecking experiment source programs...")

    source_results = []

    for relative_path in SOURCE_FILES:
        path = ROOT / relative_path
        record = inspect_file(path)
        source_results.append(record)

        status = "FOUND" if record["exists"] else "MISSING"

        print(
            f"[{status}] {relative_path}"
        )

    source_df = pd.DataFrame(source_results)

    source_path = OUTPUT / "master_source_code_audit.csv"

    source_df.to_csv(
        source_path,
        index=False,
    )

    # --------------------------------------------------------
    # Experiment configuration inventory
    # --------------------------------------------------------

    print("\nScanning experiment configuration files...")

    config_results = []

    for path in EXPERIMENTS.rglob("*.json"):
        if OUTPUT in path.parents:
            continue

        try:
            with open(path, "r", encoding="utf-8") as file:
                config = json.load(file)

            config_results.append({
                "path": relative(path),
                "valid_json": True,
                "top_level_type": type(config).__name__,
                "top_level_keys": (
                    ", ".join(config.keys())
                    if isinstance(config, dict)
                    else ""
                ),
                "sha256": sha256_file(path),
            })

        except Exception as error:
            config_results.append({
                "path": relative(path),
                "valid_json": False,
                "error": str(error),
            })

    config_df = pd.DataFrame(config_results)

    config_path = OUTPUT / "master_configuration_inventory.csv"

    config_df.to_csv(
        config_path,
        index=False,
    )

    # --------------------------------------------------------
    # Checks
    # --------------------------------------------------------

    missing_key_files = [
        item["path"]
        for item in key_results
        if not item["exists"]
    ]

    missing_source_files = [
        item["path"]
        for item in source_results
        if not item["exists"]
    ]

    invalid_configs = [
        item["path"]
        for item in config_results
        if not item["valid_json"]
    ]

    checks = {
        "key_files_expected": len(KEY_FILES),
        "key_files_found": (
            len(KEY_FILES) - len(missing_key_files)
        ),
        "missing_key_files": missing_key_files,

        "source_files_expected": len(SOURCE_FILES),
        "source_files_found": (
            len(SOURCE_FILES) - len(missing_source_files)
        ),
        "missing_source_files": missing_source_files,

        "configuration_files_found": len(config_results),
        "invalid_configuration_files": invalid_configs,

        "inventory_file_count": len(inventory_df),
    }

    checks_passed = (
        len(missing_key_files) == 0
        and len(missing_source_files) == 0
        and len(invalid_configs) == 0
    )

    report = {
        "project": "SeismoTwin",
        "audit_type": "read_only_reproducibility_registry",
        "environment": environment,
        "checks": checks,
        "audit_status": (
            "ALL REGISTRY CHECKS PASSED"
            if checks_passed
            else "REVIEW REQUIRED"
        ),
        "output_files": [
            "master_file_inventory.csv",
            "master_key_file_audit.csv",
            "master_source_code_audit.csv",
            "master_configuration_inventory.csv",
            "master_reproducibility_report.json",
            "master_reproducibility_report.txt",
        ],
        "limitations": [
            "File presence and hashes do not prove scientific validity.",
            "The audit does not rerun experiments.",
            "The audit does not independently verify every reported metric.",
            "A missing file may indicate a different filename or experiment location.",
            "Hashes identify the inspected file contents at audit time.",
        ],
    }

    json_path = OUTPUT / "master_reproducibility_report.json"

    with open(
        json_path,
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(
            report,
            file,
            indent=4,
        )

    # --------------------------------------------------------
    # Human-readable report
    # --------------------------------------------------------

    lines = [
        "SEISMOTWIN MASTER REPRODUCIBILITY REGISTRY",
        "=" * 65,
        "",
        f"Project root: {ROOT}",
        f"Audit timestamp: {environment['audit_timestamp_utc']}",
        "",
        "ENVIRONMENT",
        "-" * 65,
        f"Python: {environment['python_version']}",
        f"Platform: {environment['platform']}",
        f"Pandas: {environment['pandas_version']}",
        f"Scikit-learn: {environment['scikit_learn_version']}",
        f"PyTorch: {environment['pytorch_version']}",
        f"CUDA available: {environment['cuda_available']}",
        "",
        "FILE INVENTORY",
        "-" * 65,
        f"Files inventoried: {len(inventory_df)}",
        "",
        "KEY OUTPUTS",
        "-" * 65,
        f"Expected: {len(KEY_FILES)}",
        f"Found: {checks['key_files_found']}",
        f"Missing: {len(missing_key_files)}",
        *[f"  MISSING: {item}" for item in missing_key_files],
        "",
        "SOURCE PROGRAMS",
        "-" * 65,
        f"Expected: {len(SOURCE_FILES)}",
        f"Found: {checks['source_files_found']}",
        f"Missing: {len(missing_source_files)}",
        *[f"  MISSING: {item}" for item in missing_source_files],
        "",
        "CONFIGURATIONS",
        "-" * 65,
        f"Found: {len(config_results)}",
        f"Invalid: {len(invalid_configs)}",
        *[f"  INVALID: {item}" for item in invalid_configs],
        "",
        "AUDIT STATUS",
        "-" * 65,
        report["audit_status"],
        "",
        "IMPORTANT",
        "-" * 65,
        *[f"- {item}" for item in report["limitations"]],
    ]

    text_path = OUTPUT / "master_reproducibility_report.txt"

    text_path.write_text(
        "\n".join(lines),
        encoding="utf-8",
    )

    print("\n" + "=" * 78)
    print(report["audit_status"])
    print("=" * 78)

    print(f"\nReport: {text_path}")
    print(f"JSON:   {json_path}")
    print(f"Inventory: {inventory_path}")

    print(
        "\nThis is a file-integrity and reproducibility inventory, "
        "not scientific validation."
    )


if __name__ == "__main__":
    main()
