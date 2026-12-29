# SeismoTwin — Deployment & Production Readiness Guide

**Updated:** 2026-12-29
**Architecture:** Decoupled **Vercel** (React/Vite static frontend) + **Render / Docker** (FastAPI Python backend with mounted persistent research data).

---

## 1. Local Development (Two Modes)

### Mode A — Unified Proxy (Recommended for local testing)
Runs the Express proxy (`server.ts`) on port `3000` forwarding `/api/v1/*` (all GET routes + 4 explicitly allowlisted POST routes) to FastAPI on port `8000`.

```powershell
# Terminal 1 — FastAPI backend
cd "C:\Projects\SeismoTwin\SeismoTwin_Final"
C:\Projects\SeismoTwin\.venv\Scripts\python.exe -m uvicorn src.api.dashboard_api:app --host 127.0.0.1 --port 8000

# Terminal 2 — Express + built/dev frontend
cd "C:\Projects\SeismoTwin\SeismoTwin_Final"
$env:FASTAPI_BACKEND_URL = "http://127.0.0.1:8000"
$env:PORT = "3000"
npm run dev
```

### Mode B — Standalone Frontend Build Preview
```powershell
cd "C:\Projects\SeismoTwin\SeismoTwin_Final"
npm run build
$env:FASTAPI_BACKEND_URL = "http://127.0.0.1:8000"
$env:NODE_ENV = "production"
$env:PORT = "3000"
npm start
```

---

## 2. Production Deployment — Frontend (Vercel)

1. Import the repository and set **Root Directory** to `frontend`.
2. Build settings (already configured in `frontend/vercel.json`):
   - **Framework:** `vite`
   - **Build Command:** `npm run build`
   - **Output Directory:** `dist`
3. Set environment variable in Vercel Project Settings:
   - `VITE_API_BASE_URL` = `https://<your-fastapi-service>.onrender.com` (no trailing slash, no credentials).
4. `frontend/vercel.json` already provides:
   - SPA fallback rewrites (`/*` → `/index.html`, excluding `/api/`, `/assets/`, `/favicon.svg`, `/icons.svg`).
   - Security headers (`X-Content-Type-Options: nosniff`, `Referrer-Policy`, `Permissions-Policy`).
   - Immutable caching for hashed `/assets/*`.
5. Zero hardcoded `localhost` URLs exist in production frontend source.

---

## 3. Production Deployment — Backend (Render / Docker)

Use the templates inside `deployment/`:
- **Render Blueprint:** `deployment/render.yaml`
  - Entry point: `uvicorn src.api.dashboard_api:app --host 0.0.0.0 --port $PORT --workers 1`
  - Health check: `/api/v1/health`
  - Persistent disk: 10 GB mount recommended because `data/` is **3.07 GB** (`data/raw/` 2.78 GB + `data/processed/` 288 MB) and `experiments/` is **204 MB**.
- **Dockerfile:** `deployment/Dockerfile.backend.example` (Python 3.11-slim + GDAL/GEOS/PROJ + non-root `appuser`).

### Required Backend Environment Variables

| Variable | Example | Purpose |
| --- | --- | --- |
| `CORS_ALLOWED_ORIGINS` | `https://your-app.vercel.app` | Comma-separated explicit allowed origins (avoid `*` with credentials) |
| `UVICORN_RELOAD` | `false` | Disables dev auto-reload in production |
| `PORT` | `8000` | Provided automatically by Render / container host |
| `HOST` | `0.0.0.0` | Bind address when running `python -m src.api.dashboard_api` |

### Python Dependencies Note
- Core dashboard API (`requirements-dashboard.txt`): `fastapi`, `uvicorn`, `geopandas`, `numpy`, `pandas`, `pyarrow`.
- Live PyTorch inference (`POST /api/v1/models/predict`) and GeoJSON upload audit (`POST /api/v1/datasets/inspect-upload`) additionally require `torch`, `torch-geometric`, and `shapely` (installed in local `.venv`).

---

## 4. External Resources & Security Checklist

- **Map tiles:** `ExplorePage.tsx` uses a **self-contained offline-safe MapLibre GL graticule + EPSG:4326 GeoJSON style** with zero dependency on rate-limited public tile servers.
- **Fonts:** Loaded via Google Fonts (`Manrope`, `DM Sans`, `DM Mono`) with crisp system fallbacks if offline.
- **Proxy allowlist (`server.ts`):** If deploying with `server.ts`, only GET `/api/v1/*` and the 4 explicit POST routes are permitted; encoded path traversal, unexpected `3xx` redirects, invalid `Content-Type`, and oversized payloads are rejected.
- **Secrets:** No API keys or private credentials exist in the repository or frontend bundle.
- **Deployment status:** **Templates and configuration are ready; no live cloud deployment has been executed in this session.**
