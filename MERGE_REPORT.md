# SeismoTwin Merge Report

**Date:** 2026-12-28
**Final Merged Directory:** `C:\Projects\SeismoTwin\SeismoTwin_Final`
**Final Archive:** `C:\Projects\SeismoTwin\SeismoTwin_Final.zip`

---

## 1. Sources Inspected

| Source | Original Name / Path | Role | Contents Summary |
| --- | --- | --- | --- |
| **Archive A** | `sesimotwin.zip` (`media_1798263712258_0d759464.zip`, 4.48 MB) | Newer AI Studio Observatory sync snapshot | 97 files (excl. `.aistudio/`): complete React 19 + Vite 8 + TypeScript Observatory frontend, Express proxy (`server.ts`), deployment templates, Windows PowerShell scripts with `-LiteralPath`, `.default` ESM/CJS interop fixes for `echarts-for-react`, tests, docs (`API_ENDPOINT_MAPPING.md`, `SYNC_MANIFEST.md`, `SEISMOTWIN_DEPLOYMENT_GUIDE.md`, `SEISMOTWIN_IMPLEMENTATION_STATUS.md`). Did **not** contain Python backend or research data. |
| **Archive B** | `SeismoTwin-ai-studio-work.zip` (`media_1798263712258_c189b164.zip`, 0.29 MB) | Earlier AI Studio work snapshot | 95 files: 88 byte-identical to Archive A, 6 older versions of files updated in Archive A, and **1 unique file**: `frontend/package-lock.json`. Did **not** contain Python backend or research data. |
| **Existing Workspace (Backup Preserved)** | `C:\Projects\SeismoTwin` | Original scientific research & FastAPI backend | Complete Python pipeline (`src/`, 90 files), `data/` (152 files, 3,069.11 MB), `models/` (90 `.pt` checkpoints, 0.56 MB), `experiments/` (290 files, 204.24 MB), `reports/` (7 files, 0.41 MB), `.venv` (Python 3.13.1 + FastAPI 0.165.0 + pandas 3.1.1 + GeoPandas 1.2.0 + PyTorch 2.15.0+cu132). Contained an older, incomplete `frontend/` with **6 zero-byte files**. |

All original files in `C:\Projects\SeismoTwin` and both uploaded ZIP archives were left untouched as backups.

---

## 2. Diff Summary: Archive A vs Archive B

- **Identical files:** 88
- **Only in Archive A:** `API_ENDPOINT_MAPPING.md`, `SYNC_MANIFEST.md`, `SeismoTwin_Sync_Package.zip` (redundant nested zip — excluded from merged root)
- **Only in Archive B:** `frontend/package-lock.json` (**retained** in `SeismoTwin_Final/frontend/package-lock.json`)
- **Differing files (6) — all strictly newer in Archive A:**

| File | Selected Source | Reason |
| --- | --- | --- |
| `SEISMOTWIN_IMPLEMENTATION_STATUS.md` | Archive A | Later recovery audit & verification notes |
| `frontend/src/components/dashboard/DamageDistribution.tsx` | Archive A | Fixes `echarts-for-react` ESM/CJS `.default` interop |
| `frontend/src/components/dashboard/ModelPerformance.tsx` | Archive A | Fixes `echarts-for-react` ESM/CJS `.default` interop |
| `frontend/src/components/dashboard/RegionalInventory.tsx` | Archive A | Fixes `echarts-for-react` ESM/CJS `.default` interop |
| `scripts/start-seismotwin.ps1` | Archive A | Uses `-LiteralPath` (safe with spaces/parentheses) and richer error tailing |
| `scripts/stop-seismotwin.ps1` | Archive A | Uses `-LiteralPath` (safe with spaces/parentheses) |

---

## 3. Existing Workspace vs Merged Frontend Conflicts

| Item | Workspace (`C:\Projects\SeismoTwin`) | Archive A | Resolution |
| --- | --- | --- | --- |
| `frontend/src/components/shell/CommandDock.tsx` | 0 bytes | Implemented (343 B) | Retained Archive A |
| `frontend/src/components/visualizations/BuildingFootprintMap.tsx` | 0 bytes | Superseded by `SpatialExplorer.tsx` (MapLibre GL) | Excluded zero-byte file |
| `frontend/src/components/visualizations/ConfusionMatrixChart.tsx` | 0 bytes | Superseded by `ModelPerformance.tsx` / `DamageIntelligence.tsx` | Excluded zero-byte file |
| `frontend/src/config/palettes.ts` | 0 bytes | Superseded by `tokens.css` / `themeTokens.ts` | Excluded zero-byte file |
| `frontend/src/config/regions.ts` | 0 bytes | Implemented (711 B, verified EPSG:4326 centroids) | Retained Archive A |
| `frontend/src/pages/DamageInspection.tsx` | 0 bytes | Implemented (3,504 B, tabbed module) | Retained Archive A |
| `frontend/src/pages/ResearchEvidence.tsx`, `SimulationLaboratory.tsx`, `SpatialExplorer.tsx` | Stubs (606–689 B) | Full implementations (12–26 KB) | Retained Archive A |
| `frontend/src/components/three/GlobeIntroCanvas.tsx` | Legacy canvas | Superseded by `EarthGlobe3D.tsx` + `BootSequence.tsx` | Preserved in original workspace backup |
| `rcpagesOverview.tsx  Select-Object -Skip 110 -First 350` | Stray accidental shell file | N/A | Excluded from `SeismoTwin_Final` (untouched in backup) |
| `.aistudio/` & `SeismoTwin_Sync_Package.zip` | N/A | Temp screenshots / nested zip copy | Excluded from `SeismoTwin_Final` |
| `src/`, `data/`, `models/`, `experiments/`, `reports/`, root `.py` | **Complete research assets** | Absent | Retained verbatim from workspace |

---

## 4. Integration & Contract Repairs Performed in `SeismoTwin_Final`

No scientific calculations, model weights, datasets, or experiment outputs were altered or fabricated.

### Backend (`src/api/dashboard_api.py`)
- Made CORS configurable via `CORS_ALLOWED_ORIGINS` (defaulting to local Vite/Express origins `localhost:3000`, `127.0.0.1:3000`, `localhost:5173`, `127.0.0.1:5173`, `localhost:4173`, `127.0.0.1:4173`).
- Added optional `disagreement: Optional[bool]` filter on `GET /api/v1/buildings` (pure row filter on existing `uncertainty_model_disagreement` column) and included `disagreement` / `spatial_degree` fields in each building list record.
- Made `HOST`, `PORT`, and `UVICORN_RELOAD` configurable via environment variables in `__main__`.

### Express Reverse Proxy (`server.ts`)
- Preserved all existing GET security controls (encoded dot/slash/null blocking, path normalization, base-path preservation, redirect rejection → `502`, timeouts → `504`, client abort forwarding).
- Added **explicitly allowlisted `POST` forwarding** ONLY for the 4 real POST endpoints in `src/api/observatory_routes.py`:
  - `POST /api/v1/models/predict` (64 KB body limit, 30s timeout)
  - `POST /api/v1/jobs/simulations` (64 KB body limit, 30s timeout)
  - `POST /api/v1/jobs/{sim-[a-f0-9]+}/cancel` (64 KB body limit, 15s timeout)
  - `POST /api/v1/datasets/inspect-upload` (10 MB body limit matching backend, 30s timeout)
- Enforced strict `application/json` content-type validation (`415`), byte-size limits (`413`), and accurate `Allow` headers (`405` on disallowed methods).

### Frontend API Client & Types (`frontend/src/services/dashboardApi.ts`, `frontend/src/types/dashboard.ts`)
- Fixed response-shape mismatches against the real FastAPI backend:
  - `GET /api/v1/buildings`: reads `buildings` (or `items`) and normalizes field aliases (`mlp_predicted`, `gcn_predicted`, `uncertainty`, `spatial_degree`, `disagreement`).
  - `GET /api/v1/buildings/{id}`: unwraps `{ building, class_probabilities, qualification }`.
  - `GET /api/v1/inspection/rankings`: maps strategy aliases to canonical backend strategy names (`highest_uncertainty`, `highest_spatial_degree`, `uncertainty_x_connectivity`, `voi_spatial_weighted`), sends `budget_fraction`, `allocation`, `reliability`, `limit`, and reads `rankings` (or `items`).
  - `GET /api/v1/simulations/{overall,best-policy,scenarios}`: reads `results` (or `items`) and supports backend filter parameters.
  - `GET /api/v1/statistics/comparisons`: reads `results` (or `items` / `comparisons`) and preserves `interpretation`.
- Added typed client functions for all `observatory_routes.py` endpoints (`fetchBuildingsViewport`, `fetchGraphSummary`, `fetchBuildingNeighbors`, `fetchGraphEdges`, `fetchModelRegistry`, `predictWithModel`, `createSimulationJob`, `fetchSimulationJobs`, `fetchSimulationJob`, `cancelSimulationJob`, `fetchEvidenceSummary`, `fetchDatasetsSummary`, `inspectUploadedDataset`).
- Fixed TypeScript narrowing helper (`splitParamsAndSignal`) so `tsc -b` passes cleanly.

### Workspaces Wired to Real Observatory Endpoints
- **`ControlCentre.tsx`**: Updated probe endpoints to valid backend query parameters and added Observatory GET endpoints (`/graph/summary`, `/models/registry`, `/evidence/summary`, `/datasets/summary`); updated proxy security notice.
- **`InspectionIntelligence.tsx`**: Switched dropdown to canonical backend strategy IDs and added `allocation`, `reliability (q)`, and `budget_fraction` controls.
- **`ModelIntelligence.tsx`**: Added live `/api/v1/models/registry` loader and live PyTorch MLP/GCN inference form (`POST /api/v1/models/predict`).
- **`SimulationLaboratory.tsx`**: Added live backend simulation job creation (`POST /api/v1/jobs/simulations`), status polling (`GET /api/v1/jobs/{job_id}`), and cancellation (`POST /api/v1/jobs/{job_id}/cancel`).
- **`SpatialNetwork.tsx`**: Connected `/api/v1/graph/summary` and `/api/v1/graph/building/{id}/neighbors`.
- **`ResearchEvidence.tsx`**: Connected `/api/v1/evidence/summary` (audit verification counts & loss ablation summary) alongside paired max-T statistical comparisons.

### Configuration, Deployment & Tests
- Updated `package.json` scripts (`dev`, `start`, `test:proxy`, `test:frontend`) to remove Unix-only inline env syntax.
- Updated `deployment/render.yaml`, `deployment/Dockerfile.backend.example`, and `.env.example` to point to `src.api.dashboard_api:app`, `requirements-dashboard.txt`, and `CORS_ALLOWED_ORIGINS`.
- Updated `tests/server-proxy.test.ts` for Windows `tsx.cmd` spawning and added tests for POST allowlist, `405`, `413`, and `415`.

---

## 5. Verification Results

| Check | Result | Details |
| --- | --- | --- |
| Zero-byte source files | **Passed** | `0` zero-byte files across `src/`, `frontend/src/`, `tests/`, `scripts/`, `deployment/` |
| FastAPI backend direct tests (`TestClient`) | **Passed (28/28)** | Loaded 30,122 buildings, 351,434 undirected / 702,868 directed edges, 87 isolated nodes, 90 checkpoints, 79,920 simulation runs, 720 statistical comparisons; verified MLP & GCN live PyTorch inference, simulation job execution + cancel, CSV upload audit, 400/404 handling |
| Live E2E (`server.ts` → real FastAPI) | **Passed (15/15)** | Verified GET endpoints, `POST /api/v1/models/predict` (MLP), `POST /api/v1/datasets/inspect-upload`, and blocked `POST /api/v1/overview` → `405` |
| Frontend TypeScript + Vite build (`npm run build`) | **Passed** | `tsc -b` 0 errors; `vite build` transformed 3,334 modules in 3.29s |
| Frontend lint (`npm run lint`) | **Passed** | `oxlint`: 0 warnings, 0 errors across 55 files (116 rules) |
| Frontend API + theme tests (`npm run test:frontend`) | **Passed (9/9)** | `dashboard-api.test.ts` + `theme-tokens.test.ts` |
| Route & Express proxy tests (`npm run test:proxy`) | **Passed (8/8)** | `routes.test.ts` + `server-proxy.test.ts` (incl. POST allowlist) |
| PowerShell script parser check | **Passed** | `start-seismotwin.ps1`: 0 parse errors; `stop-seismotwin.ps1`: 0 parse errors |
| JSDOM lifecycle / UI primitive tests | **Partially Failed (1/6 passed)** | `useObservatoryState` passed. `app-lifecycle-and-a11y.test.ts` (3 tests) failed under JSDOM 31 with `ReferenceError: WebKitCSSMatrix is not defined` inside `echarts/zrender`; `floating-panels.test.ts` (`FloatingPanel` test) and `ui-primitives.test.ts` hit Node's 512 MB zone allocation limit when run together |
| Browser automation / visual console check | **Not run** | No interactive browser session executed in this environment |
| Cloud deployment (Vercel / Render) | **Not run** | Deployment configs prepared and reconciled; no live cloud deployment performed |

---

## 6. Remaining Blockers / Notes

1. **JSDOM 31 compatibility**: `app-lifecycle-and-a11y.test.ts` requires a `WebKitCSSMatrix` polyfill (or mocking `echarts`) to pass under JSDOM 31, and running `ui-primitives.test.ts` with a larger Node heap (`--max-old-space-size`).
2. **Large research archive size**: `data/raw/` is 2.78 GB (total `SeismoTwin_Final` excl. `node_modules`/caches is 3,280.23 MB across 750 files), so cloud deployments must mount persistent storage for `data/` rather than bundling it in a standard container image.
3. **Optional Python inference dependencies**: `requirements-dashboard.txt` lists core FastAPI/GeoPandas/pandas/pyarrow packages. Live PyTorch inference (`POST /api/v1/models/predict`) additionally requires `torch`, `torch-geometric`, and `shapely` (already present in the local `C:\Projects\SeismoTwin\.venv`).
