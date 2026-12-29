# SeismoTwin — User Workflows & Journey Testing

**Updated:** 2026-12-29
**Scope:** End-to-end user journeys for the redesigned 6-workflow product experience (`/`, `/app/overview`, `/app/explore`, `/app/assess`, `/app/prioritise`, `/app/simulate`, `/app/research`, plus `/app/system`).

---

## Core Design Questions Answered Across Every Page
1. **What am I looking at?** — Plain-language page titles, question-based chart titles, and human-readable study region labels (`Antakya`, `Jindires`, `Nurdagi`).
2. **What does this mean?** — Short plain-language interpretations under every KPI and chart, non-color-only damage class labels (`Class 1 · Minor / Intact`, etc.), and honest provenance callouts.
3. **What can I do next?** — Explicit action cards, direct row links (`Open in Explore →`, `Assess →`), and automatic cross-workspace handoff of `selectedRegion` and `selectedBuildingId`.

---

## Six Core User Journeys

### Journey 1 — First-time visitor (`/`)
1. Lands on **Public Home** with zero blocking boot overlay and zero Three.js download overhead.
2. Reads headline explaining earthquake damage assessment & inspection prioritisation.
3. Views the **accurate EPSG:4326 geographic overview SVG** plotting Antakya (23,167), Jindires (6,081), and Nurdagi (874).
4. Clicks **Open application** (`/app/overview`), **Explore study areas** (`/app/explore`), or a region marker directly (`/app/explore?region=nurdagi`).

### Journey 2 — Explore a building (`/app/explore`)
1. Chooses a region (`Antakya`, `Jindires`, or `Nurdagi`) — map smoothly flies to its verified EPSG:4326 centroid.
2. Loads either full regional **GeoJSON footprints** (`GET /api/v1/regions/{region}/geojson`) or a fast **viewport sample** (`GET /api/v1/buildings/viewport`).
3. Filters by damage class (`1`–`4`), toggles centroids, clicks a building point/polygon or searches by canonical ID (`NURDAGI_000026`).
4. Clicks **Open in Assess** — carries both `building_id` and its fetched record directly into **Assess**.

### Journey 3 — Assess damage & spatial context (`/app/assess`)
1. **Building record tab (`?tab=record`):** Auto-loads record if navigated with `?buildingId=` or from Explore/Prioritise. Shows recorded class, MLP & GCN predictions, normalized entropy, disagreement status, class-probability comparison chart, expandable technical hazard features (`dem_raw`, `epicenter_raw`, `fault_raw`, `lithology_raw`, `pgv_raw`, VOI), and optional lazy-loaded **illustrative 3D structural preview**.
2. **Predictions & disagreements tab (`?tab=predictions`):** Filters by region, damage class, and **MLP/GCN disagreement only** (`disagreement=true` on backend).
3. **Spatial context tab (`?tab=network`):** Queries real 50m graph summary (`30,122` nodes, `351,434` undirected edges, `87` isolated), draws 1-hop ego-network around the selected building, and plots the degree distribution histogram.

### Journey 4 — Prioritise inspections (`/app/prioritise`)
1. **Step 1:** Picks one of 6 strategies (each explained in plain language).
2. **Step 2:** Sets region, allocation (`global` or `region_stratified`), reliability `q` (`60%`/`75%`/`90%`), budget fraction (`1%`–`10%`), and row limit.
3. **Step 3:** Runs ranking (`GET /api/v1/inspection/rankings`), inspects top-20 bar chart and ranked table, steps deterministically with replay controls, exports CSV/JSON, and clicks **Assess →** on any row to carry that ID straight into **Assess**.

### Journey 5 — Run a simulation (`/app/simulate`)
1. Selects policy strategy, region scope (defaults to Nurdagi for fast feedback), and budget fraction.
2. Expands **Advanced simulation parameters** only if needed (allocation, containment probability, duration, trial count).
3. Clicks **Run real trials** (`POST /api/v1/jobs/simulations` via allowlisted Express proxy), tracks real 5-state progression (`Queued → Running → Completed / Cancelled / Failed`) with 900ms polling, optionally cancels (`POST /api/v1/jobs/{id}/cancel`), and reads completed metrics (`mean_relative_reduction`, `budget_buildings`, `mean_affected_buildings`).
4. Loads archived experiment summaries (`GET /api/v1/simulations/overall`, `/best-policy`).

### Journey 6 — Verify research evidence (`/app/research`)
1. **Methodology & data tab:** Explains features, EPSG:4326 / EPSG:32637 CRS usage, and verified region counts.
2. **Model comparison tab (`?tab=models`):** Plots MLP vs. GCN metrics, displays confusion matrices, loads checkpoint registry (`GET /api/v1/models/registry`), and runs live PyTorch inference (`POST /api/v1/models/predict`).
3. **Statistical evidence tab (`?tab=statistics`):** Loads 720 paired max-T bootstrap tests and audit verification summary (`54 passed / 0 failed`, `79,920 corrected runs`).
4. **Limitations tab (`?tab=limitations`):** Lists scope, label-provenance, proximity-graph, and conditional-simulation boundaries; exports a Markdown summary.

---

## Automated Browser QA Results & Honest Limits

> **Distinction:** Automated browser checks verify rendering and real backend connectivity inside our test environment—they are **not** a substitute for usability testing with external human participants.

- **Verified live against `http://127.0.0.1:3000` → FastAPI `127.0.0.1:8000`:**
  - All 9 routes rendered HTTP `200` with live data (`Live · 30,122 buildings`, `641` model disagreements, `31.3% / 31.2%` Macro-F1, `79,920` simulation records) and zero horizontal overflow at `793–794px`.
  - **Caught & fixed visual bug:** In `EmptyState.tsx`, the database icon overlapped the first character of the heading (`No building selected yet`, `Statistical comparisons not loaded`). Fixed with vertical flexbox layout (`display: flex; flex-direction: column; align-items: center; gap: 8px;`) in `frontend/src/styles/app-shell.css`.
  - **Added UX polish:** Deep-link `?buildingId=...` auto-loading in `App.tsx` + `AssessPage.tsx` (previously passing `?buildingId=NURDAGI_000026` in the URL did not trigger an initial fetch).
- **Blocked by browser sandbox tool timeout:** Interactive Playwright click/resize (`1440×900`, `768×1024`, `390×844`) and `networkRequests()` assertions timed out inside the container's `webview_browser` tool (`30000ms`), so those interactive assertions were verified via live HTTP/API tests (`TestClient` 28/28 + Express proxy E2E 15/15) rather than automated mouse clicks.
