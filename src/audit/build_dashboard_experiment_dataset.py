
from pathlib import Path
import json

import geopandas as gpd
import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[2]

SPATIAL_PATH = (
    ROOT / "data" / "processed" / "dashboard"
    / "buildings_dashboard.parquet"
)

OUTPUT = (
    ROOT / "data" / "processed" / "dashboard"
    / "experiment_data"
)

INPUTS = {
    "mlp": (
        ROOT / "experiments" / "spatial_mlp_50m"
        / "mlp_predictions_with_ids.csv"
    ),
    "gcn": (
        ROOT / "experiments" / "spatial_gcn_50m"
        / "gcn_predictions.csv"
    ),
    "uncertainty": (
        ROOT / "experiments" / "uncertainty_audit"
        / "building_level_uncertainty.csv"
    ),
    "inspection": (
        ROOT / "experiments" / "inspection_prioritization"
        / "inspection_candidate_scores.csv"
    ),
    "voi": (
        ROOT / "experiments" / "inspection_voi"
        / "inspection_voi_candidate_scores.csv"
    ),
}

SIMULATION_FILES = {
    "repeated_transmission_run_metrics": (
        ROOT / "experiments"
        / "repeated_transmission_sensitivity_horizon_extension"
        / "corrected_complete_results"
        / "horizon_corrected_run_metrics.csv"
    ),
    "repeated_transmission_scenario_summary": (
        ROOT / "experiments"
        / "repeated_transmission_sensitivity_horizon_extension"
        / "corrected_complete_results"
        / "horizon_corrected_scenario_summary.csv"
    ),
    "repeated_transmission_overall_summary": (
        ROOT / "experiments"
        / "repeated_transmission_sensitivity_horizon_extension"
        / "corrected_complete_results"
        / "horizon_corrected_overall_summary.csv"
    ),
    "repeated_transmission_best_policy": (
        ROOT / "experiments"
        / "repeated_transmission_sensitivity_horizon_extension"
        / "corrected_complete_results"
        / "horizon_corrected_best_policy.csv"
    ),
    "repeated_transmission_statistics": (
        ROOT / "experiments" / "repeated_transmission_statistics"
        / "repeated_transmission_paired_max_t_results.csv"
    ),
}


def normalize_id(value):
    if pd.isna(value):
        return None

    if isinstance(value, (int, np.integer)):
        return str(int(value))

    if isinstance(value, (float, np.floating)):
        if not np.isfinite(value):
            return None
        if float(value).is_integer():
            return str(int(value))

    return str(value).strip()


def normalize_region(value):
    if pd.isna(value):
        return None

    return str(value).strip().lower()


def read_building_table(name, path):
    if not path.exists():
        raise FileNotFoundError(
            f"Missing {name} input file:\n{path}"
        )

    frame = pd.read_csv(path)

    if "building_id" not in frame.columns:
        raise ValueError(
            f"{name}: building_id column is missing"
        )

    frame = frame.copy()
    frame["_join_id"] = frame["building_id"].map(normalize_id)

    if frame["_join_id"].isna().any():
        raise ValueError(f"{name}: missing building IDs")

    if frame["_join_id"].duplicated().any():
        duplicates = int(frame["_join_id"].duplicated().sum())
        raise ValueError(
            f"{name}: {duplicates} duplicate building IDs"
        )

    if "region" in frame.columns:
        frame["_region_check"] = frame["region"].map(
            normalize_region
        )

    frame = frame.drop(columns=["building_id"])

    rename = {
        column: f"{name}_{column}"
        for column in frame.columns
        if column not in ["_join_id", "_region_check"]
    }

    frame = frame.rename(columns=rename)

    if "_region_check" in frame.columns:
        frame = frame.rename(
            columns={
                "_region_check": f"{name}_region_check"
            }
        )

    return frame


def main():
    print("=" * 76)
    print("SEISMOTWIN DASHBOARD EXPERIMENT DATA INTEGRATION")
    print("=" * 76)

    OUTPUT.mkdir(parents=True, exist_ok=True)

    if not SPATIAL_PATH.exists():
        raise FileNotFoundError(SPATIAL_PATH)

    spatial = gpd.read_parquet(SPATIAL_PATH)

    required_columns = {
        "building_id",
        "region",
        "damage_lev",
        "geometry",
    }

    missing_columns = required_columns - set(spatial.columns)

    if missing_columns:
        raise ValueError(
            f"Spatial dataset missing columns: "
            f"{sorted(missing_columns)}"
        )

    spatial = spatial.copy()

    spatial["_join_id"] = spatial["building_id"].map(normalize_id)
    spatial["_region_check"] = spatial["region"].map(
        normalize_region
    )

    if spatial["_join_id"].isna().any():
        raise ValueError("Spatial dataset has missing building IDs")

    if spatial["_join_id"].duplicated().any():
        raise ValueError("Spatial dataset has duplicate building IDs")

    base_ids = set(spatial["_join_id"])
    integrated = spatial

    table_reports = []

    for name, path in INPUTS.items():
        print(f"\nChecking {name}...")

        frame = read_building_table(name, path)
        input_ids = set(frame["_join_id"])

        missing_ids = base_ids - input_ids
        unexpected_ids = input_ids - base_ids

        if missing_ids or unexpected_ids:
            raise ValueError(
                f"{name}: ID alignment failed. "
                f"Missing={len(missing_ids)}, "
                f"unexpected={len(unexpected_ids)}"
            )

        region_column = f"{name}_region_check"
        region_check_passed = False

        if region_column in frame.columns:
            check = integrated[
                ["_join_id", "_region_check"]
            ].merge(
                frame[["_join_id", region_column]],
                on="_join_id",
                how="inner",
                validate="one_to_one",
            )

            mismatch = (
                check["_region_check"] != check[region_column]
            )

            if mismatch.any():
                raise ValueError(
                    f"{name}: region mismatch for "
                    f"{int(mismatch.sum())} buildings"
                )

            region_check_passed = True
            frame = frame.drop(columns=[region_column])

        before = len(integrated)

        integrated = integrated.merge(
            frame,
            on="_join_id",
            how="left",
            validate="one_to_one",
        )

        if len(integrated) != before:
            raise ValueError(
                f"{name}: join unexpectedly changed row count"
            )

        table_reports.append({
            "source": name,
            "rows": len(frame),
            "unique_building_ids": len(input_ids),
            "missing_ids": len(missing_ids),
            "unexpected_ids": len(unexpected_ids),
            "region_check": (
                "passed" if region_check_passed
                else "not_available"
            ),
            "join": "one_to_one",
        })

        print(f"  Rows: {len(frame):,}")
        print(f"  Unique IDs: {len(input_ids):,}")
        print("  ID alignment: PASSED")
        print(
            "  Region check: "
            + ("PASSED" if region_check_passed else "NOT AVAILABLE")
        )
        print("  Join: one-to-one")

    # Final integrated dataset integrity checks.
    if len(integrated) != len(spatial):
        raise ValueError("Integrated row count changed")

    if integrated["_join_id"].duplicated().any():
        raise ValueError("Integrated IDs are not unique")

    if set(integrated["_join_id"]) != base_ids:
        raise ValueError("Integrated building IDs changed")

    if integrated.geometry.isna().any():
        raise ValueError("Integrated dataset has missing geometries")

    if integrated.geometry.is_empty.any():
        raise ValueError("Integrated dataset has empty geometries")

    if not integrated.geometry.is_valid.all():
        raise ValueError("Integrated dataset has invalid geometries")

    integrated = integrated.drop(
        columns=["_join_id", "_region_check"]
    )

    # Save canonical integrated spatial dataset.
    output_path = OUTPUT / "buildings_experiment_integrated.parquet"

    integrated.to_parquet(
        output_path,
        index=False,
    )

    # Save non-geometric attributes for inspection and API use.
    attributes = pd.DataFrame(
        integrated.drop(columns="geometry")
    )

    attributes_path = (
        OUTPUT / "building_experiment_attributes.csv"
    )

    attributes.to_csv(
        attributes_path,
        index=False,
    )

    # Register simulation datasets separately.
    # They must not be merged as universal building-level scores.
    simulation_reports = []

    print("\nChecking scenario-dependent simulation outputs...")

    for name, path in SIMULATION_FILES.items():
        if path.exists():
            sample = pd.read_csv(path, nrows=5)

            with open(
                path,
                "r",
                encoding="utf-8-sig",
            ) as file:
                row_count = sum(1 for _ in file) - 1

            simulation_reports.append({
                "name": name,
                "path": str(path.relative_to(ROOT)),
                "exists": True,
                "rows": row_count,
                "columns": sample.columns.tolist(),
                "handling": (
                    "separate scenario-dependent dataset"
                ),
            })

            print(
                f"  {name}: {row_count:,} rows - FOUND"
            )

        else:
            simulation_reports.append({
                "name": name,
                "path": str(path.relative_to(ROOT)),
                "exists": False,
                "handling": "not available",
            })

            print(f"  {name}: NOT FOUND")

    report = {
        "project": "SeismoTwin",
        "integrated_buildings": len(integrated),
        "unique_building_ids": int(
            integrated["building_id"].nunique()
        ),
        "geometry_crs": str(integrated.crs),
        "building_level_sources": table_reports,
        "simulation_sources": simulation_reports,
        "canonical_output": str(
            output_path.relative_to(ROOT)
        ),
        "attribute_output": str(
            attributes_path.relative_to(ROOT)
        ),
        "limitations": [
            "Simulation outputs remain scenario-dependent.",
            "Damage labels are not independently verified ground truth.",
            "Inspection scores are rankings, not observed intervention benefits.",
            "Uncertainty scores are not calibrated probabilities of damage.",
            "This integration validates identifier and region alignment, "
            "not the scientific validity of source predictions.",
        ],
    }

    report_path = (
        OUTPUT / "dashboard_data_integration_manifest.json"
    )

    with open(
        report_path,
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(report, file, indent=4)

    print("\n" + "=" * 76)
    print("DASHBOARD DATA INTEGRATION COMPLETE")
    print("=" * 76)
    print(f"Buildings: {len(integrated):,}")
    print(f"Columns: {len(integrated.columns):,}")
    print(f"Integrated GeoParquet: {output_path}")
    print(f"Attribute CSV: {attributes_path}")
    print(f"Manifest: {report_path}")


if __name__ == "__main__":
    main()
