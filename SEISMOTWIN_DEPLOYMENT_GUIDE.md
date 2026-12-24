# SeismoTwin Deployment & Backend Integration Guide

> **Repository Scope Notice:** This workspace contains the **Node.js / Express GET-only proxy (`server.ts`)** and the **React + Vite frontend (`frontend/`)**. It does **not** include the Python/FastAPI backend source code, raw building datasets, trained PyTorch model weights, or graph edge files.
>
> All instructions below are tailored to this exact repository structure and pair your frontend with your external Python/FastAPI backend located at `C:\Projects\SeismoTwin` (or its separate Git repository).

---

## 1. Architecture Overview

| Layer | Technology | Hosting | Notes |
| --- | --- | --- | --- |
| **Frontend SPA** | React 19 + Vite 8 + TypeScript + Three.js + MapLibre GL + ECharts | **Vercel** (`Root Directory = frontend`) | Static bundle only — no datasets, Python, or model weights |
| **Local Dev Proxy** | Express (`server.ts`) | Local Node.js (`:3000`) | Strict **GET-only** `/api/v1/*` proxy to `FASTAPI_BACKEND_URL` |
| **Research API** | FastAPI + GeoPandas/Shapely + PyTorch (external repo) | **Render / Railway / Docker VM** | Persistent disk required for datasets, graphs, and trained checkpoints |
| **Background Jobs** | FastAPI worker / queue (external repo) | Same host or dedicated worker | Required for long-running simulation or retraining jobs |

> **Why not host the FastAPI research stack on Vercel Serverless?**  
> Vercel Serverless Functions have strict bundle size limits, ephemeral filesystems, and short execution timeouts that cannot reliably support PyTorch weights, GDAL/GEOS geospatial libraries, large GeoJSON/graph files, or long-running simulations.

---

## 2. Local Development Startup (Windows PowerShell)

Open PowerShell in your local `C:\Projects\SeismoTwin` repository:

### Option A — Auto-detect & Start Both Frontend + Local FastAPI
```powershell
.\scripts\start-seismotwin.ps1
```
The startup script automatically:
1. Checks if a FastAPI backend is already healthy at `http://127.0.0.1:8000/api/v1/health` (or `/health`).
2. If not running, searches common locations (`backend/main.py`, `backend/app/main.py`, `api/main.py`, `app/main.py`, `main.py`) for `FastAPI(...)` and launches `uvicorn` in a minimized window using `.venv\Scripts\python.exe` if present.
3. Sets `FASTAPI_BACKEND_URL=http://127.0.0.1:8000` for `server.ts` and starts the frontend on `http://localhost:3000`.

### Option B — Point to an Already-Running FastAPI Backend
```powershell
.\scripts\start-seismotwin.ps1 -BackendUrl "http://127.0.0.1:8000" -SkipBackendStart
```

### Stopping Local Processes
```powershell
# Stop only processes started by start-seismotwin.ps1
.\scripts\stop-seismotwin.ps1

# Or stop just one service
.\scripts\stop-seismotwin.ps1 -Target backend
.\scripts\stop-seismotwin.ps1 -Target frontend
```

---

## 3. Local Backend Connection (CORS & Endpoints)

When running the frontend directly behind `server.ts` on `http://localhost:3000`, browser calls go to same-origin `/api/v1/*` and `server.ts` forwards them server-side to `FASTAPI_BACKEND_URL`.

When calling FastAPI directly from Vite (`VITE_API_BASE_URL=http://127.0.0.1:8000`) or from Vercel in production, configure FastAPI `CORSMiddleware` using an explicit allowlist driven by `ALLOWED_ORIGINS`:

```python
import os
from fastapi.middleware.cors import CORSMiddleware

raw_origins = os.getenv("ALLOWED_ORIGINS", "http://localhost:3000,http://localhost:5173")
allowed_origins = [o.strip() for o in raw_origins.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=False,  # Keep False unless authenticated cookies/tokens require it
    allow_methods=["GET", "OPTIONS"],  # Add POST/DELETE only if protected job endpoints are enabled
    allow_headers=["Accept", "Content-Type", "Authorization"],
)
```

### Endpoints Consumed by the SeismoTwin Frontend
| Endpoint | Workspace(s) |
| --- | --- |
| `GET /api/v1/health` | Top bar, Control Centre, startup check |
| `GET /api/v1/overview` | Observatory, Model Intelligence, Research Evidence |
| `GET /api/v1/regions` | Observatory, Earth Explorer, Research Evidence |
| `GET /api/v1/regions/{region}/geojson` | Earth Explorer (30s timeout) |
| `GET /api/v1/buildings` | Building Intelligence, Spatial Network, Model Intelligence |
| `GET /api/v1/buildings/{building_id}` | Building Intelligence 3D Twin lookup |
| `GET /api/v1/inspection/rankings` | Inspection Intelligence |
| `GET /api/v1/simulations/overall` | Simulation Laboratory |
| `GET /api/v1/simulations/best-policy` | Simulation Laboratory |
| `GET /api/v1/simulations/scenarios` | Simulation Laboratory |
| `GET /api/v1/statistics/comparisons` | Research Evidence, Control Centre |

---

## 4. Frontend Deployment on Vercel

Configuration files are already prepared inside `frontend/`:
- `frontend/vercel.json` — SPA fallback rewrites, immutable asset caching, and security headers (`X-Content-Type-Options`, `Referrer-Policy`, `Permissions-Policy`).
- `frontend/.vercelignore` — blocks `.env*`, tests, Python files, and large datasets/model weights from upload.
- `frontend/.env.example` — template for `VITE_API_BASE_URL`.

### Vercel Project Settings
1. Import your Git repository in Vercel.
2. Set **Root Directory** to: `frontend`
3. **Framework Preset**: `Vite`
4. **Build Command**: `npm run build`
5. **Output Directory**: `dist`
6. Add Environment Variable (Production & Preview):
   - `VITE_API_BASE_URL` = `https://<your-deployed-fastapi-domain>` *(no trailing slash; never use `localhost` or `127.0.0.1`)*
7. Deploy. Refreshing nested routes such as `/app/buildings`, `/app/model-intelligence`, or `/app/research-evidence` is automatically routed to `index.html`.

---

## 5. FastAPI Backend Deployment (Render / Railway / Docker)

Templates are provided in `deployment/`:
- `deployment/render.yaml` — Render Blueprint with a 10 GB persistent disk at `/var/data/seismotwin`.
- `deployment/Dockerfile.backend.example` — Non-root Python 3.11 container template with GDAL/GEOS/PROJ system packages and `/api/v1/health` health check.

### Steps (Render Example)
1. Copy `deployment/render.yaml` (or `deployment/Dockerfile.backend.example` renamed to `Dockerfile`) into the root of your Python/FastAPI backend repository.
2. Set **Environment Variables** in Render:
   - `BACKEND_APP_MODULE` = your exact FastAPI module:app (for example `backend.main:app` or `app.main:app`).
   - `ALLOWED_ORIGINS` = `https://<your-project>.vercel.app` (comma-separated if using custom domains).
   - `DATA_DIR` = `/var/data/seismotwin/data`
   - `MODEL_DIR` = `/var/data/seismotwin/models`
   - `ARTIFACTS_DIR` = `/var/data/seismotwin/artifacts`
   - `APP_ENV` = `production`
3. Verify your FastAPI code reads `DATA_DIR`, `MODEL_DIR`, and `ARTIFACTS_DIR` instead of hardcoded Windows paths like `C:\Projects\SeismoTwin\...`.
4. Upload/sync your verified research datasets and model checkpoints to the persistent disk mount.
5. Set the platform **Health Check Path** to `/api/v1/health`.

### Long-Running Simulations & Background Jobs
Keep long-running simulations out of synchronous HTTP requests. On your backend, use a persistent job table (SQLite on the persistent disk or PostgreSQL) plus a worker process supporting:
- `POST /api/v1/jobs` (returns `job_id`, `status: "queued"`)
- `GET /api/v1/jobs/{job_id}` (`queued` / `running` / `completed` / `failed`, progress, metadata)
- `GET /api/v1/jobs/{job_id}/result`
- `POST /api/v1/jobs/{job_id}/cancel`

Protect mutating/admin job routes with server-side authentication before exposing them publicly.

---

## 6. Environment Variables Summary

| Variable | Where Set | Required | Example |
| --- | --- | --- | --- |
| `VITE_API_BASE_URL` | Vercel (Frontend) | Yes for split hosting | `https://seismotwin-api.onrender.com` |
| `FASTAPI_BACKEND_URL` | Express proxy (`server.ts`) | Yes for proxy mode | `http://127.0.0.1:8000` |
| `FASTAPI_PROXY_TIMEOUT_MS` | Express proxy (`server.ts`) | Optional | `15000` (`1000..120000`) |
| `ALLOWED_ORIGINS` | FastAPI backend | Yes in production | `https://seismotwin.vercel.app` |
| `DATA_DIR` / `MODEL_DIR` / `ARTIFACTS_DIR` | FastAPI backend | Yes in production | `/var/data/seismotwin/data` |
| `APP_ENV` | FastAPI backend | Recommended | `production` |

---

## 7. Security Checklist
- [x] No secrets or API keys committed or prefixed with `VITE_`.
- [x] `VITE_API_BASE_URL` validated in `dashboardApi.ts` (HTTP/HTTPS only, rejects embedded credentials, strips trailing slashes).
- [x] `server.ts` enforces GET-only proxying, path-traversal blocking, redirect rejection, and request timeouts.
- [x] Client-side schema validator in Control Centre enforces a 5 MB file preview cap.
- [x] `frontend/.vercelignore` excludes `.env*`, datasets, model weights, and Python source files.
- [ ] On your FastAPI backend: restrict `ALLOWED_ORIGINS`, disable debug tracebacks in production (`APP_ENV=production`), run as non-root, and require auth on any future write/job routes.

---

## 8. Health Verification & Troubleshooting

### Quick Checks
```bash
# 1. Verify backend health
curl -i https://<your-api-domain>/api/v1/health

# 2. Verify Swagger docs (disable or protect in production if policy requires)
https://<your-api-domain>/docs

# 3. Verify CORS preflight from Vercel domain
curl -i -X OPTIONS "https://<your-api-domain>/api/v1/overview" \
  -H "Origin: https://<your-project>.vercel.app" \
  -H "Access-Control-Request-Method: GET"
```

### Common Issues
- **`503 unconfigured` in local dev:** `FASTAPI_BACKEND_URL` is unset. Pass `-BackendUrl http://127.0.0.1:8000` to `scripts/start-seismotwin.ps1` or set it in your shell.
- **CORS error on Vercel:** Ensure `ALLOWED_ORIGINS` on Render/Railway includes the exact `https://` Vercel domain with no trailing slash.
- **`504` timeout on GeoJSON:** The frontend already applies a 30s timeout for `/geojson`; verify dataset size or add response compression (`GZipMiddleware`) and pagination/simplification on FastAPI.
- **404 on refreshing `/app/buildings` on Vercel:** Confirm Vercel **Root Directory** is `frontend` so `frontend/vercel.json` is applied.
