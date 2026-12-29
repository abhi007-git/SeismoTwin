# SeismoTwin API Endpoint Mapping

This document maps the actual FastAPI backend endpoints implemented in `src/api/dashboard_api.py` and `src/api/observatory_routes.py` (backed by `src/api/observatory_service.py`) to the Express reverse proxy (`server.ts`) and centralized frontend API client (`frontend/src/services/dashboardApi.ts`).

> **Proxy Security Policy (`server.ts`):**
> - All valid `GET /api/v1/*` routes are forwarded to `FASTAPI_BACKEND_URL`.
> - Only the **4 explicitly allowlisted `POST` endpoints** implemented by `src/api/observatory_routes.py` are forwarded. All other mutating methods return **HTTP 405 Method Not Allowed**.
> - Unexpected upstream `3xx` redirects return **HTTP 502 Bad Gateway**.
> - Encoded path traversal (`%2e`, `%2f`, `%5c`, `%00`, `%25`), dot segments, and matrix semicolons return **HTTP 400 Bad Request**.
> - When `FASTAPI_BACKEND_URL` is unset or invalid, all `/api/v1/*` routes return **HTTP 503 (`unconfigured`)**.

## Core Dashboard Endpoints (`src/api/dashboard_api.py`)

| Method | Endpoint | Params / Body | Actual Response Keys | Frontend Client | Consuming Workspace(s) |
| --- | --- | --- | --- | --- | --- |
| `GET` | `/api/v1/health` | — | `status`, `project`, `building_count`, `simulation_datasets`, `statistical_comparisons` | `fetchDashboardData`, `probeApiEndpoint` | Shell Top Bar, Control Centre, Portal |
| `GET` | `/api/v1/overview` | — | `project`, `building_count`, `region_count`, `regions`, `damage_class_distribution`, `model_metrics.{mlp,gcn}`, `uncertainty`, `research_qualification` | `fetchDashboardData` | Observatory Overview, Damage Intelligence, Model Intelligence, Research Evidence |
| `GET` | `/api/v1/regions` | — | `regions[]` (`region`, `building_count`, `damage_distribution`) | `fetchDashboardData` | Observatory Overview, Spatial Explorer, Research Evidence |
| `GET` | `/api/v1/regions/{region}/geojson` | `region` ∈ `{antakya, jindires, nurdagi}` | RFC 7946 `FeatureCollection` (`application/geo+json`) | `fetchRegionGeoJson` (30s timeout) | Spatial Explorer |
| `GET` | `/api/v1/buildings` | `region`, `damage_class` (1–4), `disagreement` (bool), `limit` (1–500), `offset` (≥0) | `total`, `limit`, `offset`, `buildings[]` (`building_id`, `region`, `damage_lev`, `latitude`, `longitude`, `mlp_predicted`, `gcn_predicted`, `uncertainty`, `disagreement`, `spatial_degree`, `inspection_score`) | `fetchBuildings` (normalizes `buildings` → `items` + field aliases) | Building Intelligence, Damage Intelligence, Model Intelligence, Spatial Network |
| `GET` | `/api/v1/buildings/{building_id}` | URI-encoded `building_id` | `building` (24 fields incl. `dem_raw`, `epicenter_raw`, `fault_raw`, `lithology_raw`, `pgv_raw`, `voi_evsi_*`), `class_probabilities.{mlp,gcn}`, `qualification` | `fetchBuildingDetail` (unwraps `building` while preserving `class_probabilities` & `qualification`) | Building Intelligence, Spatial Explorer |
| `GET` | `/api/v1/inspection/rankings` | `strategy` (`random`, `highest_uncertainty`, `highest_spatial_degree`, `uncertainty_x_connectivity`, `voi_unweighted`, `voi_spatial_weighted`), `allocation` (`global`, `region_stratified`), `budget_fraction` (0–0.10), `reliability` (`60`,`75`,`90`), `region`, `limit` (1–1000) | `strategy`, `allocation`, `budget_fraction`, `reliability`, `ranking_column`, `requested_budget`, `selected_total`, `returned`, `region_quotas`, `rankings[]`, `qualification` | `fetchInspectionRankings` (maps strategy aliases & normalizes `rankings` → `items`) | Inspection Intelligence |
| `GET` | `/api/v1/simulations/overall` | Optional: `infectious_duration`, `containment_success_probability`, `strategy`, `allocation`, `budget_fraction` | `count`, `filters`, `results[]`, `qualification` | `fetchSimulationsOverall` (normalizes `results` → `items`) | Simulation Laboratory |
| `GET` | `/api/v1/simulations/best-policy` | Optional: `infectious_duration`, `containment_success_probability`, `allocation`, `budget_fraction` | `count`, `results[]` | `fetchSimulationsBestPolicy` (normalizes `results` → `items`) | Simulation Laboratory |
| `GET` | `/api/v1/simulations/scenarios` | Optional: `infectious_duration`, `containment_success_probability`, `strategy`, `allocation`, `budget_fraction` | `count`, `results[]` | `fetchSimulationsScenarios` (normalizes `results` → `items`) | Simulation Laboratory |
| `GET` | `/api/v1/statistics/comparisons` | Optional: `infectious_duration`, `metric`, `containment_success_probability`, `allocation`, `budget_fraction` | `count`, `results[]`, `interpretation` | `fetchStatisticalComparisons` (normalizes `results` → `items`) | Research Evidence |

## Observatory Extension Endpoints (`src/api/observatory_routes.py`)

| Method | Endpoint | Proxy Rule | Params / Body | Actual Response Keys | Frontend Client | Consuming Workspace |
| --- | --- | --- | --- | --- | --- | --- |
| `GET` | `/api/v1/buildings/viewport` | GET allowed | `region`, `min_lon`, `max_lon`, `min_lat`, `max_lat`, `limit` (1–2000) | `total`, `returned`, `buildings[]` | `fetchBuildingsViewport` | Spatial Explorer (client helper ready) |
| `GET` | `/api/v1/graph/summary` | GET allowed | — | `radius_m`, `node_count`, `undirected_edges`, `directed_edges`, `mean_degree`, `median_degree`, `max_degree`, `isolated_nodes`, `cross_region_edges`, `degree_histogram[]`, `regional_statistics[]`, `qualification` | `fetchGraphSummary` | Spatial Network, Control Centre |
| `GET` | `/api/v1/graph/building/{building_id}/neighbors` | GET allowed | `hops` (1–2), `limit` (1–400) | `center_building_id`, `center_degree`, `hops`, `nodes[]`, `edges[]` | `fetchBuildingNeighbors` | Spatial Network |
| `GET` | `/api/v1/graph/edges` | GET allowed | `region`, bbox, `limit` (1–3000) | `region`, `count`, `truncated`, `edges[]` | `fetchGraphEdges` | Spatial Network (client helper ready) |
| `GET` | `/api/v1/models/registry` | GET allowed | — | `feature_order`, `models[]`, `mlp_pooled[]`, `gcn_folds[]`, `gcn_ablation[]` | `fetchModelRegistry` | Model Intelligence, Control Centre |
| `POST` | `/api/v1/models/predict` | **Allowlisted POST** (64 KB, 30s, `application/json`) | `{ model_type: "mlp"\|"gcn", region, fold (1–5), loss_method?, building_id?, features? }` | `model_type`, `checkpoint`, `predicted_class`, `confidence`, `entropy`, `normalized_entropy`, `probabilities`, `input_features`, `subgraph_nodes`, `observed_damage_lev`, `provenance` | `predictWithModel` | Model Intelligence |
| `POST` | `/api/v1/jobs/simulations` | **Allowlisted POST** (64 KB, 30s, `application/json`) | `{ strategy, allocation, budget_fraction, reliability, containment_success_probability, infectious_duration, runs, max_steps, region? }` | `job_id`, `status`, `progress`, `completed_runs`, `total_runs`, `params`, `logs[]`, `result`, `error` | `createSimulationJob` | Simulation Laboratory |
| `GET` | `/api/v1/jobs` | GET allowed | — | `jobs[]` | `fetchSimulationJobs` | Simulation Laboratory (client helper ready) |
| `GET` | `/api/v1/jobs/{job_id}` | GET allowed | `job_id` | Job record object | `fetchSimulationJob` | Simulation Laboratory (polling) |
| `POST` | `/api/v1/jobs/{job_id}/cancel` | **Allowlisted POST** (`sim-[a-f0-9]+`, 64 KB, 15s, `application/json`) | `{}` | Updated job record | `cancelSimulationJob` | Simulation Laboratory |
| `GET` | `/api/v1/evidence/summary` | GET allowed | — | `external_validation`, `gcn_loss_ablation`, `uncertainty_audit`, `regional_uncertainty`, `graph_statistics`, `audit_verification` | `fetchEvidenceSummary` | Research Evidence, Control Centre |
| `GET` | `/api/v1/datasets/summary` | GET allowed | — | `datasets[]`, `supported_upload_formats`, `max_upload_bytes` | `fetchDatasetsSummary` | Control Centre |
| `POST` | `/api/v1/datasets/inspect-upload` | **Allowlisted POST** (10 MB, 30s, `application/json`) | `{ filename, format: "csv"\|"geojson", content }` | `filename`, `format`, `valid`, `rows`, `column_count`, `crs`, `geometry_summary`, `columns[]`, `preview[]`, `note` | `inspectUploadedDataset` | Control Centre (client helper ready) |
| `GET` | `/api/v1/export/buildings.csv` | GET allowed | `region`, `damage_class`, `limit` | `text/csv` attachment | Direct link | Exports |
| `GET` | `/api/v1/export/rankings.csv` | GET allowed | `strategy`, `allocation`, `budget_fraction`, `reliability`, `region`, `limit` | `text/csv` attachment | Direct link | Exports |
| `GET` | `/api/v1/export/simulations.csv` | GET allowed | `infectious_duration`, `containment_success_probability`, `allocation` | `text/csv` attachment | Direct link | Exports |
