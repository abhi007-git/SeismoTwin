# SeismoTwin Implementation Status

Updated: 2026-12-24 (Deployment Readiness & API Hardening)

## Repository Reality & Honest Boundaries
- This workspace runs in the **AI Studio Linux container** and hosts the **Express GET-only reverse proxy (`server.ts`)** and **React + Vite frontend (`frontend/`)**.
- The Windows path `C:\Projects\SeismoTwin`, the **Python/FastAPI backend**, raw datasets, trained MLP/GCN weights, and graph edge files are **not present** in this environment.
- No fake FastAPI backend, mock datasets, or fabricated scientific outputs were created.
- `FASTAPI_BACKEND_URL` is currently unset; `/api/v1/*` returns **HTTP 503 (`unconfigured`)**.
- All pre-existing working files (`server.ts`, `frontend/src/config/regions.ts`, `tests/`, `frontend/tests/theme-tokens.test.ts`, `frontend/src/styles/tokens.css` parity) remain intact.

## Completed Frontend, API & Deployment Deliverables
- [x] Centralized API client hardening (`frontend/src/services/dashboardApi.ts` + `frontend/src/vite-env.d.ts`):
  - `normalizeApiBaseUrl` (HTTP/HTTPS only, rejects embedded credentials, strips trailing slashes)
  - `buildApiUrl` (safe path joining)
  - Merged `AbortSignal` timeouts (`15s` default, `30s` GeoJSON)
  - Shared `probeApiEndpoint` helper with timeout reporting as HTTP `504`
  - Zero hardcoded `localhost` or `127.0.0.1` URLs in `frontend/src/`
- [x] Control Centre upload safeguard (`frontend/src/pages/ControlCentre.tsx`): 5 MB client-side file preview limit + centralized endpoint probing
- [x] Vercel frontend deployment package (`frontend/vercel.json`, `frontend/.vercelignore`, `frontend/.env.example`) with SPA fallback rewrites, asset caching, and security headers
- [x] External FastAPI backend deployment templates (`deployment/render.yaml` with 10 GB persistent disk, `deployment/Dockerfile.backend.example` non-root Python 3.11 + GDAL/GEOS/PROJ)
- [x] Expanded root `.env.example` (proxy, frontend, and backend template variables; no secrets)
- [x] Auto-detecting Windows PowerShell scripts (`scripts/start-seismotwin.ps1`, `scripts/stop-seismotwin.ps1` with `-IncludeBackend`)
- [x] Complete repository-specific guide: `SEISMOTWIN_DEPLOYMENT_GUIDE.md`
- [x] New unit test suite: `frontend/tests/dashboard-api.test.ts`

## Verification Results (Verified 2026-12-24)
- [x] `compile_applet`: Build succeeded (`frontend/dist/` generated cleanly)
- [x] `lint_applet`: 0 warnings, 0 errors across 55 files (116 rules)
- [x] Unit tests (`tests/routes.test.ts`, `tests/server-proxy.test.ts`, `frontend/tests/theme-tokens.test.ts`, `frontend/tests/dashboard-api.test.ts`): **16/16 passed**
- [x] Hardcoded `localhost` / `127.0.0.1` check in `frontend/src/`: **Clean (0 matches)**
- [x] `frontend/vercel.json`: Valid JSON
- [x] Playwright CLI browser QA (prior build turn): Verified desktop `1440×900` and mobile `390×844` across portal, all 9 workspaces, 3D building twin, and Presentation Mode

## External Actions Remaining (Outside This Container)
1. In your local `C:\Projects\SeismoTwin` Windows repo, run `.\scripts\start-seismotwin.ps1` to auto-start your existing FastAPI backend on `127.0.0.1:8000` and connect the frontend on `localhost:3000`.
2. Deploy your external FastAPI backend (with persistent disk for datasets/models) to Render, Railway, or Docker using `deployment/render.yaml` or `deployment/Dockerfile.backend.example`, setting `BACKEND_APP_MODULE` and `ALLOWED_ORIGINS`.
3. Import this repo into Vercel with **Root Directory = `frontend`** and set `VITE_API_BASE_URL` to your deployed HTTPS backend URL.
