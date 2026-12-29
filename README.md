# SeismoTwin — Unified Observatory & Research Platform

SeismoTwin is a research-backed earthquake building damage assessment, spatial graph modelling, uncertainty quantification, inspection prioritisation, and conditional disruption simulation platform covering **30,122 buildings** across:

- **Antakya:** 23,167 buildings
- **Jindires:** 6,081 buildings
- **Nurdagi:** 874 buildings

This unified `SeismoTwin_Final` directory merges the complete Python research pipeline, datasets, trained MLP/GCN checkpoints, experiment outputs, FastAPI backend (`src/api/`), remastered React 19 + TypeScript + Vite 8 Observatory frontend (`frontend/`), and hardened Express reverse proxy (`server.ts`).

---

## Project Structure

```text
SeismoTwin_Final/
├── src/                        # Complete Python research pipeline + FastAPI backend
│   ├── api/
│   │   ├── dashboard_api.py    # Main FastAPI entry point (src.api.dashboard_api:app)
│   │   ├── observatory_routes.py
│   │   └── observatory_service.py
│   ├── data/                   # Ingestion, raster sampling, matching
│   ├── features/               # Modeling features & spatial block folds
│   ├── infrastructure/         # 50m graph, MLP & GCN training, audits
│   ├── inspection/             # VOI & inspection prioritisation
│   ├── simulation/             # Spatial disruption & robustness simulations
│   └── uncertainty/            # Uncertainty & feature ablation audits
├── data/                       # Raw (2.78 GB) & processed datasets, graphs, GeoJSONs
├── models/                     # 90 trained PyTorch checkpoints (MLP, GCN, loss ablations)
├── experiments/                # Experiment results & horizon-corrected simulation CSVs
├── reports/                    # Generated research reports & graph statistics
├── frontend/                   # React 19 + Vite 8 + TypeScript Observatory UI
├── server.ts                   # Express reverse proxy (GET + allowlisted POST)
├── deployment/                 # Render blueprint & Docker backend template
├── scripts/                    # Windows PowerShell start/stop scripts
├── tests/                      # Route & Express proxy security tests
├── requirements-dashboard.txt  # Core FastAPI dashboard dependencies
├── API_ENDPOINT_MAPPING.md     # Exact backend ↔ proxy ↔ frontend contract map
├── IMPLEMENTATION_STATUS.md    # Verified feature & test status
├── V3_TRANSFORMATION_REPORT.md # v3 enhancements, science check & verification log
├── EVALUATOR_GUIDE_WEBSITE.md  # Evaluator Guide (Part 1): Website & 5-min demo
├── EVALUATOR_GUIDE_TRAINING_AND_RESEARCH.md # Evaluator Guide (Part 2): Training & science
└── MERGE_REPORT.md             # Full merge log & conflict resolutions
```

## Key Capabilities (v3)
- **Live Building-Level Explainability** (`POST /api/v1/models/explain`) — controlled mean-masking perturbation + exact `Input × Gradient` on saved `SpatialMLP` weights.
- **Spatial Uncertainty & Disagreement Explorer** (`/app/explore`) — Damage class, Uncertainty (entropy), Model disagreement, and 50m graph degree layers with dynamic legends and filters.
- **Inspection Strategy Comparison Lab** (`POST /api/v1/inspection/compare`) — compare 2–6 strategies under identical constraints with Jaccard overlap heatmap and consensus priority buildings.
- **Robustness & Sensitivity Lab** (`GET /api/v1/experiments/robustness`) — 7 completed experiment blocks (feature ablation, GCN loss ablation, fold variation, VOI stability, external matching confidence).
- **Exportable Intelligence Reports** — print-to-PDF HTML reports (+ JSON/CSV) with provenance, assumptions, uncertainty, and scientific limitations.
- **Trust & Onboarding** — `EvidenceBadge`, `MethodTooltip`, and optional dismissible 6-step `FirstVisitTour` (reopenable via header **Guide** button).

---

## Quick Start (Windows PowerShell)

### Option A — Automated single command (recommended)

1. Open **PowerShell**.
2. Navigate to the project root:
   ```powershell
   cd "C:\Projects\SeismoTwin\SeismoTwin_Final"
   ```
3. Ensure Python and Node.js dependencies are installed (first time only — see Option B steps 3 and 6).
4. Run the startup script:
   ```powershell
   .\scripts\start-seismotwin.ps1
   ```
5. Open your browser at `http://localhost:3000`.
6. To stop ONLY the processes launched by the script:
   ```powershell
   .\scripts\stop-seismotwin.ps1
   ```

### Option B — Manual two-window setup (beginner-friendly)

#### Terminal 1: FastAPI Research Backend

1. Open **PowerShell**.
2. Navigate to the project folder:
   ```powershell
   cd "C:\Projects\SeismoTwin\SeismoTwin_Final"
   ```
3. Set up a Python virtual environment and install dependencies (or reuse your existing `.venv` that already has `torch` / `torch-geometric` installed):
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install --upgrade pip
   python -m pip install -r requirements-dashboard.txt
   ```
   > Note: Live PyTorch MLP/GCN inference (`POST /api/v1/models/predict`) additionally requires `torch`, `torch-geometric`, and `shapely`.
4. Start the FastAPI backend on port `8000`:
   ```powershell
   .\.venv\Scripts\python.exe -m uvicorn src.api.dashboard_api:app --host 127.0.0.1 --port 8000
   ```
5. Verify backend health (in a separate PowerShell window or browser):
   ```powershell
   Invoke-RestMethod "http://127.0.0.1:8000/api/v1/health"
   ```
   Expected response includes `"status": "healthy"` and `"building_count": 30122`.

#### Terminal 2: Observatory Frontend + Express Reverse Proxy

5. Open a **second PowerShell window**.
6. Navigate to the project folder and install Node dependencies:
   ```powershell
   cd "C:\Projects\SeismoTwin\SeismoTwin_Final"
   npm install
   ```
7. Point the proxy at your running FastAPI backend and start the server:
   ```powershell
   $env:FASTAPI_BACKEND_URL = "http://127.0.0.1:8000"
   $env:PORT = "3000"
   npm run dev
   ```
8. Open the application in your browser:
   - Public Portal: `http://localhost:3000/`
   - Observatory Overview: `http://localhost:3000/app/overview`
   - FastAPI Swagger Docs: `http://127.0.0.1:8000/docs`
9. Verify proxy health:
   ```powershell
   Invoke-RestMethod "http://localhost:3000/api/v1/health"
   ```
10. Stop the processes safely:
    - Press `Ctrl + C` in each PowerShell terminal, **or** if started via `start-seismotwin.ps1`, run:
      ```powershell
      .\scripts\stop-seismotwin.ps1
      ```

---

## Verification Commands

```powershell
# Frontend typecheck & production build
npm run build

# Lint (oxlint)
npm run lint

# Proxy & route tests (incl. POST allowlist security tests)
npm run test:proxy

# Frontend API client & theme token tests
npm run test:frontend
```

---

## Environment Variables

See `.env.example` and `frontend/.env.example` for full documentation:

- `FASTAPI_BACKEND_URL` — Server-side upstream URL for `server.ts` (e.g., `http://127.0.0.1:8000` locally or your Render/Docker HTTPS URL in production).
- `FASTAPI_PROXY_TIMEOUT_MS` — Optional upstream timeout in ms (`1000..120000`).
- `VITE_API_BASE_URL` — Leave empty when proxying through `server.ts`; set to the public HTTPS FastAPI origin when deploying `frontend/` standalone on Vercel.
- `CORS_ALLOWED_ORIGINS` — Comma-separated allowed origins on FastAPI (`src/api/dashboard_api.py`).
- `HOST` / `PORT` / `UVICORN_RELOAD` — Optional overrides when running `python -m src.api.dashboard_api`.

---

## Deployment Architecture

- **Frontend (`frontend/`)**: Deployable to Vercel via `frontend/vercel.json` (SPA fallback rewrites, security headers, immutable asset caching).
- **Backend (`src/api/dashboard_api.py`)**: Deployable separately via `deployment/render.yaml` or `deployment/Dockerfile.backend.example` with persistent storage for `data/`, `models/`, and `experiments/`.
- See `SEISMOTWIN_DEPLOYMENT_GUIDE.md` for step-by-step instructions.
