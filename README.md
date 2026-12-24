# SeismoTwin — Earthquake Intelligence Platform

Remastered scientific observatory frontend for earthquake building damage intelligence, uncertainty triage, spatial graph exploration, and 3D structural inspection across **Antakya**, **Jindires**, and **Nurdagi**.

## Important Repository Scope

This repository contains the **Node.js / Express host (`server.ts`) and React + Vite SPA (`frontend/`)**. It does **not** embed the external Python/FastAPI backend, raw building datasets, trained PyTorch models, or graph edge files.

- When `FASTAPI_BACKEND_URL` is unset, `/api/v1/*` honestly returns **HTTP 503 (`unconfigured`)**.
- Zero synthetic building records, fake model metrics, fabricated graph edges, or mock simulation progress bars are rendered.
- `server.ts` enforces a strict **GET-only reverse proxy** for `/api/v1/*`.

## Nine Integrated Workspaces

1. **Observatory** (`/app/overview`) — Draggable, snap-to-corner command panels unifying telemetry, damage distribution, model evidence, and provenance.
2. **Earth Explorer** (`/app/spatial-explorer`) — MapLibre GL geographic workstation anchored on verified EPSG:4326 centroids with on-demand GeoJSON loading and export.
3. **Building Intelligence** (`/app/buildings`) — Search live buildings or preview clearly labeled illustrative archetypes inside a composite Three.js **3D Building Twin** with damage-class modes and a collapsible bottom control dock.
4. **Spatial Network** (`/app/spatial-network`) — Degree-distribution histogram, isolated-node metrics, and focal building ego-network canvas.
5. **Inspection Intelligence** (`/app/damage-inspection?tab=inspection`) — Six prioritization strategies, budget & entropy filters, deterministic replay, and CSV/JSON exports.
6. **Simulation Laboratory** (`/app/simulation-laboratory`) — Reproducible scenario specification exporter and read-only simulation archive viewer.
7. **Model Intelligence** (`/app/model-intelligence`) — MLP vs. GCN out-of-fold validation comparison, class-wise precision/recall/F1, confusion matrices, and disagreement explorer.
8. **Research Evidence** (`/app/research-evidence`) — Archival light-theme dossier with sticky contents, coordinate provenance, paired statistical tests, limitations, and Markdown report export.
9. **Control Centre** (`/app/control-centre`) — Multi-endpoint GET diagnostics, client-side CSV/GeoJSON schema validator, and snapshot exports.

## Local Setup (Windows PowerShell)

```powershell
# Optional: point to your running FastAPI research backend
$env:FASTAPI_BACKEND_URL = "http://127.0.0.1:8000"

# Start on http://localhost:3000
.\scripts\start-seismotwin.ps1

# Stop port 3000
.\scripts\stop-seismotwin.ps1
```

## Verification Commands

```bash
npm run build
npm run lint
```
