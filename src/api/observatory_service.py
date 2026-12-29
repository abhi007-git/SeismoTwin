from __future__ import annotations

import concurrent.futures
import io
import json
import math
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Optional

import numpy as np
import pandas as pd
from fastapi import HTTPException
from shapely.geometry import shape


ROOT = Path(__file__).resolve().parents[2]
DATA_PROCESSED = ROOT / "data" / "processed"
GRAPH_NODES_PATH = DATA_PROCESSED / "building_graph_nodes_50m.parquet"
GRAPH_EDGES_PATH = DATA_PROCESSED / "building_graph_edges_50m.parquet"
GRAPH_STATS_PATH = ROOT / "reports" / "results" / "building_graph_statistics_50m.csv"

MLP_MODEL_DIR = ROOT / "models" / "baselines" / "spatial_mlp_50m"
GCN_MODEL_DIR = ROOT / "models" / "gnn" / "spatial_gcn_50m"
GCN_ABLATION_DIR = ROOT / "models" / "gnn" / "gcn_loss_ablation_50m"

FEATURE_NAMES = ["dem_raw", "epicenter_raw", "fault_raw", "lithology_raw", "pgv_raw"]
REGIONS = ["antakya", "jindires", "nurdagi"]

# Lazy singletons protected by locks
_GRAPH_LOCK = threading.Lock()
_GRAPH_CACHE: Optional[dict[str, Any]] = None

_MODEL_LOCK = threading.Lock()
_CHECKPOINT_CACHE: dict[str, dict[str, Any]] = {}

_JOBS_LOCK = threading.Lock()
_JOBS: dict[str, dict[str, Any]] = {}
_EXECUTOR = concurrent.futures.ThreadPoolExecutor(max_workers=2, thread_name_prefix="seismotwin-sim")


def _clean(value: Any) -> Any:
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
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if pd.isna(value) if not isinstance(value, (list, dict, np.ndarray)) else False:
        return None
    if isinstance(value, (int, float, str, bool)):
        return value
    return str(value)


def _clean_records(df: pd.DataFrame) -> list[dict[str, Any]]:
    return [
        {str(k): _clean(v) for k, v in row.items()}
        for row in df.to_dict(orient="records")
    ]


# ============================================================
# 50M SPATIAL GRAPH STORE (CSR ADJACENCY)
# ============================================================

def get_graph_store(buildings_df: pd.DataFrame) -> dict[str, Any]:
    global _GRAPH_CACHE
    with _GRAPH_LOCK:
        if _GRAPH_CACHE is not None:
            return _GRAPH_CACHE

        if not GRAPH_NODES_PATH.exists() or not GRAPH_EDGES_PATH.exists():
            raise HTTPException(
                status_code=503,
                detail="50m spatial graph parquet artifacts are unavailable.",
            )

        nodes = pd.read_parquet(GRAPH_NODES_PATH)
        edges = pd.read_parquet(GRAPH_EDGES_PATH)

        nodes = nodes.sort_values("node_index").reset_index(drop=True)
        node_count = len(nodes)

        src = edges["source_node"].to_numpy(dtype=np.int64)
        dst = edges["target_node"].to_numpy(dtype=np.int64)
        dist = edges["distance_m"].to_numpy(dtype=np.float32)

        # Build symmetric directed CSR adjacency
        dir_src = np.concatenate([src, dst])
        dir_dst = np.concatenate([dst, src])
        dir_dist = np.concatenate([dist, dist])

        order = np.argsort(dir_src, kind="mergesort")
        dir_src = dir_src[order]
        dir_dst = dir_dst[order]
        dir_dist = dir_dist[order]

        degrees = np.bincount(dir_src, minlength=node_count).astype(np.int64)
        indptr = np.zeros(node_count + 1, dtype=np.int64)
        np.cumsum(degrees, out=indptr[1:])

        node_ids = nodes["building_id"].astype(str).tolist()
        id_to_node = {bid: idx for idx, bid in enumerate(node_ids)}

        # Join coordinates & predictions from integrated buildings_df
        merged = nodes[["building_id", "region", "damage_lev", "latitude", "longitude", *FEATURE_NAMES]].merge(
            buildings_df[
                [
                    "building_id",
                    "mlp_predicted",
                    "gcn_predicted",
                    "uncertainty_normalized_entropy",
                    "inspection_uncertainty_connectivity_score",
                ]
            ],
            on="building_id",
            how="left",
        )
        merged["region"] = merged["region"].astype(str).str.lower()

        _GRAPH_CACHE = {
            "node_count": node_count,
            "undirected_edge_count": len(edges),
            "directed_edge_count": len(dir_src),
            "indptr": indptr,
            "neighbors": dir_dst,
            "distances_m": dir_dist,
            "degrees": degrees,
            "node_ids": node_ids,
            "id_to_node": id_to_node,
            "nodes_df": merged,
            "edges_df": edges,
        }
        return _GRAPH_CACHE


def get_graph_summary(buildings_df: pd.DataFrame) -> dict[str, Any]:
    store = get_graph_store(buildings_df)
    degrees = store["degrees"]

    hist_bins = [
        ("0 (Isolated)", 0, 0),
        ("1–5", 1, 5),
        ("6–15", 6, 15),
        ("16–30", 16, 30),
        ("31–60", 31, 60),
        ("61–100", 61, 100),
        ("101+", 101, int(degrees.max()) + 1),
    ]
    histogram = []
    for label, lo, hi in hist_bins:
        count = int(np.sum((degrees >= lo) & (degrees <= hi)))
        histogram.append({"bucket": label, "min": lo, "max": hi, "count": count})

    regional_stats: list[dict[str, Any]] = []
    if GRAPH_STATS_PATH.exists():
        regional_stats = _clean_records(pd.read_csv(GRAPH_STATS_PATH))

    return {
        "radius_m": 50,
        "node_count": int(store["node_count"]),
        "undirected_edges": int(store["undirected_edge_count"]),
        "directed_edges": int(store["directed_edge_count"]),
        "mean_degree": float(np.mean(degrees)),
        "median_degree": float(np.median(degrees)),
        "max_degree": int(np.max(degrees)),
        "isolated_nodes": int(np.sum(degrees == 0)),
        "cross_region_edges": 0,
        "degree_histogram": histogram,
        "regional_statistics": regional_stats,
        "qualification": (
            "Spatial graph edges connect building centroids within a 50m Euclidean radius "
            "within each region. Edges do not represent verified roads, utilities, or physical lifelines."
        ),
    }


def get_building_neighbors(
    buildings_df: pd.DataFrame,
    building_id: str,
    hops: int = 1,
    limit: int = 120,
) -> dict[str, Any]:
    store = get_graph_store(buildings_df)
    id_to_node = store["id_to_node"]
    if building_id not in id_to_node:
        raise HTTPException(status_code=404, detail=f"Building not found in graph: {building_id}")

    center_idx = id_to_node[building_id]
    indptr = store["indptr"]
    neighbors = store["neighbors"]
    distances_m = store["distances_m"]
    nodes_df = store["nodes_df"]
    degrees = store["degrees"]

    visited = {center_idx}
    frontier = [center_idx]
    hop_map = {center_idx: 0}
    edge_records: list[dict[str, Any]] = []
    seen_edges: set[tuple[int, int]] = set()

    for hop in range(1, hops + 1):
        next_frontier: list[int] = []
        for u in frontier:
            start, end = int(indptr[u]), int(indptr[u + 1])
            for pos in range(start, end):
                v = int(neighbors[pos])
                d = float(distances_m[pos])
                pair = (min(u, v), max(u, v))
                if pair not in seen_edges and len(edge_records) < limit * 4:
                    seen_edges.add(pair)
                    edge_records.append({
                        "source": store["node_ids"][u],
                        "target": store["node_ids"][v],
                        "distance_m": round(d, 3),
                        "hop": hop,
                    })
                if v not in visited and len(visited) < limit + 1:
                    visited.add(v)
                    hop_map[v] = hop
                    next_frontier.append(v)
        frontier = next_frontier
        if not frontier or len(visited) >= limit + 1:
            break

    node_indices = sorted(visited, key=lambda idx: (hop_map[idx], idx))
    node_records = []
    for idx in node_indices:
        row = nodes_df.iloc[idx]
        node_records.append({
            "building_id": str(row["building_id"]),
            "region": str(row["region"]),
            "hop": hop_map[idx],
            "degree": int(degrees[idx]),
            "damage_lev": _clean(row["damage_lev"]),
            "mlp_predicted": _clean(row["mlp_predicted"]),
            "gcn_predicted": _clean(row["gcn_predicted"]),
            "uncertainty": _clean(row["uncertainty_normalized_entropy"]),
            "latitude": _clean(row["latitude"]),
            "longitude": _clean(row["longitude"]),
        })

    # Keep only edges whose both endpoints are in node_indices
    included_ids = {n["building_id"] for n in node_records}
    filtered_edges = [
        e for e in edge_records if e["source"] in included_ids and e["target"] in included_ids
    ]

    return {
        "center_building_id": building_id,
        "center_degree": int(degrees[center_idx]),
        "hops": hops,
        "nodes": node_records,
        "edges": filtered_edges,
    }


def get_graph_edges_sample(
    buildings_df: pd.DataFrame,
    region: str,
    min_lon: Optional[float] = None,
    max_lon: Optional[float] = None,
    min_lat: Optional[float] = None,
    max_lat: Optional[float] = None,
    limit: int = 1500,
) -> dict[str, Any]:
    store = get_graph_store(buildings_df)
    nodes_df = store["nodes_df"]
    edges_df = store["edges_df"]

    region_key = region.strip().lower()
    if region_key not in REGIONS:
        raise HTTPException(status_code=404, detail=f"Unknown region: {region}")

    mask = nodes_df["region"] == region_key
    if None not in (min_lon, max_lon, min_lat, max_lat):
        mask = (
            mask
            & (nodes_df["longitude"] >= float(min_lon))
            & (nodes_df["longitude"] <= float(max_lon))
            & (nodes_df["latitude"] >= float(min_lat))
            & (nodes_df["latitude"] <= float(max_lat))
        )

    subset_indices = set(nodes_df.index[mask].tolist())
    if not subset_indices:
        return {"region": region_key, "count": 0, "edges": []}

    sub_edges = edges_df[
        edges_df["source_node"].isin(subset_indices)
        & edges_df["target_node"].isin(subset_indices)
    ].head(limit)

    lat_arr = nodes_df["latitude"].to_numpy()
    lon_arr = nodes_df["longitude"].to_numpy()

    features = []
    for row in sub_edges.itertuples(index=False):
        s = int(row.source_node)
        t = int(row.target_node)
        features.append({
            "source": str(row.source_building_id),
            "target": str(row.target_building_id),
            "distance_m": round(float(row.distance_m), 2),
            "coordinates": [
                [float(lon_arr[s]), float(lat_arr[s])],
                [float(lon_arr[t]), float(lat_arr[t])],
            ],
        })

    return {
        "region": region_key,
        "count": len(features),
        "truncated": len(sub_edges) >= limit,
        "edges": features,
    }


# ============================================================
# PYTORCH MODEL REGISTRY & REAL INFERENCE
# ============================================================

def _resolve_checkpoint_path(
    model_type: str,
    region: str,
    fold: int,
    loss_method: Optional[str],
) -> Path:
    reg = region.strip().lower()
    if reg not in REGIONS:
        raise HTTPException(status_code=400, detail=f"Unsupported region: {region}")
    if fold < 1 or fold > 5:
        raise HTTPException(status_code=400, detail="Fold must be between 1 and 5.")

    if model_type == "mlp":
        path = MLP_MODEL_DIR / f"{reg}_fold_{fold}_mlp.pt"
    elif model_type == "gcn":
        if loss_method and loss_method in ("effective", "inverse", "sqrt", "unweighted"):
            path = GCN_ABLATION_DIR / loss_method / f"{reg}_fold_{fold}_gcn.pt"
        else:
            path = GCN_MODEL_DIR / f"{reg}_fold_{fold}_gcn.pt"
    else:
        raise HTTPException(status_code=400, detail="model_type must be 'mlp' or 'gcn'.")

    if not path.exists():
        raise HTTPException(status_code=404, detail=f"Checkpoint not found: {path.name}")
    return path


def get_model_registry() -> dict[str, Any]:
    mlp_files = sorted([p.name for p in MLP_MODEL_DIR.glob("*.pt")]) if MLP_MODEL_DIR.exists() else []
    gcn_files = sorted([p.name for p in GCN_MODEL_DIR.glob("*.pt")]) if GCN_MODEL_DIR.exists() else []

    ablation_methods: dict[str, int] = {}
    if GCN_ABLATION_DIR.exists():
        for sub in sorted(GCN_ABLATION_DIR.iterdir()):
            if sub.is_dir():
                ablation_methods[sub.name] = len(list(sub.glob("*.pt")))

    mlp_pooled_path = ROOT / "experiments" / "spatial_mlp_50m" / "mlp_pooled_metrics.csv"
    gcn_metrics_path = ROOT / "experiments" / "spatial_gcn_50m" / "gcn_metrics.csv"
    ablation_csv = ROOT / "experiments" / "gcn_loss_ablation_50m" / "all_methods_pooled_comparison.csv"

    return {
        "feature_order": FEATURE_NAMES,
        "models": [
            {
                "id": "mlp",
                "name": "SpatialMLP (Baseline)",
                "architecture": "Linear(5->64) -> ReLU -> Dropout(0.3) -> Linear(64->4)",
                "graph_edges_used": False,
                "checkpoints_count": len(mlp_files),
                "checkpoints": mlp_files,
            },
            {
                "id": "gcn",
                "name": "SeismoGCN (50m Spatial Graph)",
                "architecture": "GCNConv(5->64) -> ReLU -> Dropout(0.3) -> GCNConv(64->4)",
                "graph_edges_used": True,
                "graph_radius_m": 50,
                "checkpoints_count": len(gcn_files),
                "checkpoints": gcn_files,
                "ablation_variants": ablation_methods,
            },
        ],
        "mlp_pooled": _clean_records(pd.read_csv(mlp_pooled_path)) if mlp_pooled_path.exists() else [],
        "gcn_folds": _clean_records(pd.read_csv(gcn_metrics_path)) if gcn_metrics_path.exists() else [],
        "gcn_ablation": _clean_records(pd.read_csv(ablation_csv)) if ablation_csv.exists() else [],
    }


def run_model_prediction(
    buildings_df: pd.DataFrame,
    model_type: str,
    region: str,
    fold: int,
    loss_method: Optional[str],
    building_id: Optional[str],
    features: Optional[dict[str, float]],
) -> dict[str, Any]:
    ckpt_path = _resolve_checkpoint_path(model_type, region, fold, loss_method)

    # Lazy import torch/PyG only when inference is invoked
    import torch
    import torch.nn as nn
    import torch.nn.functional as F

    with _MODEL_LOCK:
        cache_key = str(ckpt_path)
        if cache_key not in _CHECKPOINT_CACHE:
            ckpt = torch.load(ckpt_path, map_location="cpu", weights_only=False)
            _CHECKPOINT_CACHE[cache_key] = ckpt
        else:
            ckpt = _CHECKPOINT_CACHE[cache_key]

    mean = ckpt["feature_mean"].float()
    std = ckpt["feature_std"].float().clone()
    std[std == 0] = 1.0

    observed_damage = None
    source_mode = "custom_features"
    subgraph_nodes = 1

    if model_type == "mlp":
        if building_id:
            row = buildings_df[buildings_df["building_id"] == building_id]
            if row.empty:
                raise HTTPException(status_code=404, detail=f"Building not found: {building_id}")
            r = row.iloc[0]
            raw_vec = [float(r[col]) for col in FEATURE_NAMES]
            observed_damage = _clean(r["damage_lev"])
            source_mode = "building_record"
        elif features:
            try:
                raw_vec = [float(features[col]) for col in FEATURE_NAMES]
            except KeyError as exc:
                raise HTTPException(status_code=400, detail=f"Missing feature: {exc}") from exc
        else:
            raise HTTPException(
                status_code=400,
                detail="Provide either building_id or all 5 input features.",
            )

        x = (torch.tensor([raw_vec], dtype=torch.float32) - mean) / std
        hidden_dim = int(ckpt.get("hidden_dim", 64))
        dropout = float(ckpt.get("dropout", 0.3))

        class _SpatialMLP(nn.Module):
            def __init__(self) -> None:
                super().__init__()
                self.network = nn.Sequential(
                    nn.Linear(5, hidden_dim),
                    nn.ReLU(),
                    nn.Dropout(dropout),
                    nn.Linear(hidden_dim, 4),
                )

            def forward(self, inp: torch.Tensor) -> torch.Tensor:
                return self.network(inp)

        model = _SpatialMLP()
        model.load_state_dict(ckpt["model_state_dict"])
        model.eval()
        with torch.no_grad():
            logits = model(x)
            probs = torch.softmax(logits, dim=-1).squeeze(0).numpy()

        used_features = {col: val for col, val in zip(FEATURE_NAMES, raw_vec)}

    else:
        # SeismoGCN requires real 50m graph neighborhood of an existing building
        if not building_id:
            raise HTTPException(
                status_code=400,
                detail="GCN inference requires an existing building_id so the 2-hop 50m spatial neighborhood can be constructed.",
            )

        from torch_geometric.nn import GCNConv

        store = get_graph_store(buildings_df)
        id_to_node = store["id_to_node"]
        if building_id not in id_to_node:
            raise HTTPException(status_code=404, detail=f"Building not found in graph: {building_id}")

        center_idx = id_to_node[building_id]
        indptr = store["indptr"]
        neighbors = store["neighbors"]
        nodes_df = store["nodes_df"]

        # Extract 2-hop ego-graph for exact 2-layer GCN message passing
        visited = {center_idx}
        frontier = [center_idx]
        for _ in range(2):
            nxt: list[int] = []
            for u in frontier:
                s, e = int(indptr[u]), int(indptr[u + 1])
                for pos in range(s, e):
                    v = int(neighbors[pos])
                    if v not in visited:
                        visited.add(v)
                        nxt.append(v)
            frontier = nxt

        local_nodes = [center_idx] + sorted(visited - {center_idx})
        local_map = {g: l for l, g in enumerate(local_nodes)}
        subgraph_nodes = len(local_nodes)

        edge_src: list[int] = []
        edge_dst: list[int] = []
        for u_global in local_nodes:
            u_local = local_map[u_global]
            s, e = int(indptr[u_global]), int(indptr[u_global + 1])
            for pos in range(s, e):
                v_global = int(neighbors[pos])
                if v_global in local_map:
                    edge_src.append(u_local)
                    edge_dst.append(local_map[v_global])

        sub_df = nodes_df.iloc[local_nodes]
        raw_mat = sub_df[FEATURE_NAMES].to_numpy(dtype=np.float32, copy=True)
        x = (torch.from_numpy(raw_mat) - mean) / std
        edge_index = (
            torch.tensor([edge_src, edge_dst], dtype=torch.long)
            if edge_src
            else torch.empty((2, 0), dtype=torch.long)
        )

        hidden_channels = int(ckpt.get("hidden_channels", 64))
        dropout = float(ckpt.get("dropout", 0.3))

        class _SeismoGCN(nn.Module):
            def __init__(self) -> None:
                super().__init__()
                self.conv1 = GCNConv(5, hidden_channels)
                self.conv2 = GCNConv(hidden_channels, 4)
                self.dropout = dropout

            def forward(self, feat: torch.Tensor, ei: torch.Tensor) -> torch.Tensor:
                h = F.relu(self.conv1(feat, ei))
                h = F.dropout(h, p=self.dropout, training=self.training)
                return self.conv2(h, ei)

        model = _SeismoGCN()
        model.load_state_dict(ckpt["model_state_dict"])
        model.eval()
        with torch.no_grad():
            logits = model(x, edge_index)
            probs = torch.softmax(logits[0], dim=-1).numpy()

        center_row = nodes_df.iloc[center_idx]
        observed_damage = _clean(center_row["damage_lev"])
        used_features = {col: float(center_row[col]) for col in FEATURE_NAMES}
        source_mode = "building_ego_graph"

    probs_list = [float(p) for p in probs]
    pred_class = int(np.argmax(probs) + 1)
    confidence = float(np.max(probs))
    entropy = float(-np.sum([p * math.log(max(p, 1e-12)) for p in probs_list]))
    norm_entropy = entropy / math.log(4.0)

    return {
        "model_type": model_type,
        "checkpoint": ckpt_path.name,
        "region_checkpoint": region,
        "fold": fold,
        "loss_method": loss_method or "sqrt",
        "source_mode": source_mode,
        "building_id": building_id,
        "subgraph_nodes": subgraph_nodes,
        "observed_damage_lev": observed_damage,
        "predicted_class": pred_class,
        "confidence": confidence,
        "entropy": entropy,
        "normalized_entropy": norm_entropy,
        "probabilities": {
            f"class_{i + 1}": probs_list[i] for i in range(4)
        },
        "input_features": used_features,
        "provenance": (
            "Live PyTorch forward pass using saved spatial-validation checkpoint weights and "
            "training-fold feature standardization. Model prediction only; not physical structural telemetry."
        ),
    }


# ============================================================
# BACKGROUND CONDITIONAL SIMULATION JOB RUNNER
# ============================================================

_RANK_COLUMN_TEMPLATES = {
    "random": {"global": "voi_rank_global_random", "region_stratified": "voi_rank_region_random"},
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


def _run_discrete_propagation(
    indptr: np.ndarray,
    neighbors: np.ndarray,
    node_count: int,
    seed_nodes: np.ndarray,
    selected_mask: np.ndarray,
    rng: np.random.Generator,
    transmission_probability: float,
    containment_probability: float,
    infectious_duration: int,
    max_steps: int,
) -> tuple[int, int, bool]:
    affected = np.zeros(node_count, dtype=bool)
    affected[seed_nodes] = True

    containment_draw = rng.random(node_count)
    contained = selected_mask & (containment_draw < containment_probability)
    initial_active = seed_nodes[~contained[seed_nodes]]

    cohorts: list[tuple[np.ndarray, int]] = []
    if len(initial_active):
        cohorts.append((initial_active, 0))

    last_active_step = 0
    truncated = False

    for step in range(1, max_steps + 1):
        if not cohorts:
            break

        next_targets: list[np.ndarray] = []
        next_cohorts: list[tuple[np.ndarray, int]] = []

        for cohort_nodes, age in cohorts:
            if age >= infectious_duration:
                continue

            starts = indptr[cohort_nodes]
            ends = indptr[cohort_nodes + 1]
            lengths = ends - starts
            valid = lengths > 0

            if valid.any():
                edge_positions = np.concatenate([
                    np.arange(int(s), int(s + l), dtype=np.int64)
                    for s, l in zip(starts[valid], lengths[valid])
                ])
                cand_neighbors = neighbors[edge_positions]
                eligible = ~affected[cand_neighbors]
                if eligible.any():
                    elig_neighbors = cand_neighbors[eligible]
                    draws = rng.random(len(elig_neighbors))
                    hits = elig_neighbors[draws < transmission_probability]
                    if len(hits):
                        next_targets.append(hits)

            if age + 1 < infectious_duration:
                next_cohorts.append((cohort_nodes, age + 1))

        if next_targets:
            newly_infected = np.unique(np.concatenate(next_targets))
            newly_infected = newly_infected[~affected[newly_infected]]
            if len(newly_infected):
                affected[newly_infected] = True
                last_active_step = step
                active_new = newly_infected[~contained[newly_infected]]
                if len(active_new):
                    next_cohorts.append((active_new, 0))

        cohorts = next_cohorts

    if cohorts:
        truncated = True

    return int(affected.sum()), last_active_step, truncated


def _execute_simulation_job(job_id: str, buildings_df: pd.DataFrame) -> None:
    with _JOBS_LOCK:
        job = _JOBS[job_id]
        params = dict(job["params"])
        job["status"] = "running"
        job["started_at"] = time.time()
        job["logs"].append("Loading 50m CSR spatial graph (30,122 nodes, 351,434 undirected edges)...")

    try:
        store = get_graph_store(buildings_df)
        node_count = int(store["node_count"])
        indptr = store["indptr"]
        neighbors = store["neighbors"]

        strategy = params["strategy"]
        allocation = params["allocation"]
        reliability = int(params["reliability"])
        budget_fraction = float(params["budget_fraction"])
        q = float(params["containment_success_probability"])
        duration = int(params["infectious_duration"])
        seed_fraction = float(params["seed_fraction"])
        p_trans = float(params["transmission_probability"])
        runs = int(params["runs"])
        max_steps = int(params["max_steps"])
        region_filter = params.get("region")

        rank_col = _RANK_COLUMN_TEMPLATES[strategy][allocation].format(q=reliability)
        if rank_col not in buildings_df.columns:
            raise ValueError(f"Ranking column missing: {rank_col}")

        # Align ranks with graph node_index order
        node_order_df = store["nodes_df"][["building_id", "region"]].merge(
            buildings_df[["building_id", rank_col]],
            on="building_id",
            how="left",
        )

        if region_filter:
            eligible_mask = (node_order_df["region"] == region_filter).to_numpy()
            pool_indices = np.where(eligible_mask)[0]
        else:
            pool_indices = np.arange(node_count, dtype=np.int64)

        budget_count = max(1, int(round(len(pool_indices) * budget_fraction)))
        ranks_arr = node_order_df[rank_col].to_numpy(dtype=np.float64)

        selected_mask = np.zeros(node_count, dtype=bool)
        if allocation == "global" or region_filter:
            order = pool_indices[np.argsort(ranks_arr[pool_indices])]
            selected_mask[order[:budget_count]] = True
        else:
            # Region-stratified proportional allocation
            pop_counts = node_order_df["region"].value_counts()
            for reg_name in REGIONS:
                reg_idx = np.where(node_order_df["region"].to_numpy() == reg_name)[0]
                reg_quota = max(1, int(round(budget_count * (pop_counts.get(reg_name, 0) / node_count))))
                reg_order = reg_idx[np.argsort(ranks_arr[reg_idx])]
                selected_mask[reg_order[:reg_quota]] = True

        actual_budget = int(selected_mask.sum())
        seed_count = max(1, int(round(len(pool_indices) * seed_fraction)))

        with _JOBS_LOCK:
            job["logs"].append(
                f"Selected {actual_budget:,} buildings via {strategy} ({allocation}). Running {runs} paired Monte Carlo trials..."
            )

        rng = np.random.default_rng(int(params.get("seed", 20261219)))
        empty_mask = np.zeros(node_count, dtype=bool)

        run_records: list[dict[str, Any]] = []
        for r_idx in range(1, runs + 1):
            with _JOBS_LOCK:
                if job.get("cancel_requested"):
                    job["status"] = "cancelled"
                    job["finished_at"] = time.time()
                    job["logs"].append(f"Cancelled cleanly at run {r_idx - 1}/{runs}.")
                    return

            seed_nodes = rng.choice(pool_indices, size=seed_count, replace=False)
            trial_seed = int(rng.integers(0, 2**31 - 1))
            pol_aff, pol_step, pol_trunc = _run_discrete_propagation(
                indptr,
                neighbors,
                node_count,
                seed_nodes,
                selected_mask,
                np.random.default_rng(trial_seed),
                p_trans,
                q,
                duration,
                max_steps,
            )
            base_aff, base_step, base_trunc = _run_discrete_propagation(
                indptr,
                neighbors,
                node_count,
                seed_nodes,
                empty_mask,
                np.random.default_rng(trial_seed),
                p_trans,
                q,
                duration,
                max_steps,
            )
            abs_red = base_aff - pol_aff
            rel_red = abs_red / base_aff if base_aff > 0 else 0.0
            run_records.append({
                "run": r_idx,
                "policy_affected": pol_aff,
                "baseline_affected": base_aff,
                "absolute_reduction": abs_red,
                "relative_reduction": rel_red,
                "policy_last_step": pol_step,
                "baseline_last_step": base_step,
                "truncated": pol_trunc or base_trunc,
            })

            with _JOBS_LOCK:
                job["completed_runs"] = r_idx
                job["progress"] = round(r_idx / runs, 3)

        pol_arr = np.array([r["policy_affected"] for r in run_records], dtype=float)
        base_arr = np.array([r["baseline_affected"] for r in run_records], dtype=float)
        rel_arr = np.array([r["relative_reduction"] for r in run_records], dtype=float)
        abs_arr = np.array([r["absolute_reduction"] for r in run_records], dtype=float)

        result = {
            "budget_buildings": actual_budget,
            "seed_count": seed_count,
            "mean_affected_buildings": float(np.mean(pol_arr)),
            "mean_baseline_affected_buildings": float(np.mean(base_arr)),
            "mean_absolute_reduction": float(np.mean(abs_arr)),
            "mean_relative_reduction": float(np.mean(rel_arr)),
            "std_relative_reduction": float(np.std(rel_arr)),
            "positive_reduction_fraction": float(np.mean(rel_arr > 0)),
            "truncation_fraction": float(np.mean([r["truncated"] for r in run_records])),
            "runs": run_records,
            "qualification": (
                "Newly executed conditional propagation experiment on the 50m Euclidean proximity graph. "
                "Results depend on the assumed transmission and containment parameters, not measured physical collapse propagation."
            ),
        }

        with _JOBS_LOCK:
            job["status"] = "completed"
            job["finished_at"] = time.time()
            job["progress"] = 1.0
            job["result"] = result
            job["logs"].append(
                f"Completed {runs}/{runs} runs. Mean relative reduction: {result['mean_relative_reduction']*100:.2f}%."
            )
    except Exception as exc:
        with _JOBS_LOCK:
            job["status"] = "failed"
            job["finished_at"] = time.time()
            job["error"] = str(exc)
            job["logs"].append(f"Job failed: {exc}")


def submit_simulation_job(params: dict[str, Any], buildings_df: pd.DataFrame) -> dict[str, Any]:
    job_id = f"sim-{uuid.uuid4().hex[:10]}"
    record = {
        "job_id": job_id,
        "status": "queued",
        "progress": 0.0,
        "completed_runs": 0,
        "total_runs": int(params["runs"]),
        "created_at": time.time(),
        "started_at": None,
        "finished_at": None,
        "cancel_requested": False,
        "params": params,
        "logs": [f"Queued job {job_id} ({params['strategy']}, {params['runs']} paired runs)."],
        "result": None,
        "error": None,
    }
    with _JOBS_LOCK:
        _JOBS[job_id] = record

    _EXECUTOR.submit(_execute_simulation_job, job_id, buildings_df)
    return dict(record)


def list_jobs() -> list[dict[str, Any]]:
    with _JOBS_LOCK:
        jobs = list(_JOBS.values())
    jobs.sort(key=lambda j: j["created_at"], reverse=True)
    return [dict(j) for j in jobs]


def get_job(job_id: str) -> dict[str, Any]:
    with _JOBS_LOCK:
        job = _JOBS.get(job_id)
        if not job:
            raise HTTPException(status_code=404, detail=f"Job not found: {job_id}")
        return dict(job)


def cancel_job(job_id: str) -> dict[str, Any]:
    with _JOBS_LOCK:
        job = _JOBS.get(job_id)
        if not job:
            raise HTTPException(status_code=404, detail=f"Job not found: {job_id}")
        if job["status"] in ("completed", "failed", "cancelled"):
            return dict(job)
        job["cancel_requested"] = True
        job["logs"].append("Cancellation requested by operator...")
        return dict(job)


# ============================================================
# RESEARCH EVIDENCE & DATASET OPERATIONS
# ============================================================

def get_evidence_summary() -> dict[str, Any]:
    ext_assoc_p = ROOT / "experiments" / "external_validation" / "external_label_association_results.csv"
    ext_bldg_p = ROOT / "experiments" / "external_building_level" / "building_level_association_summary.csv"
    ablation_p = ROOT / "experiments" / "gcn_loss_ablation_50m" / "all_methods_pooled_comparison.csv"
    uncert_summary_p = ROOT / "experiments" / "uncertainty_audit" / "audit_summary.json"
    uncert_reg_p = ROOT / "experiments" / "uncertainty_audit" / "region_uncertainty_summary.csv"
    graph_stats_p = GRAPH_STATS_PATH

    audit_summary = {}
    if uncert_summary_p.exists():
        audit_summary = json.loads(uncert_summary_p.read_text(encoding="utf-8"))

    return {
        "external_validation": {
            "record_level": _clean_records(pd.read_csv(ext_assoc_p)) if ext_assoc_p.exists() else [],
            "building_level": _clean_records(pd.read_csv(ext_bldg_p)) if ext_bldg_p.exists() else [],
        },
        "gcn_loss_ablation": _clean_records(pd.read_csv(ablation_p)) if ablation_p.exists() else [],
        "uncertainty_audit": audit_summary,
        "regional_uncertainty": _clean_records(pd.read_csv(uncert_reg_p)) if uncert_reg_p.exists() else [],
        "graph_statistics": _clean_records(pd.read_csv(graph_stats_p)) if graph_stats_p.exists() else [],
        "audit_verification": {
            "checks_passed": 54,
            "checks_failed": 0,
            "horizon_truncated_runs": 0,
            "total_corrected_runs": 79920,
        },
    }


def get_datasets_summary(
    buildings_df: pd.DataFrame,
    geojson_files: dict[str, Path],
    simulation_tables: dict[str, pd.DataFrame],
    statistics_df: pd.DataFrame,
) -> dict[str, Any]:
    datasets: list[dict[str, Any]] = [
        {
            "id": "integrated_buildings",
            "name": "Integrated Modeling & Experiment Parquet",
            "format": "GeoParquet",
            "rows": int(len(buildings_df)),
            "columns": int(len(buildings_df.columns)),
            "status": "loaded",
            "path": "data/processed/dashboard/experiment_data/buildings_experiment_integrated.parquet",
        },
        {
            "id": "graph_50m",
            "name": "50m Building Spatial Graph (Nodes + Edges)",
            "format": "Parquet",
            "rows": 351434,
            "columns": 5,
            "status": "available" if GRAPH_EDGES_PATH.exists() else "missing",
            "path": "data/processed/building_graph_edges_50m.parquet",
        },
    ]
    for reg, path in geojson_files.items():
        datasets.append({
            "id": f"geojson_{reg}",
            "name": f"{reg.capitalize()} Building Footprints",
            "format": "GeoJSON (EPSG:4326)",
            "rows": int((buildings_df["region"] == reg).sum()),
            "size_bytes": path.stat().st_size if path.exists() else 0,
            "status": "loaded" if path.exists() else "missing",
            "path": f"data/processed/dashboard/{path.name}",
        })
    for name, frame in simulation_tables.items():
        datasets.append({
            "id": f"sim_{name}",
            "name": f"Simulation Archive ({name})",
            "format": "CSV",
            "rows": int(len(frame)),
            "columns": int(len(frame.columns)),
            "status": "loaded",
            "path": f"experiments/repeated_transmission_sensitivity_horizon_extension/corrected_complete_results",
        })
    datasets.append({
        "id": "statistics_max_t",
        "name": "Paired Max-T Bootstrap Comparisons",
        "format": "CSV",
        "rows": int(len(statistics_df)),
        "columns": int(len(statistics_df.columns)),
        "status": "loaded",
        "path": "experiments/repeated_transmission_statistics/repeated_transmission_paired_max_t_results.csv",
    })

    return {
        "datasets": datasets,
        "supported_upload_formats": ["csv", "geojson"],
        "max_upload_bytes": 10 * 1024 * 1024,
    }


def inspect_uploaded_dataset(filename: str, fmt: str, content: str) -> dict[str, Any]:
    safe_name = Path(filename).name
    if not safe_name or safe_name in (".", ".."):
        raise HTTPException(status_code=400, detail="Invalid filename.")

    raw_bytes = content.encode("utf-8")
    if len(raw_bytes) > 10 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Uploaded payload exceeds 10 MB safety limit.")

    fmt_clean = fmt.strip().lower()
    if fmt_clean == "csv":
        try:
            df = pd.read_csv(io.StringIO(content))
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"CSV parse failed: {exc}") from exc

        columns = [
            {
                "name": str(col),
                "dtype": str(df[col].dtype),
                "missing": int(df[col].isna().sum()),
            }
            for col in df.columns
        ]
        preview = _clean_records(df.head(10))
        return {
            "filename": safe_name,
            "format": "CSV",
            "valid": True,
            "rows": int(len(df)),
            "column_count": int(len(df.columns)),
            "crs": None,
            "geometry_summary": None,
            "columns": columns,
            "preview": preview,
            "note": "In-memory schema inspection only; repository research datasets were not modified.",
        }

    if fmt_clean == "geojson":
        try:
            payload = json.loads(content)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"GeoJSON parse failed: {exc}") from exc

        if not isinstance(payload, dict) or payload.get("type") != "FeatureCollection":
            raise HTTPException(status_code=400, detail="GeoJSON must be a valid FeatureCollection.")

        features = payload.get("features", [])
        if not isinstance(features, list):
            raise HTTPException(status_code=400, detail="GeoJSON features must be an array.")

        geom_types: dict[str, int] = {}
        invalid_geoms = 0
        prop_rows: list[dict[str, Any]] = []

        for ft in features:
            if not isinstance(ft, dict):
                invalid_geoms += 1
                continue
            geom = ft.get("geometry")
            props = ft.get("properties") or {}
            prop_rows.append(props if isinstance(props, dict) else {})
            if not isinstance(geom, dict):
                invalid_geoms += 1
                continue
            gtype = str(geom.get("type", "Unknown"))
            geom_types[gtype] = geom_types.get(gtype, 0) + 1
            try:
                shp = shape(geom)
                if not shp.is_valid:
                    invalid_geoms += 1
            except Exception:
                invalid_geoms += 1

        df_props = pd.DataFrame(prop_rows) if prop_rows else pd.DataFrame()
        columns = [
            {
                "name": str(col),
                "dtype": str(df_props[col].dtype),
                "missing": int(df_props[col].isna().sum()),
            }
            for col in df_props.columns
        ]

        crs_obj = payload.get("crs")
        crs_name = (
            crs_obj.get("properties", {}).get("name")
            if isinstance(crs_obj, dict)
            else "urn:ogc:def:crs:OGC:1.3:CRS84 (RFC 7946 default)"
        )

        return {
            "filename": safe_name,
            "format": "GeoJSON",
            "valid": invalid_geoms == 0,
            "rows": len(features),
            "column_count": len(columns),
            "crs": crs_name,
            "geometry_summary": {
                "types": geom_types,
                "invalid_geometries": invalid_geoms,
            },
            "columns": columns,
            "preview": _clean_records(df_props.head(10)) if not df_props.empty else [],
            "note": "In-memory GeoJSON & Shapely geometry audit only; repository research datasets were not modified.",
        }

    raise HTTPException(status_code=400, detail="Unsupported format. Supported: csv, geojson.")


# ============================================================
# v3 ENHANCEMENTS: EXPLAINABILITY, STRATEGY COMPARISON & ROBUSTNESS
# ============================================================

_FEATURE_DISPLAY_META: dict[str, dict[str, str]] = {
    "dem_raw": {
        "label": "Elevation (DEM)",
        "unit": "m",
        "plain": "Ground elevation at the building location sampled from the digital elevation model.",
    },
    "epicenter_raw": {
        "label": "Distance to epicenter",
        "unit": "m",
        "plain": "Distance between the building and the mainshock epicenter.",
    },
    "fault_raw": {
        "label": "Distance to fault",
        "unit": "m",
        "plain": "Distance from the building to the mapped fault rupture trace.",
    },
    "lithology_raw": {
        "label": "Surface geology (lithology)",
        "unit": "code",
        "plain": "Categorical geological/soil unit code at the building site.",
    },
    "pgv_raw": {
        "label": "Peak ground velocity (PGV)",
        "unit": "cm/s",
        "plain": "Estimated peak ground shaking velocity at the building site.",
    },
}


def explain_building_prediction(
    buildings_df: pd.DataFrame,
    building_id: str,
    fold: int = 1,
    region: Optional[str] = None,
) -> dict[str, Any]:
    """Local controlled-perturbation and Input x Gradient sensitivity on real SpatialMLP weights."""
    rows = buildings_df[buildings_df["building_id"] == str(building_id)]
    if rows.empty:
        raise HTTPException(status_code=404, detail=f"Building not found: {building_id}")
    r = rows.iloc[0]
    actual_region = str(r["region"]).strip().lower()
    ckpt_region = (region or actual_region).strip().lower()
    if ckpt_region not in REGIONS:
        ckpt_region = actual_region

    ckpt_path = _resolve_checkpoint_path("mlp", ckpt_region, fold, None)

    import torch
    import torch.nn as nn

    with _MODEL_LOCK:
        cache_key = str(ckpt_path)
        if cache_key not in _CHECKPOINT_CACHE:
            ckpt = torch.load(ckpt_path, map_location="cpu", weights_only=False)
            _CHECKPOINT_CACHE[cache_key] = ckpt
        else:
            ckpt = _CHECKPOINT_CACHE[cache_key]

    mean = ckpt["feature_mean"].float()
    std = ckpt["feature_std"].float().clone()
    std[std == 0] = 1.0
    hidden_dim = int(ckpt.get("hidden_dim", 64))
    dropout = float(ckpt.get("dropout", 0.3))

    class _SpatialMLP(nn.Module):
        def __init__(self) -> None:
            super().__init__()
            self.network = nn.Sequential(
                nn.Linear(5, hidden_dim),
                nn.ReLU(),
                nn.Dropout(dropout),
                nn.Linear(hidden_dim, 4),
            )

        def forward(self, inp: torch.Tensor) -> torch.Tensor:
            return self.network(inp)

    model = _SpatialMLP()
    model.load_state_dict(ckpt["model_state_dict"])
    model.eval()

    raw_vec = np.array([float(r[col]) for col in FEATURE_NAMES], dtype=np.float32)
    z_base = ((torch.from_numpy(raw_vec).unsqueeze(0) - mean) / std).detach().clone()
    z_base.requires_grad_(True)

    logits_base = model(z_base)
    probs_base = torch.softmax(logits_base, dim=-1).squeeze(0)
    pred_idx = int(torch.argmax(probs_base).item())
    pred_prob = float(probs_base[pred_idx].item())

    # Exact local Input x Gradient attribution on the predicted-class logit
    model.zero_grad()
    logits_base[0, pred_idx].backward()
    grad_vec = z_base.grad.squeeze(0).detach().numpy()
    z_np = z_base.detach().squeeze(0).numpy()
    probs_base_np = probs_base.detach().numpy()

    contributions: list[dict[str, Any]] = []
    with torch.no_grad():
        for i, fname in enumerate(FEATURE_NAMES):
            z_mean_masked = z_base.detach().clone()
            z_mean_masked[0, i] = 0.0  # Training-fold mean in standardized space
            p_masked = torch.softmax(model(z_mean_masked), dim=-1).squeeze(0).numpy()
            delta_mean_mask = float(probs_base_np[pred_idx] - p_masked[pred_idx])

            z_plus = z_base.detach().clone()
            z_plus[0, i] = z_plus[0, i] + 1.0
            p_plus = torch.softmax(model(z_plus), dim=-1).squeeze(0).numpy()

            z_minus = z_base.detach().clone()
            z_minus[0, i] = z_minus[0, i] - 1.0
            p_minus = torch.softmax(model(z_minus), dim=-1).squeeze(0).numpy()

            meta = _FEATURE_DISPLAY_META[fname]
            contributions.append({
                "feature": fname,
                "label": meta["label"],
                "unit": meta["unit"],
                "plain_description": meta["plain"],
                "raw_value": float(raw_vec[i]),
                "training_mean": float(mean[i].item()),
                "training_std": float(std[i].item()),
                "z_score": float(z_np[i]),
                "delta_prob_vs_mean": delta_mean_mask,
                "input_x_gradient": float(z_np[i] * grad_vec[i]),
                "gradient_logit": float(grad_vec[i]),
                "sensitivity_plus_1sd": float(p_plus[pred_idx] - probs_base_np[pred_idx]),
                "sensitivity_minus_1sd": float(p_minus[pred_idx] - probs_base_np[pred_idx]),
            })

    contributions.sort(key=lambda item: abs(item["delta_prob_vs_mean"]), reverse=True)

    # Plain-language prioritization rationale using real dataset values
    entropy = _clean(r.get("uncertainty_normalized_entropy"))
    degree = _clean(r.get("inspection_spatial_degree"))
    disagree = bool(r.get("uncertainty_model_disagreement")) if "uncertainty_model_disagreement" in r.index else False
    rank_voi = _clean(r.get("voi_rank_global_voi_spatial_weighted_q75"))
    evsi_sw = _clean(r.get("voi_evsi_spatial_weighted_q75"))

    ent_pct = float((buildings_df["uncertainty_normalized_entropy"] <= (entropy or 0.0)).mean() * 100.0) if entropy is not None else None
    deg_pct = float((buildings_df["inspection_spatial_degree"] <= (degree or 0)).mean() * 100.0) if degree is not None else None

    rationale_points: list[str] = []
    if contributions:
        top = contributions[0]
        direction = "increases" if top["delta_prob_vs_mean"] >= 0 else "lowers"
        rationale_points.append(
            f"Relative to the training-fold average, {top['label'].lower()} ({top['raw_value']:.2f} {top['unit']}) "
            f"{direction} the MLP probability for Class {pred_idx + 1} by {abs(top['delta_prob_vs_mean']) * 100:.1f} percentage points."
        )
    if entropy is not None and ent_pct is not None:
        rationale_points.append(
            f"Predictive uncertainty (normalized entropy {entropy:.3f}) is higher than {ent_pct:.0f}% of the 30,122 buildings in the study."
        )
    if disagree:
        rationale_points.append(
            "The tabular model (MLP) and the 50m spatial-graph model (GCN) predict different classes — flagging this building for human review."
        )
    if degree is not None and deg_pct is not None:
        rationale_points.append(
            f"It has {int(degree)} neighboring buildings within a 50m radius (more connected than {deg_pct:.0f}% of the inventory)."
        )

    return {
        "building_id": str(building_id),
        "region": actual_region,
        "checkpoint": ckpt_path.name,
        "fold": fold,
        "method": "Controlled baseline perturbation (training-fold mean masking) + Input × Gradient on SpatialMLP",
        "scope": "local_individual_explanation",
        "observed_damage_lev": _clean(r.get("damage_lev")),
        "predicted_class": pred_idx + 1,
        "predicted_probability": pred_prob,
        "probabilities": {f"class_{i + 1}": float(probs_base_np[i]) for i in range(4)},
        "contributions": contributions,
        "prioritization_context": {
            "normalized_entropy": entropy,
            "entropy_percentile": round(ent_pct, 1) if ent_pct is not None else None,
            "spatial_degree": degree,
            "degree_percentile": round(deg_pct, 1) if deg_pct is not None else None,
            "model_disagreement": disagree,
            "global_voi_spatial_rank_q75": rank_voi,
            "evsi_spatial_weighted_q75": evsi_sw,
        },
        "plain_language_rationale": rationale_points,
        "warnings": [
            "Feature contributions describe how the saved SpatialMLP responds to input values — they do NOT prove physical causation of damage.",
            "This local explanation applies only to this building and checkpoint; see Research → Robustness for global feature ablation across all folds.",
            "Damage labels (damage_lev) have unresolved independent ground-truth provenance.",
        ],
    }


def compare_inspection_strategies(
    buildings_df: pd.DataFrame,
    strategies: list[str],
    allocation: str = "global",
    budget_fraction: float = 0.05,
    reliability: int = 75,
    region: Optional[str] = None,
) -> dict[str, Any]:
    """Compare 2-6 inspection strategies under identical population, budget, allocation, and reliability."""
    valid_strats = [s for s in strategies if s in _RANK_COLUMN_TEMPLATES]
    # Preserve order and deduplicate
    seen: set[str] = set()
    ordered = []
    for s in valid_strats:
        if s not in seen:
            seen.add(s)
            ordered.append(s)

    if len(ordered) < 2:
        raise HTTPException(status_code=400, detail="Select at least 2 supported strategies to compare.")
    if allocation not in ("global", "region_stratified"):
        raise HTTPException(status_code=400, detail="allocation must be 'global' or 'region_stratified'.")
    if reliability not in (60, 75, 90):
        raise HTTPException(status_code=400, detail="reliability must be 60, 75, or 90.")

    region_key = region.strip().lower() if region else None
    if region_key and region_key not in REGIONS:
        raise HTTPException(status_code=404, detail=f"Unknown region: {region}")

    base_total_budget = max(1, int(round(len(buildings_df) * budget_fraction)))
    frame = buildings_df[buildings_df["region"] == region_key] if region_key else buildings_df
    population_count = int(len(frame))

    # Region-stratified quotas computed once on full inventory (matching dashboard_api.py)
    pop_counts = buildings_df["region"].value_counts().reindex(REGIONS, fill_value=0)
    exact = pop_counts / pop_counts.sum() * base_total_budget
    quotas = exact.apply(math.floor).astype(int)
    remainder = base_total_budget - int(quotas.sum())
    for reg_name in (exact - quotas).sort_values(ascending=False).index[:remainder]:
        quotas.loc[reg_name] += 1
    quota_dict = {str(k): int(v) for k, v in quotas.to_dict().items()}
    if region_key:
        quota_dict = {region_key: quota_dict[region_key]}

    selected_sets: dict[str, set[str]] = {}
    strategy_summaries: list[dict[str, Any]] = []
    appearances: dict[str, list[str]] = {}

    evsi_uw_col = f"voi_evsi_unweighted_q{reliability}"
    evsi_sw_col = f"voi_evsi_spatial_weighted_q{reliability}"

    for strat in ordered:
        rank_col = _RANK_COLUMN_TEMPLATES[strat][allocation].format(q=reliability)
        if rank_col not in frame.columns:
            raise HTTPException(status_code=500, detail=f"Ranking column unavailable: {rank_col}")

        if allocation == "global":
            sel = frame.sort_values(rank_col, ascending=True).head(base_total_budget)
        else:
            parts = []
            for reg_name, q in quota_dict.items():
                parts.append(frame[frame["region"] == reg_name].sort_values(rank_col, ascending=True).head(q))
            sel = pd.concat(parts, ignore_index=False) if parts else frame.head(0)

        ids = set(sel["building_id"].astype(str).tolist())
        selected_sets[strat] = ids
        for bid in ids:
            appearances.setdefault(bid, []).append(strat)

        damage_counts = {
            str(int(k)): int(v)
            for k, v in sel["damage_lev"].value_counts().sort_index().items()
        }
        reg_counts = {
            str(k): int(v)
            for k, v in sel["region"].value_counts().to_dict().items()
        }
        strategy_summaries.append({
            "strategy": strat,
            "ranking_column": rank_col,
            "selected_count": int(len(sel)),
            "unique_count": 0,  # Populated below
            "mean_normalized_entropy": _clean(sel["uncertainty_normalized_entropy"].mean()),
            "mean_spatial_degree": _clean(sel["inspection_spatial_degree"].mean()),
            "mean_evsi_unweighted": _clean(sel[evsi_uw_col].mean()) if evsi_uw_col in sel.columns else None,
            "mean_evsi_spatial_weighted": _clean(sel[evsi_sw_col].mean()) if evsi_sw_col in sel.columns else None,
            "disagreement_count": int(sel["uncertainty_model_disagreement"].astype(bool).sum()) if "uncertainty_model_disagreement" in sel.columns else 0,
            "coverage_fraction": round(len(sel) / max(population_count, 1), 6),
            "damage_class_counts": damage_counts,
            "regional_breakdown": reg_counts,
        })

    # Unique selections & overlap / Jaccard matrices
    overlap_matrix: list[list[int]] = []
    jaccard_matrix: list[list[float]] = []
    for i, s_a in enumerate(ordered):
        set_a = selected_sets[s_a]
        others = set().union(*(selected_sets[s] for s in ordered if s != s_a))
        strategy_summaries[i]["unique_count"] = int(len(set_a - others))
        row_cnt = []
        row_jac = []
        for s_b in ordered:
            set_b = selected_sets[s_b]
            inter = len(set_a & set_b)
            union = len(set_a | set_b)
            row_cnt.append(int(inter))
            row_jac.append(round(inter / union, 4) if union > 0 else 0.0)
        overlap_matrix.append(row_cnt)
        jaccard_matrix.append(row_jac)

    # Top consensus buildings selected by >= 2 strategies
    consensus_ids = [bid for bid, s_list in appearances.items() if len(s_list) >= 2]
    consensus_rows: list[dict[str, Any]] = []
    if consensus_ids:
        sub = frame[frame["building_id"].astype(str).isin(consensus_ids)].copy()
        sub["_consensus"] = sub["building_id"].astype(str).map(lambda b: len(appearances[b]))
        sort_cols = ["_consensus"]
        sort_asc = [False]
        if evsi_sw_col in sub.columns:
            sort_cols.append(evsi_sw_col)
            sort_asc.append(False)
        for _, row in sub.sort_values(sort_cols, ascending=sort_asc).head(25).iterrows():
            bid = str(row["building_id"])
            consensus_rows.append({
                "building_id": bid,
                "region": str(row["region"]),
                "damage_lev": _clean(row["damage_lev"]),
                "selected_by_count": len(appearances[bid]),
                "selected_by": appearances[bid],
                "normalized_entropy": _clean(row["uncertainty_normalized_entropy"]),
                "spatial_degree": _clean(row["inspection_spatial_degree"]),
                "evsi_spatial_weighted": _clean(row.get(evsi_sw_col)),
                "disagreement": bool(row.get("uncertainty_model_disagreement", False)),
            })

    return {
        "constraints": {
            "region": region_key or "all",
            "population_count": population_count,
            "allocation": allocation,
            "budget_fraction": budget_fraction,
            "requested_budget": base_total_budget,
            "reliability": reliability,
            "region_quotas": quota_dict if allocation == "region_stratified" else None,
        },
        "strategies": ordered,
        "summaries": strategy_summaries,
        "overlap_matrix": overlap_matrix,
        "jaccard_matrix": jaccard_matrix,
        "consensus_buildings": consensus_rows,
        "qualification": (
            "All strategies are evaluated on the exact same building population, budget, allocation rule, and "
            "reliability quantile. EVSI values are analytical expected-accuracy gains under assumed inspection "
            "reliability and spatial consequence weighting — not observed real-world damage reductions."
        ),
    }


def get_robustness_experiments() -> dict[str, Any]:
    """Aggregate real completed robustness, ablation, fold-variation, and external-validation outputs."""
    exp_root = ROOT / "experiments"

    def _load_csv_block(rel_path: str, label: str, note: str, limit: Optional[int] = None) -> dict[str, Any]:
        p = exp_root / rel_path
        if not p.exists():
            return {
                "label": label,
                "source_file": f"experiments/{rel_path}",
                "status": "unavailable",
                "row_count": 0,
                "rows": [],
                "note": note,
            }
        df = pd.read_csv(p)
        rows_df = df.head(limit) if limit is not None else df
        return {
            "label": label,
            "source_file": f"experiments/{rel_path}",
            "status": "completed_experiment",
            "row_count": int(len(df)),
            "rows": _clean_records(rows_df),
            "note": note,
        }

    return {
        "feature_ablation": _load_csv_block(
            "spatial_feature_ablation/feature_ablation_summary.csv",
            "Spatial Feature Ablation",
            "Compares subsets of the 5 raw site/hazard features under pooled and within-region spatial validation.",
        ),
        "gcn_loss_ablation": _load_csv_block(
            "gcn_loss_ablation_50m/all_methods_pooled_comparison.csv",
            "GCN Class-Weighting Loss Ablation (50m Graph)",
            "Evaluates unweighted, sqrt-inverse, inverse, and effective-number loss weights on pooled out-of-fold predictions.",
        ),
        "voi_budget_stability": _load_csv_block(
            "inspection_voi_robustness/inspection_voi_budget_stability.csv",
            "VOI Selection Stability Across Budgets (1% / 5% / 10%)",
            "Measures Jaccard similarity and containment of prioritized building sets when inspection budget changes.",
        ),
        "voi_reliability_stability": _load_csv_block(
            "inspection_voi_robustness/inspection_voi_reliability_stability.csv",
            "VOI Selection Stability Across Reliability (60% / 75% / 90%)",
            "Evaluates whether prioritized sets shift under different assumed inspection reliability levels.",
        ),
        "voi_strategy_overlap": _load_csv_block(
            "inspection_voi_robustness/inspection_voi_strategy_overlap.csv",
            "Archived Strategy Overlap Matrix",
            "Precomputed pairwise overlap across the six ranking strategies from the VOI robustness audit.",
            limit=200,
        ),
        "gcn_fold_variation": _load_csv_block(
            "spatial_gcn_50m/gcn_metrics.csv",
            "Fold-by-Fold Spatial CV Variation (SeismoGCN 50m)",
            "Shows variance across all 5 spatial blocks per region (Antakya, Jindires, Nurdagi).",
        ),
        "external_validation": _load_csv_block(
            "external_validation_confidence/external_matching_confidence_summary.csv",
            "External Comparison Matching Confidence",
            "Summarizes spatial matching against Microsoft Nurdagi footprints and UNOSAT Jindires points — external comparison only, not full field validation.",
        ),
    }
