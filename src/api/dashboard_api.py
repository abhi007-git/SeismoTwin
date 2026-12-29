
import os
from pathlib import Path
from math import floor
from typing import Optional

import geopandas as gpd
import numpy as np
import pandas as pd

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse


# ============================================================
# PATHS AND CONFIGURATION
# ============================================================

ROOT = Path(__file__).resolve().parents[2]

DASHBOARD_DIR = (
    ROOT / "data" / "processed" / "dashboard"
)

INTEGRATED_DIR = (
    DASHBOARD_DIR / "experiment_data"
)

BUILDING_DATA_PATH = (
    INTEGRATED_DIR / "buildings_experiment_integrated.parquet"
)

GEOJSON_FILES = {
    "antakya": DASHBOARD_DIR / "buildings_antakya.geojson",
    "jindires": DASHBOARD_DIR / "buildings_jindires.geojson",
    "nurdagi": DASHBOARD_DIR / "buildings_nurdagi.geojson",
}

SIMULATION_DIR = (
    ROOT / "experiments"
    / "repeated_transmission_sensitivity_horizon_extension"
    / "corrected_complete_results"
)

SIMULATION_FILES = {
    "overall": SIMULATION_DIR / "horizon_corrected_overall_summary.csv",
    "scenario": SIMULATION_DIR / "horizon_corrected_scenario_summary.csv",
    "best_policy": SIMULATION_DIR / "horizon_corrected_best_policy.csv",
    "run_metrics": SIMULATION_DIR / "horizon_corrected_run_metrics.csv",
}

STATISTICS_PATH = (
    ROOT / "experiments"
    / "repeated_transmission_statistics"
    / "repeated_transmission_paired_max_t_results.csv"
)

REGIONS = ["antakya", "jindires", "nurdagi"]

DAMAGE_CLASSES = [1, 2, 3, 4]

STRATEGY_RANK_COLUMNS = {
    "random": {
        "global": "voi_rank_global_random",
        "region_stratified": "voi_rank_region_random",
    },
    "highest_uncertainty": {
        "global": "voi_rank_global_highest_uncertainty",
        "region_stratified": "voi_rank_region_highest_uncertainty",
    },
    "highest_spatial_degree": {
        "global": "voi_rank_global_highest_spatial_degree",
        "region_stratified": "voi_rank_region_highest_spatial_degree",
    },
    "uncertainty_x_connectivity": {
        "global": "voi_rank_global_uncertainty_x_connectivity",
        "region_stratified": "voi_rank_region_uncertainty_x_connectivity",
    },
    "voi_unweighted": {
        "global": "voi_rank_global_voi_unweighted_q{q}",
        "region_stratified": "voi_rank_region_voi_unweighted_q{q}",
    },
    "voi_spatial_weighted": {
        "global": "voi_rank_global_voi_spatial_weighted_q{q}",
        "region_stratified": "voi_rank_region_voi_spatial_weighted_q{q}",
    },
}


# ============================================================
# APPLICATION
# ============================================================

app = FastAPI(
    title="SeismoTwin API",
    description=(
        "Research dashboard API for earthquake building damage, "
        "prediction uncertainty, inspection prioritization and "
        "hypothetical spatial disruption simulations."
    ),
    version="1.0.0",
)

DEFAULT_CORS_ORIGINS = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:4173",
    "http://127.0.0.1:4173",
]

_env_cors = os.getenv("CORS_ALLOWED_ORIGINS") or os.getenv("ALLOWED_ORIGINS") or ""
ALLOWED_CORS_ORIGINS = (
    [origin.strip() for origin in _env_cors.split(",") if origin.strip()]
    if _env_cors.strip()
    else DEFAULT_CORS_ORIGINS
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

from src.api.observatory_routes import router as observatory_router  # noqa: E402

app.include_router(observatory_router)


# ============================================================
# DATA LOADING
# ============================================================

BUILDINGS = None
BUILDING_LOOKUP = None

SIMULATION = {}
STATISTICS = None


def load_data():
    global BUILDINGS
    global BUILDING_LOOKUP
    global SIMULATION
    global STATISTICS

    print("Loading SeismoTwin dashboard datasets...")

    if not BUILDING_DATA_PATH.exists():
        raise FileNotFoundError(BUILDING_DATA_PATH)

    geo = gpd.read_parquet(BUILDING_DATA_PATH)

    if "building_id" not in geo.columns:
        raise ValueError("building_id missing from integrated dataset")

    if geo["building_id"].duplicated().any():
        raise ValueError("Duplicate building IDs in integrated dataset")

    if "region" not in geo.columns:
        raise ValueError("region missing from integrated dataset")

    BUILDINGS = pd.DataFrame(
        geo.drop(columns="geometry")
    ).copy()

    BUILDINGS["region"] = (
        BUILDINGS["region"].astype(str).str.lower()
    )

    BUILDINGS["_id_key"] = (
        BUILDINGS["building_id"].astype(str)
    )

    BUILDING_LOOKUP = BUILDINGS.set_index(
        "_id_key",
        drop=False,
    )

    for name, path in SIMULATION_FILES.items():
        if not path.exists():
            raise FileNotFoundError(path)

        SIMULATION[name] = pd.read_csv(path)

    if not STATISTICS_PATH.exists():
        raise FileNotFoundError(STATISTICS_PATH)

    STATISTICS = pd.read_csv(STATISTICS_PATH)

    if len(BUILDINGS) != 30122:
        raise ValueError(
            f"Expected 30,122 buildings, found {len(BUILDINGS)}"
        )

    if BUILDINGS["_id_key"].nunique() != 30122:
        raise ValueError("Building ID uniqueness validation failed")

    print(f"Buildings loaded: {len(BUILDINGS):,}")

    for name, frame in SIMULATION.items():
        print(f"{name}: {len(frame):,} rows")

    print(f"Statistical comparisons: {len(STATISTICS):,}")
    print("Dashboard data loading complete.")


load_data()


# ============================================================
# SERIALIZATION HELPERS
# ============================================================

def clean_value(value):
    if value is None:
        return None

    if isinstance(value, (np.integer,)):
        return int(value)

    if isinstance(value, (np.floating,)):
        if not np.isfinite(value):
            return None
        return float(value)

    if isinstance(value, (np.bool_,)):
        return bool(value)

    if pd.isna(value):
        return None

    if isinstance(value, (int, float, str, bool)):
        return value

    return str(value)


def clean_record(record):
    return {
        str(key): clean_value(value)
        for key, value in record.items()
    }


def require_region(region):
    region = region.lower()

    if region not in REGIONS:
        raise HTTPException(
            status_code=404,
            detail=f"Unknown region: {region}",
        )

    return region


def require_strategy(strategy):
    if strategy not in STRATEGY_RANK_COLUMNS:
        raise HTTPException(
            status_code=400,
            detail=(
                "Unsupported strategy. Available strategies: "
                + ", ".join(STRATEGY_RANK_COLUMNS.keys())
            ),
        )


# ============================================================
# MODEL METRICS
# ============================================================

def calculate_model_metrics(frame, prefix):
    actual_column = f"{prefix}_actual"
    predicted_column = f"{prefix}_predicted"

    actual = frame[actual_column].astype(int)
    predicted = frame[predicted_column].astype(int)

    confusion = np.zeros((4, 4), dtype=int)

    for actual_value, predicted_value in zip(actual, predicted):
        if actual_value in DAMAGE_CLASSES and predicted_value in DAMAGE_CLASSES:
            confusion[
                actual_value - 1,
                predicted_value - 1,
            ] += 1

    total = int(len(actual))
    accuracy = float(np.mean(actual == predicted))

    class_metrics = []

    for index, damage_class in enumerate(DAMAGE_CLASSES):
        true_positive = confusion[index, index]
        support = int(confusion[index, :].sum())
        predicted_count = int(confusion[:, index].sum())

        precision = (
            true_positive / predicted_count
            if predicted_count else 0.0
        )

        recall = (
            true_positive / support
            if support else 0.0
        )

        f1 = (
            2 * precision * recall / (precision + recall)
            if precision + recall else 0.0
        )

        class_metrics.append({
            "damage_class": damage_class,
            "precision": precision,
            "recall": recall,
            "f1": f1,
            "support": support,
        })

    balanced_accuracy = float(
        np.mean([item["recall"] for item in class_metrics])
    )

    macro_f1 = float(
        np.mean([item["f1"] for item in class_metrics])
    )

    return {
        "model": prefix.upper(),
        "sample_count": total,
        "accuracy": accuracy,
        "balanced_accuracy": balanced_accuracy,
        "macro_f1": macro_f1,
        "class_metrics": class_metrics,
        "confusion_matrix": confusion.tolist(),
        "confusion_matrix_labels": DAMAGE_CLASSES,
    }


# ============================================================
# HEALTH AND OVERVIEW
# ============================================================

@app.get("/")
def root():
    return {
        "project": "SeismoTwin",
        "api": "SeismoTwin API",
        "version": "1.0.0",
        "documentation": "/docs",
        "health": "/api/v1/health",
    }


@app.get("/api/v1/health")
def health():
    return {
        "status": "healthy",
        "project": "SeismoTwin",
        "building_count": len(BUILDINGS),
        "simulation_datasets": {
            name: len(frame)
            for name, frame in SIMULATION.items()
        },
        "statistical_comparisons": len(STATISTICS),
    }


@app.get("/api/v1/overview")
def overview():
    region_counts = (
        BUILDINGS["region"]
        .value_counts()
        .to_dict()
    )

    damage_counts = (
        BUILDINGS["damage_lev"]
        .value_counts()
        .sort_index()
        .to_dict()
    )

    mlp_metrics = calculate_model_metrics(
        BUILDINGS,
        "mlp",
    )

    gcn_metrics = calculate_model_metrics(
        BUILDINGS,
        "gcn",
    )

    return {
        "project": "SeismoTwin",
        "building_count": len(BUILDINGS),
        "region_count": len(region_counts),
        "regions": region_counts,
        "damage_class_distribution": {
            str(key): int(value)
            for key, value in damage_counts.items()
        },
        "model_metrics": {
            "mlp": mlp_metrics,
            "gcn": gcn_metrics,
        },
        "uncertainty": {
            "mean_normalized_entropy": float(
                BUILDINGS[
                    "uncertainty_normalized_entropy"
                ].mean()
            ),
            "model_disagreement_count": int(
                BUILDINGS[
                    "uncertainty_model_disagreement"
                ].astype(bool).sum()
            ),
        },
        "research_qualification": (
            "Model metrics are out-of-fold spatial-validation "
            "results. Damage labels have unresolved independent "
            "ground-truth provenance."
        ),
    }


# ============================================================
# REGIONS AND MAP DATA
# ============================================================

@app.get("/api/v1/regions")
def regions():
    result = []

    for region in REGIONS:
        subset = BUILDINGS[
            BUILDINGS["region"] == region
        ]

        result.append({
            "region": region,
            "building_count": len(subset),
            "damage_distribution": {
                str(key): int(value)
                for key, value in (
                    subset["damage_lev"]
                    .value_counts()
                    .sort_index()
                    .items()
                )
            },
        })

    return {"regions": result}


@app.get("/api/v1/regions/{region}/geojson")
def region_geojson(region: str):
    region = require_region(region)
    path = GEOJSON_FILES[region]

    if not path.exists():
        raise HTTPException(
            status_code=404,
            detail="GeoJSON file not found",
        )

    return FileResponse(
        path,
        media_type="application/geo+json",
        filename=f"buildings_{region}.geojson",
    )


# ============================================================
# BUILDING SEARCH AND DETAILS
# ============================================================

@app.get("/api/v1/buildings")
def buildings(
    region: Optional[str] = None,
    damage_class: Optional[int] = Query(None, ge=1, le=4),
    disagreement: Optional[bool] = None,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
):
    frame = BUILDINGS

    if region:
        region = require_region(region)
        frame = frame[frame["region"] == region]

    if damage_class is not None:
        frame = frame[
            frame["damage_lev"] == damage_class
        ]

    if disagreement is not None and "uncertainty_model_disagreement" in frame.columns:
        mask = frame["uncertainty_model_disagreement"].astype(bool)
        frame = frame[mask if disagreement else ~mask]

    total = len(frame)

    selected = frame.iloc[offset:offset + limit]

    records = []

    for _, row in selected.iterrows():
        records.append({
            "building_id": clean_value(row["building_id"]),
            "region": clean_value(row["region"]),
            "damage_lev": clean_value(row["damage_lev"]),
            "latitude": clean_value(row["latitude"]),
            "longitude": clean_value(row["longitude"]),
            "mlp_predicted": clean_value(row["mlp_predicted"]),
            "gcn_predicted": clean_value(row["gcn_predicted"]),
            "uncertainty": clean_value(
                row["uncertainty_normalized_entropy"]
            ),
            "disagreement": clean_value(
                bool(row["uncertainty_model_disagreement"])
            ) if "uncertainty_model_disagreement" in row.index else None,
            "spatial_degree": clean_value(
                row["inspection_spatial_degree"]
            ) if "inspection_spatial_degree" in row.index else None,
            "inspection_score": clean_value(
                row["inspection_uncertainty_connectivity_score"]
            ),
        })

    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "buildings": records,
    }


@app.get("/api/v1/buildings/{building_id}")
def building_detail(building_id: str):
    key = str(building_id)

    if key not in BUILDING_LOOKUP.index:
        raise HTTPException(
            status_code=404,
            detail="Building not found",
        )

    row = BUILDING_LOOKUP.loc[key]

    if isinstance(row, pd.DataFrame):
        raise HTTPException(
            status_code=500,
            detail="Building ID lookup is not unique",
        )

    fields = [
        "building_id",
        "region",
        "damage_lev",
        "latitude",
        "longitude",
        "dem_raw",
        "epicenter_raw",
        "fault_raw",
        "lithology_raw",
        "pgv_raw",
        "mlp_predicted",
        "mlp_confidence",
        "mlp_entropy",
        "gcn_predicted",
        "gcn_confidence",
        "gcn_entropy",
        "uncertainty_model_disagreement",
        "uncertainty_probability_mean_absolute_difference",
        "uncertainty_normalized_entropy",
        "uncertainty_uncertainty_priority_score",
        "inspection_spatial_degree",
        "inspection_uncertainty_connectivity_score",
        "voi_evsi_unweighted_q75",
        "voi_evsi_spatial_weighted_q75",
    ]

    probabilities = {}

    for model in ["mlp", "gcn"]:
        probabilities[model] = {
            f"class_{damage_class}": clean_value(
                row[f"{model}_p_class_{damage_class}"]
            )
            for damage_class in DAMAGE_CLASSES
        }

    return {
        "building": {
            field: clean_value(row[field])
            for field in fields
            if field in row.index
        },
        "class_probabilities": probabilities,
        "qualification": (
            "The displayed damage label is the supplied damage_lev "
            "category; its independent ground-truth provenance "
            "has not been established."
        ),
    }


# ============================================================
# INSPECTION PRIORITIZATION
# ============================================================

def allocate_region_quotas(total_budget):
    population = (
        BUILDINGS["region"]
        .value_counts()
        .reindex(REGIONS, fill_value=0)
    )

    exact = population / population.sum() * total_budget
    quotas = exact.apply(floor).astype(int)

    remaining = total_budget - int(quotas.sum())

    fractional = (
        exact - quotas
    ).sort_values(ascending=False)

    for region in fractional.index[:remaining]:
        quotas.loc[region] += 1

    return quotas.to_dict()


@app.get("/api/v1/inspection/rankings")
def inspection_rankings(
    strategy: str = "voi_spatial_weighted",
    allocation: str = "global",
    budget_fraction: float = Query(0.05, gt=0, le=0.10),
    reliability: int = Query(75),
    region: Optional[str] = None,
    limit: int = Query(100, ge=1, le=1000),
):
    require_strategy(strategy)

    if allocation not in ["global", "region_stratified"]:
        raise HTTPException(
            status_code=400,
            detail="Allocation must be global or region_stratified",
        )

    if reliability not in [60, 75, 90]:
        raise HTTPException(
            status_code=400,
            detail="Reliability must be 60, 75 or 90",
        )

    if region:
        region = require_region(region)

    column_template = STRATEGY_RANK_COLUMNS[strategy][allocation]

    rank_column = column_template.format(q=reliability)

    if rank_column not in BUILDINGS.columns:
        raise HTTPException(
            status_code=500,
            detail=f"Ranking column unavailable: {rank_column}",
        )

    total_budget = max(
        1,
        int(round(len(BUILDINGS) * budget_fraction)),
    )

    frame = BUILDINGS.copy()

    if region:
        frame = frame[frame["region"] == region]

    if allocation == "global":
        selected = frame.sort_values(
            rank_column,
            ascending=True,
        ).head(total_budget)

        quotas = None

    else:
        quotas = allocate_region_quotas(total_budget)

        if region:
            quotas = {region: quotas[region]}

        selected_parts = []

        for region_name, quota in quotas.items():
            subset = frame[
                frame["region"] == region_name
            ]

            selected_parts.append(
                subset.sort_values(
                    rank_column,
                    ascending=True,
                ).head(quota)
            )

        selected = pd.concat(
            selected_parts,
            ignore_index=False,
        )

    selected = selected.sort_values(
        rank_column,
        ascending=True,
    )

    records = []

    for _, row in selected.head(limit).iterrows():
        records.append({
            "building_id": clean_value(row["building_id"]),
            "region": clean_value(row["region"]),
            "damage_lev": clean_value(row["damage_lev"]),
            "rank": clean_value(row[rank_column]),
            "spatial_degree": clean_value(
                row.get("voi_spatial_degree")
            ),
            "normalized_entropy": clean_value(
                row.get("voi_normalized_entropy")
            ),
            "evsi_unweighted": clean_value(
                row.get(f"voi_evsi_unweighted_q{reliability}")
            ),
            "evsi_spatial_weighted": clean_value(
                row.get(f"voi_evsi_spatial_weighted_q{reliability}")
            ),
            "latitude": clean_value(row["latitude"]),
            "longitude": clean_value(row["longitude"]),
        })

    return {
        "strategy": strategy,
        "allocation": allocation,
        "budget_fraction": budget_fraction,
        "reliability": reliability,
        "ranking_column": rank_column,
        "requested_budget": total_budget,
        "selected_total": len(selected),
        "returned": len(records),
        "region_quotas": quotas,
        "rankings": records,
        "qualification": (
            "These are simulated inspection-priority rankings, "
            "not observed inspection benefits or verified "
            "real-world infrastructure criticality."
        ),
    }


# ============================================================
# SIMULATION RESULTS
# ============================================================

@app.get("/api/v1/simulations/overall")
def simulation_overall(
    infectious_duration: Optional[int] = None,
    containment_success_probability: Optional[float] = None,
    strategy: Optional[str] = None,
    allocation: Optional[str] = None,
    budget_fraction: Optional[float] = None,
):
    frame = SIMULATION["overall"].copy()

    filters = {
        "infectious_duration": infectious_duration,
        "containment_success_probability": containment_success_probability,
        "strategy": strategy,
        "allocation": allocation,
        "budget_fraction": budget_fraction,
    }

    for column, value in filters.items():
        if value is None:
            continue

        if column in [
            "containment_success_probability",
            "budget_fraction",
        ]:
            frame = frame[
                np.isclose(
                    frame[column].astype(float),
                    float(value),
                )
            ]
        else:
            frame = frame[frame[column] == value]

    return {
        "count": len(frame),
        "filters": filters,
        "results": [
            clean_record(row)
            for row in frame.to_dict(orient="records")
        ],
        "qualification": (
            "Simulation results are conditional on the assumed "
            "proximity graph, transmission process and containment "
            "model. They are not measured earthquake impact reductions."
        ),
    }


@app.get("/api/v1/simulations/best-policy")
def simulation_best_policy(
    infectious_duration: Optional[int] = None,
    containment_success_probability: Optional[float] = None,
    allocation: Optional[str] = None,
    budget_fraction: Optional[float] = None,
):
    frame = SIMULATION["best_policy"].copy()

    filters = {
        "infectious_duration": infectious_duration,
        "containment_success_probability": containment_success_probability,
        "allocation": allocation,
        "budget_fraction": budget_fraction,
    }

    for column, value in filters.items():
        if value is None:
            continue

        if column in [
            "containment_success_probability",
            "budget_fraction",
        ]:
            frame = frame[
                np.isclose(
                    frame[column].astype(float),
                    float(value),
                )
            ]
        else:
            frame = frame[frame[column] == value]

    return {
        "count": len(frame),
        "results": [
            clean_record(row)
            for row in frame.to_dict(orient="records")
        ],
    }


@app.get("/api/v1/simulations/scenarios")
def simulation_scenarios(
    infectious_duration: Optional[int] = None,
    containment_success_probability: Optional[float] = None,
    strategy: Optional[str] = None,
    allocation: Optional[str] = None,
    budget_fraction: Optional[float] = None,
):
    frame = SIMULATION["scenario"].copy()

    filters = {
        "infectious_duration": infectious_duration,
        "containment_success_probability": containment_success_probability,
        "strategy": strategy,
        "allocation": allocation,
        "budget_fraction": budget_fraction,
    }

    for column, value in filters.items():
        if value is None:
            continue

        if column in [
            "containment_success_probability",
            "budget_fraction",
        ]:
            frame = frame[
                np.isclose(
                    frame[column].astype(float),
                    float(value),
                )
            ]
        else:
            frame = frame[frame[column] == value]

    return {
        "count": len(frame),
        "results": [
            clean_record(row)
            for row in frame.to_dict(orient="records")
        ],
    }


# ============================================================
# STATISTICAL EVIDENCE
# ============================================================

@app.get("/api/v1/statistics/comparisons")
def statistical_comparisons(
    infectious_duration: Optional[int] = None,
    metric: Optional[str] = None,
    containment_success_probability: Optional[float] = None,
    allocation: Optional[str] = None,
    budget_fraction: Optional[float] = None,
):
    frame = STATISTICS.copy()

    filters = {
        "infectious_duration": infectious_duration,
        "metric": metric,
        "containment_success_probability": containment_success_probability,
        "allocation": allocation,
        "budget_fraction": budget_fraction,
    }

    for column, value in filters.items():
        if value is None:
            continue

        if column in [
            "containment_success_probability",
            "budget_fraction",
        ]:
            frame = frame[
                np.isclose(
                    frame[column].astype(float),
                    float(value),
                )
            ]
        else:
            frame = frame[frame[column] == value]

    return {
        "count": len(frame),
        "results": [
            clean_record(row)
            for row in frame.to_dict(orient="records")
        ],
        "interpretation": (
            "Intervals are simultaneous max-T bootstrap intervals "
            "within each infectious-duration and metric comparison "
            "family. They do not account for physical-model uncertainty."
        ),
    }


# ============================================================
# STARTUP MESSAGE
# ============================================================

if __name__ == "__main__":
    import uvicorn

    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", "8000"))
    reload_flag = os.getenv("UVICORN_RELOAD", "true").lower() in ("1", "true", "yes")
    uvicorn.run(
        "src.api.dashboard_api:app",
        host=host,
        port=port,
        reload=reload_flag,
    )
