from __future__ import annotations

import io
from typing import Literal, Optional

import pandas as pd
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from src.api import observatory_service as svc


router = APIRouter(prefix="/api/v1", tags=["observatory"])


def _get_app_state():
    # Imported lazily to avoid circular imports with dashboard_api
    from src.api import dashboard_api as api

    return api


class PredictRequest(BaseModel):
    model_type: Literal["mlp", "gcn"]
    region: Literal["antakya", "jindires", "nurdagi"]
    fold: int = Field(1, ge=1, le=5)
    loss_method: Optional[str] = None
    building_id: Optional[str] = None
    features: Optional[dict[str, float]] = None


class SimulationJobRequest(BaseModel):
    strategy: Literal[
        "random",
        "highest_uncertainty",
        "highest_spatial_degree",
        "uncertainty_x_connectivity",
        "voi_unweighted",
        "voi_spatial_weighted",
    ] = "voi_spatial_weighted"
    allocation: Literal["global", "region_stratified"] = "global"
    budget_fraction: float = Field(0.05, gt=0.0, le=0.15)
    reliability: Literal[60, 75, 90] = 75
    containment_success_probability: float = Field(0.7, ge=0.0, le=1.0)
    infectious_duration: int = Field(2, ge=1, le=6)
    seed_fraction: float = Field(0.005, ge=0.0005, le=0.05)
    transmission_probability: float = Field(0.03, ge=0.005, le=0.20)
    runs: int = Field(10, ge=1, le=30)
    max_steps: int = Field(256, ge=32, le=1024)
    region: Optional[Literal["antakya", "jindires", "nurdagi"]] = None
    seed: int = 20261219


class DatasetInspectRequest(BaseModel):
    filename: str
    format: Literal["csv", "geojson"]
    content: str


class ExplainBuildingRequest(BaseModel):
    building_id: str
    fold: int = Field(1, ge=1, le=5)
    region: Optional[Literal["antakya", "jindires", "nurdagi"]] = None


class StrategyCompareRequest(BaseModel):
    strategies: list[str] = Field(
        default_factory=lambda: [
            "random",
            "highest_uncertainty",
            "highest_spatial_degree",
            "voi_spatial_weighted",
        ],
        min_length=2,
        max_length=6,
    )
    allocation: Literal["global", "region_stratified"] = "global"
    budget_fraction: float = Field(0.05, gt=0.0, le=0.10)
    reliability: Literal[60, 75, 90] = 75
    region: Optional[Literal["antakya", "jindires", "nurdagi"]] = None


# ============================================================
# VIEWPORT & GRAPH ROUTES
# ============================================================

@router.get("/buildings/viewport")
def buildings_viewport(
    region: Optional[str] = None,
    min_lon: Optional[float] = None,
    max_lon: Optional[float] = None,
    min_lat: Optional[float] = None,
    max_lat: Optional[float] = None,
    limit: int = Query(500, ge=1, le=2000),
):
    api = _get_app_state()
    frame = api.BUILDINGS
    if region:
        reg = api.require_region(region)
        frame = frame[frame["region"] == reg]

    if None not in (min_lon, max_lon, min_lat, max_lat):
        frame = frame[
            (frame["longitude"] >= float(min_lon))
            & (frame["longitude"] <= float(max_lon))
            & (frame["latitude"] >= float(min_lat))
            & (frame["latitude"] <= float(max_lat))
        ]

    total = len(frame)
    selected = frame.iloc[:limit]
    records = [
        {
            "building_id": api.clean_value(row["building_id"]),
            "region": api.clean_value(row["region"]),
            "damage_lev": api.clean_value(row["damage_lev"]),
            "latitude": api.clean_value(row["latitude"]),
            "longitude": api.clean_value(row["longitude"]),
            "mlp_predicted": api.clean_value(row["mlp_predicted"]),
            "gcn_predicted": api.clean_value(row["gcn_predicted"]),
            "uncertainty": api.clean_value(row["uncertainty_normalized_entropy"]),
            "spatial_degree": api.clean_value(row["inspection_spatial_degree"]),
            "inspection_score": api.clean_value(row["inspection_uncertainty_connectivity_score"]),
            "voi_evsi_spatial_weighted_q75": api.clean_value(row["voi_evsi_spatial_weighted_q75"]),
        }
        for _, row in selected.iterrows()
    ]
    return {"total": total, "returned": len(records), "buildings": records}


@router.get("/graph/summary")
def graph_summary():
    api = _get_app_state()
    return svc.get_graph_summary(api.BUILDINGS)


@router.get("/graph/building/{building_id}/neighbors")
def graph_building_neighbors(
    building_id: str,
    hops: int = Query(1, ge=1, le=2),
    limit: int = Query(120, ge=1, le=400),
):
    api = _get_app_state()
    return svc.get_building_neighbors(api.BUILDINGS, building_id, hops=hops, limit=limit)


@router.get("/graph/edges")
def graph_edges(
    region: str = "nurdagi",
    min_lon: Optional[float] = None,
    max_lon: Optional[float] = None,
    min_lat: Optional[float] = None,
    max_lat: Optional[float] = None,
    limit: int = Query(1500, ge=1, le=3000),
):
    api = _get_app_state()
    return svc.get_graph_edges_sample(
        api.BUILDINGS,
        region=region,
        min_lon=min_lon,
        max_lon=max_lon,
        min_lat=min_lat,
        max_lat=max_lat,
        limit=limit,
    )


# ============================================================
# MODEL REGISTRY & PYTORCH INFERENCE
# ============================================================

@router.get("/models/registry")
def models_registry():
    return svc.get_model_registry()


@router.post("/models/predict")
def models_predict(req: PredictRequest):
    api = _get_app_state()
    return svc.run_model_prediction(
        buildings_df=api.BUILDINGS,
        model_type=req.model_type,
        region=req.region,
        fold=req.fold,
        loss_method=req.loss_method,
        building_id=req.building_id,
        features=req.features,
    )


@router.post("/models/explain")
def models_explain(req: ExplainBuildingRequest):
    api = _get_app_state()
    return svc.explain_building_prediction(
        buildings_df=api.BUILDINGS,
        building_id=req.building_id,
        fold=req.fold,
        region=req.region,
    )


@router.post("/inspection/compare")
def inspection_compare(req: StrategyCompareRequest):
    api = _get_app_state()
    return svc.compare_inspection_strategies(
        buildings_df=api.BUILDINGS,
        strategies=req.strategies,
        allocation=req.allocation,
        budget_fraction=req.budget_fraction,
        reliability=req.reliability,
        region=req.region,
    )


@router.get("/experiments/robustness")
def experiments_robustness():
    return svc.get_robustness_experiments()


# ============================================================
# CONDITIONAL SIMULATION BACKGROUND JOBS
# ============================================================

@router.post("/jobs/simulations")
def create_simulation_job(req: SimulationJobRequest):
    api = _get_app_state()
    return svc.submit_simulation_job(req.model_dump(), api.BUILDINGS)


@router.get("/jobs")
def get_all_jobs():
    return {"jobs": svc.list_jobs()}


@router.get("/jobs/{job_id}")
def get_single_job(job_id: str):
    return svc.get_job(job_id)


@router.post("/jobs/{job_id}/cancel")
def cancel_single_job(job_id: str):
    return svc.cancel_job(job_id)


# ============================================================
# EVIDENCE, DATASETS & EXPORTS
# ============================================================

@router.get("/evidence/summary")
def evidence_summary():
    return svc.get_evidence_summary()


@router.get("/datasets/summary")
def datasets_summary():
    api = _get_app_state()
    return svc.get_datasets_summary(
        buildings_df=api.BUILDINGS,
        geojson_files=api.GEOJSON_FILES,
        simulation_tables=api.SIMULATION,
        statistics_df=api.STATISTICS,
    )


@router.post("/datasets/inspect-upload")
def datasets_inspect_upload(req: DatasetInspectRequest):
    return svc.inspect_uploaded_dataset(req.filename, req.format, req.content)


@router.get("/export/buildings.csv")
def export_buildings_csv(
    region: Optional[str] = None,
    damage_class: Optional[int] = Query(None, ge=1, le=4),
    limit: int = Query(1000, ge=1, le=30122),
):
    api = _get_app_state()
    frame = api.BUILDINGS
    if region:
        reg = api.require_region(region)
        frame = frame[frame["region"] == reg]
    if damage_class is not None:
        frame = frame[frame["damage_lev"] == damage_class]

    cols = [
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
        "gcn_predicted",
        "uncertainty_normalized_entropy",
        "inspection_spatial_degree",
        "inspection_uncertainty_connectivity_score",
        "voi_evsi_unweighted_q75",
        "voi_evsi_spatial_weighted_q75",
    ]
    available = [c for c in cols if c in frame.columns]
    buf = io.StringIO()
    frame[available].head(limit).to_csv(buf, index=False)
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="seismotwin_buildings.csv"'},
    )


@router.get("/export/rankings.csv")
def export_rankings_csv(
    strategy: str = "voi_spatial_weighted",
    allocation: str = "global",
    budget_fraction: float = Query(0.05, gt=0, le=0.10),
    reliability: int = Query(75),
    region: Optional[str] = None,
    limit: int = Query(1000, ge=1, le=3500),
):
    api = _get_app_state()
    res = api.inspection_rankings(
        strategy=strategy,
        allocation=allocation,
        budget_fraction=budget_fraction,
        reliability=reliability,
        region=region,
        limit=limit,
    )
    df = pd.DataFrame(res["rankings"])
    if df.empty:
        raise HTTPException(status_code=404, detail="No rankings to export.")
    buf = io.StringIO()
    df.to_csv(buf, index=False)
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="seismotwin_rankings_{strategy}.csv"'},
    )


@router.get("/export/simulations.csv")
def export_simulations_csv(
    infectious_duration: Optional[int] = None,
    containment_success_probability: Optional[float] = None,
    allocation: Optional[str] = None,
):
    api = _get_app_state()
    res = api.simulation_overall(
        infectious_duration=infectious_duration,
        containment_success_probability=containment_success_probability,
        allocation=allocation,
    )
    df = pd.DataFrame(res["results"])
    if df.empty:
        raise HTTPException(status_code=404, detail="No simulation rows matched filters.")
    buf = io.StringIO()
    df.to_csv(buf, index=False)
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="seismotwin_simulations_overall.csv"'},
    )
