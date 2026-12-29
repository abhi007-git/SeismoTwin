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

### Journey 2 — Explore a building & spatial uncertainty (`/app/explore`)
1. Chooses a region (`Antakya`, `Jindires`, or `Nurdagi`) — map smoothly flies to its verified EPSG:4326 centroid.
2. Auto-loads **Nurdagi GeoJSON** (`874` footprints) or switches to a fast **viewport sample** (`GET /api/v1/buildings/viewport`).
3. Switches across **4 map analytics layers**: *Damage class*, *Uncertainty (entropy)*, *Model disagreement*, and *50m graph degree* — with dynamic gradient legends and *visual pattern ≠ statistical cluster* tooltips.
4. Filters by damage class (`1`–`4`), minimum uncertainty, minimum 50m degree, or disagreements only; clicks a building or searches by ID (`NURDAGI_000026`), then clicks **Open in Assess**.

### Journey 3 — Assess damage, explainability & spatial context (`/app/assess`)
1. **Building record tab (`?tab=record`):** Auto-loads record if navigated with `?buildingId=` or from Explore/Prioritise. Shows recorded class, MLP & GCN predictions, normalized entropy + `MethodTooltip`, disagreement status, class-probability comparison chart, **live SpatialMLP feature-sensitivity explainability** (`POST /api/v1/models/explain` — fold selector 1–5, plain-language rationale bullets, diverging ECharts bar chart, collapsible `Input × Gradient` table, non-causal caveat), **Report (PDF)** export, expandable hazard features, and optional collapsed illustrative 3D preview.
2. **Predictions & disagreements tab (`?tab=predictions`):** Filters by region, damage class, and **MLP/GCN disagreement only** (`disagreement=true` on backend).
3. **Spatial context tab (`?tab=network`):** Queries real 50m graph summary (`30,122` nodes, `351,434` undirected edges, `87` isolated), draws 1-hop ego-network around the selected building, and plots the degree distribution histogram.

### Journey 4 — Prioritise inspections & compare strategies (`/app/prioritise`)
1. **Ranked queue tab:** Picks 1 of 6 strategies, sets region, allocation (`global` or `region_stratified`), reliability `q` (`60%`/`75%`/`90%`), and budget (`1%`–`10%`); views top-20 chart, steps deterministically with replay controls, exports CSV / **Report (PDF)**, and clicks **Assess →**.
2. **Compare strategies tab:** Multi-selects 2–6 strategies evaluated under **identical** constraints (`POST /api/v1/inspection/compare`), views grouped uncertainty/EVSI/degree chart, **pairwise Jaccard overlap heatmap**, unique-selection counts, **consensus priority buildings** (selected by ≥2 strategies), and exports JSON / **Report (PDF)**.

### Journey 5 — Run a simulation (`/app/simulate`)
1. Selects policy strategy, region scope (defaults to Nurdagi for fast feedback), and budget fraction.
2. Expands **Advanced simulation parameters** only if needed (allocation, containment probability with `MethodTooltip`, duration, trial count).
3. Clicks **Run real trials** (`POST /api/v1/jobs/simulations` via allowlisted Express proxy), tracks real 5-state progression (`Queued → Running → Completed / Cancelled / Failed`) with 900ms polling, optionally cancels (`POST /api/v1/jobs/{id}/cancel`), and exports JSON / **Report (PDF)**.
4. Loads archived experiment summaries (`GET /api/v1/simulations/overall`, `/best-policy`).

### Journey 6 — Verify research evidence & robustness (`/app/research`)
1. **Methodology & data tab:** Explains features, EPSG:4326 / EPSG:32637 CRS usage, and verified region counts.
2. **Model comparison tab (`?tab=models`):** Plots MLP vs. GCN metrics, confusion matrices, per-class Precision/Recall/F1/Support table, checkpoint registry, and live PyTorch inference (`POST /api/v1/models/predict`).
3. **Robustness & ablations tab (`?tab=robustness`):** Auto-loads 7 completed experiment blocks (`GET /api/v1/experiments/robustness`) — spatial feature ablation, GCN loss-weighting ablation, fold-by-fold spatial CV variation, external matching confidence (Microsoft Nurdagi & UNOSAT Jindires), and VOI reliability stability.
4. **Statistical evidence tab (`?tab=statistics`):** Loads 720 paired max-T bootstrap tests and audit verification summary (`54 passed / 0 failed`, `79,920 corrected runs`).
5. **Limitations tab (`?tab=limitations`):** Lists scope, label-provenance, proximity-graph, and conditional-simulation boundaries; exports `.md` or **Report (PDF)**.

---

## Automated Browser QA Results & Honest Limits

> **Distinction:** Automated browser checks verify rendering and real backend connectivity inside our test environment—they are **not** a substitute for usability testing with external human participants.

- **Verified live on v3 (`http://127.0.0.1:3095` → FastAPI `127.0.0.1:8095`):**
  - **5/5 routes passed** (`/`, `/app/overview` incl. dismissible 6-step `Quick guide`, `/app/explore` 874 polygons + 4 layer pills, `/app/research?tab=robustness`, `/app/assess?buildingId=NURDAGI_000026` live PyTorch explainability diverging chart) with zero console errors and zero horizontal overflow at `793×844`.
  - **19/19** Express → FastAPI E2E API checks passed (incl. `/models/explain`, `/inspection/compare`, `/experiments/robustness`, and cold PyTorch `/models/predict`).
- **Not run in this container:** Automated multi-viewport Playwright / `axe-core` sweeps (`1440×900`, `768×1024`, `390×844`).
