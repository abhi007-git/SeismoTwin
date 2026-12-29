# SeismoTwin Implementation Status

**Updated:** 2026-12-29 (Post-Redesign & Live QA Verification)

| Area / Feature | Status | Verification Evidence |
| --- | --- | --- |
| Original Python research pipeline (`src/`, `data/`, `models/`, `experiments/`, `reports/`) | **Complete & preserved** | 90 Python modules, 152 data files (3.07 GB), 90 `.pt` checkpoints, 290 experiment files, 7 reports intact verbatim |
| FastAPI backend (`dashboard_api.py`, `observatory_routes.py`, `observatory_service.py`) | **Complete & tested** | **28/28** direct `TestClient` checks passed (incl. 30,122 buildings, 351,434 edges, MLP/GCN PyTorch inference, simulation job + cancel) |
| Express reverse proxy (`server.ts`) | **Complete & tested** | **6/6** route/proxy unit tests (clean exit on Windows, zero hang/DEP0190) + **16/16** live E2E checks (GET + Nurdagi GeoJSON 583 KB + cold PyTorch MLP predict 10.9 s within 60 s timeout + upload + `405`/`413`/`415`; 1 transient `WinError 10054` reset on `/api/v1/simulations/overall` succeeded on retry) |
| Calm Light / Dark / System Design System (`tokens.css`, `themeTokens.ts`, `app-shell.css`) | **Complete & tested** | WCAG 2.2 AA contrast verified in `theme-tokens.test.ts` (7/7 frontend tests passed); CSS shrank 75% (`130.74 kB` → `26.31 kB`) |
| Simplified 6-Workflow IA + Legacy URL Compatibility (`AppShell.tsx`, `routes.ts`, `navigation.ts`) | **Complete & tested** | All legacy routes & hash URLs map cleanly (`routes.test.ts` passed); blocking `BootSequence` & floating drag windows removed |
| Public Scientific Website (`/`, `/methodology`, `/study-regions`, `/capabilities`) | **Complete & rendered** | Editorial hero + real relative EPSG:4326 SVG study-region map (zero Three.js weight on `/`); verified HTTP 200 live |
| Overview (`/app/overview`) | **Complete & rendered** | Structured responsive layout, live KPIs, question-based ECharts with accessible data-table alternatives; verified live |
| Explore (`/app/explore`) | **Complete & visually verified** | Offline-safe MapLibre GL map, `Polygon` + `MultiPolygon` fill + outline layers, **auto-loads Nurdagi (874 footprints)** on connect, viewport sample loader, damage filter, legend, building search & handoff |
| Assess (`/app/assess`) | **Complete & visually verified** | Unified 3-tab view (Record + `?buildingId=` auto-load + optional lazy 3D twin, Disagreements table, 50m Spatial Context); `EmptyState` icon overlap fix verified live |
| Prioritise (`/app/prioritise`) | **Complete & visually verified** | Guided 3-step ranking workflow, auto-loads default queue (**1,506** ranked, top 50 shown), 6 plain-language strategies, deterministic replay, CSV/JSON export, Assess handoff |
| Simulate (`/app/simulate`) | **Complete & rendered** | Scenario builder + collapsible advanced controls + real backend job runner/poll/cancel + auto-loaded archive comparison |
| Research (`/app/research`) | **Complete & visually verified** | 4-tab hub (Methodology, Model comparison + confusion matrices + per-class Precision/Recall/F1/Support table + live PyTorch inference, Statistical evidence w/ real max-T CSV columns, Limitations + `.md` export) |
| System & Diagnostics (`/app/system`) | **Complete & visually verified** | Auto-runs 11 GET health probes (all HTTP 200, 30–225 ms), dataset registry (10 loaded/available), in-memory CSV/GeoJSON schema audit (`POST /api/v1/datasets/inspect-upload`); table column wrap polish applied |
| TypeScript build (`npm run build`) | **Passed** | `tsc -b` 0 errors; `vite build` clean (both root workspace and standalone `frontend/` Vercel build with `three` & `@types/three` declared) |
| Linting (`npm run lint`) | **Passed** | `oxlint`: 0 warnings, 0 errors across 69 files (116 rules) |
| Browser route QA (all live routes) | **Passed** | Post-fix pass on `http://127.0.0.1:3000`: 5/5 re-checked routes passed with zero console errors (`/app/explore` 874 polygons, `/app/assess` EmptyState clean & `?buildingId=NURDAGI_000026`, `/app/prioritise` 1,506 queue, `/app/research` methodology/models/statistics, `/app/system` 11/11 HTTP 200) |
| Interactive browser click/resize QA (`1440×900`, `768×1024`, `390×844`) | **Blocked by environment** | `webview_browser` click/resize/`networkRequests` timed out at 30s inside container |
| Legacy JSDOM v1 component tests (`app-lifecycle-and-a11y`, `floating-panels`, `ui-primitives`) | **Blocked by environment** | JSDOM 31 lacks `WebKitCSSMatrix` (used by `echarts/zrender`) & Node 512 MB zone OOM when run concurrently |
| Cloud deployment (Vercel / Render) | **Not deployed (ready)** | Templates, headers, SPA rewrites, and env examples complete; no live cloud deploy executed |
