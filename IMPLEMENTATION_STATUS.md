# SeismoTwin Implementation Status

**Updated:** 2026-12-29 (Post-Redesign & Live QA Verification)

| Area / Feature | Status | Verification Evidence |
| --- | --- | --- |
| Original Python research pipeline (`src/`, `data/`, `models/`, `experiments/`, `reports/`) | **Complete & preserved** | 90 Python modules, 152 data files (3.07 GB), 90 `.pt` checkpoints, 290 experiment files, 7 reports intact verbatim |
| FastAPI backend (`dashboard_api.py`, `observatory_routes.py`, `observatory_service.py`) | **Complete & tested** | **28/28** direct `TestClient` checks passed (incl. 30,122 buildings, 351,434 edges, MLP/GCN PyTorch inference, simulation job + cancel) |
| Express reverse proxy (`server.ts`) | **Complete & tested** | **8/8** route/proxy unit tests + **15/15** live E2E checks (GET + 4 allowlisted POST + `405`/`413`/`415` enforcement) |
| Calm Light / Dark / System Design System (`tokens.css`, `themeTokens.ts`, `app-shell.css`) | **Complete & tested** | WCAG 2.2 AA contrast verified in `theme-tokens.test.ts` (7/7 frontend tests passed); CSS shrank 75% (`130.74 kB` → `26.31 kB`) |
| Simplified 6-Workflow IA + Legacy URL Compatibility (`AppShell.tsx`, `routes.ts`, `navigation.ts`) | **Complete & tested** | All legacy routes & hash URLs map cleanly (`routes.test.ts` passed); blocking `BootSequence` & floating drag windows removed |
| Public Scientific Website (`/`, `/methodology`, `/study-regions`, `/capabilities`) | **Complete & rendered** | Editorial hero + real relative EPSG:4326 SVG study-region map (zero Three.js weight on `/`); verified HTTP 200 live |
| Overview (`/app/overview`) | **Complete & rendered** | Structured responsive layout, live KPIs, question-based ECharts with accessible data-table alternatives; verified live |
| Explore (`/app/explore`) | **Complete & rendered** | Offline-safe MapLibre GL map, GeoJSON + **viewport sample** loading, damage filter, legend, building search & handoff |
| Assess (`/app/assess`) | **Complete & visually verified** | Unified 3-tab view (Record + `?buildingId=` auto-load + optional lazy 3D twin, Disagreements table, 50m Spatial Context); `EmptyState` icon overlap bug caught & fixed |
| Prioritise (`/app/prioritise`) | **Complete & rendered** | Guided 3-step ranking workflow, 6 plain-language strategies, deterministic replay, CSV/JSON export, Assess handoff |
| Simulate (`/app/simulate`) | **Complete & rendered** | Scenario builder + collapsible advanced controls + real backend job runner/poll/cancel + archive comparison |
| Research (`/app/research`) | **Complete & rendered** | 4-tab hub (Methodology, Model comparison + confusion matrices + live PyTorch inference, Statistical evidence, Limitations + `.md` export) |
| System & Diagnostics (`/app/system`) | **Complete & rendered** | 11 GET health probes, dataset registry, in-memory CSV/GeoJSON schema audit (`POST /api/v1/datasets/inspect-upload`) |
| TypeScript build (`npm run build`) | **Passed** | `tsc -b` 0 errors; `vite build` clean (3.29s; Three.js & MapLibre isolated into lazy chunks) |
| Linting (`npm run lint`) | **Passed** | `oxlint`: 0 warnings, 0 errors across 69 files (116 rules) |
| Browser route QA (all 9 routes on live server) | **Passed (read/render)** | Verified HTTP 200, live `30,122` buildings, no horizontal overflow at `793–794px`; caught & fixed `EmptyState` icon overlap |
| Interactive browser click/resize QA (`1440×900`, `768×1024`, `390×844`) | **Blocked by environment** | `webview_browser` click/resize/`networkRequests` timed out at 30s inside container |
| Legacy JSDOM v1 component tests (`app-lifecycle-and-a11y`, `floating-panels`, `ui-primitives`) | **Blocked by environment** | JSDOM 31 lacks `WebKitCSSMatrix` (used by `echarts/zrender`) & Node 512 MB zone OOM when run concurrently |
| Cloud deployment (Vercel / Render) | **Not deployed (ready)** | Templates, headers, SPA rewrites, and env examples complete; no live cloud deploy executed |
