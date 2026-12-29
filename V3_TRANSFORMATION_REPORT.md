# SeismoTwin v3 — Transformation & Verification Report

**Date:** 2026-12-29  
**Branch:** `transformation-v3` (branched cleanly from `main` at `1738b8e`)  
**Dataset & Research Integrity:** Verified verbatim (`30,122` buildings, `156` columns, `0` nulls, `0` duplicate IDs, EPSG:4326 CRS; MLP out-of-fold `acc=0.555242`, `bal_acc=0.355497`, `macro_f1=0.312899`; GCN `acc=0.555275`, `bal_acc=0.355368`, `macro_f1=0.311509`; `641` disagreements; mean normalized entropy `0.907501`; `40` completed experiment directories preserved untouched).

---

## 1. Substantive Enhancements Implemented

### Enhancement 1 — Building-Level Explainability
- **Original limitation:** Users could view MLP/GCN predictions and probabilities for a building, but not *which* site/hazard features drove the prediction or how the building compares to the rest of the inventory.
- **What changed:** Added real-time `POST /api/v1/models/explain` (`src/api/observatory_service.py` → `explain_building_prediction`) and an interactive explainability panel in `frontend/src/pages/AssessPage.tsx` with fold selector (`1–5`), plain-language rationale bullets, horizontal diverging ECharts bar chart (`ΔP` in percentage points), and collapsible exact sensitivity & `Input × Gradient` table.
- **Scientific method:** Controlled training-fold mean-masking perturbation (`ΔP_i = P(x)_{c*} - P(x_{-i})_{c*}`), ±1 SD local shift, and exact autograd `Input × Gradient` (`z_i · ∂logit_{c*} / ∂z_i`) executed on saved `SpatialMLP` `.pt` weights. Explicit non-causal warning and local-vs-global distinction included.
- **Result:** Verified live via Express proxy (`HTTP 200`, `499 ms`, 5 features) and visually confirmed on `/app/assess?buildingId=NURDAGI_000026`.

### Enhancement 2 — Spatial Uncertainty & Disagreement Explorer
- **Original limitation:** `ExplorePage` displayed only `damage_lev` categories without spatial uncertainty, model disagreement, or graph connectivity layers.
- **What changed:** Added 4 map layer pills in `frontend/src/pages/ExplorePage.tsx` (**Damage class**, **Uncertainty (entropy)**, **Model disagreement**, **50m graph degree**), continuous gradient & categorical legends, `Min uncertainty`, `Min 50m degree`, and `Disagreements only` filters, plus `MethodTooltip` clarifying *visual patterns* vs. *statistically tested spatial clusters*.
- **Result:** Verified in browser (`874` Nurdagi footprints auto-loaded, all 4 layer pills rendered, zero console errors).

### Enhancement 3 — Inspection Strategy Comparison Laboratory
- **Original limitation:** Users could view only one ranking strategy at a time, making fair trade-off comparisons impossible.
- **What changed:** Added `POST /api/v1/inspection/compare` evaluating 2–6 strategies under **identical** region, building population, budget fraction, allocation rule, and reliability quantile `q`. Added a **Compare strategies** tab in `frontend/src/pages/PrioritisePage.tsx` featuring strategy multi-select pills, grouped ECharts comparison chart (entropy, EVSI, spatial degree), **pairwise Jaccard overlap heatmap**, unique-selection counts, and **consensus priority buildings** table (chosen by ≥2 strategies) with click-to-Assess handoff.
- **Result:** Verified live via Express proxy (`HTTP 200`, `330 ms`, `30,122` population, `1,506` budget, `overlap(random, voi_spatial_weighted)=66`, `jaccard(uncertainty, voi_spatial_weighted)=0.1971`, `25` consensus buildings).

### Enhancement 4 — Robustness & Sensitivity Laboratory
- **Original limitation:** Rich ablation, fold-variance, VOI stability, and external-matching CSV artifacts in `experiments/` were invisible in the app.
- **What changed:** Added `GET /api/v1/experiments/robustness` aggregating 7 completed experiment blocks (`spatial_feature_ablation` 48 rows, `gcn_loss_ablation_50m` 16 rows, `inspection_voi_budget_stability` 180 rows, `inspection_voi_reliability_stability` 36 rows, `inspection_voi_strategy_overlap` 810 rows, `spatial_gcn_50m` fold variation 18 rows, and `external_validation_confidence` summary 1 row). Wired into a new **Robustness & ablations** tab (`?tab=robustness`) in `frontend/src/pages/ResearchPage.tsx` with 3 ECharts plots, external comparison confidence card (`834` Microsoft Nurdagi / `637 ≥90%`, `500` UNOSAT Jindires exact matches), and reliability-stability table.
- **Result:** Verified live via Express proxy (`HTTP 200`, `132 ms`, `7/7` blocks) and visually confirmed in browser.

### Enhancement 5 — Exportable Intelligence Reports (PDF / JSON / CSV)
- **Original limitation:** Users could only export raw CSV/JSON rows without structured methodology, provenance, uncertainty, or limitations.
- **What changed:** Created `frontend/src/utils/reportGenerator.ts` generating print-ready HTML → **Save as PDF** intelligence reports (title, timestamp, subject ID, provenance, methodology, assumptions, uncertainty, bars/tables, and limitations callout) wired into:
  1. Individual Building Assessment (`AssessPage.tsx`)
  2. Regional Inspection Summary (`PrioritisePage.tsx` → Ranked queue)
  3. Inspection Strategy Comparison (`PrioritisePage.tsx` → Compare strategies)
  4. Simulation Result Report (`SimulatePage.tsx`)
  5. Research Evidence Summary (`ResearchPage.tsx`)

### Enhancement 6 — Trust, Evidence Badges & First-Visit Onboarding
- **What changed:** Added reusable `EvidenceBadge.tsx` (`Verified from source`, `Generated by model`, `Simulated`, `Exploratory`, `Not independently validated`, `Unavailable`), accessible click-to-expand `MethodTooltip.tsx` inline explanations, and a dismissible 6-step `FirstVisitTour.tsx` (`Understand → Explore → Assess → Prioritise → Simulate → Verify`) persisted in `localStorage` and reopenable via the top-bar **Guide** button.

---

## 2. Verification Summary

| Check | Status | Actual Result |
| --- | --- | --- |
| Dataset & metric verification | **Passed** | `30,122` rows, `156` cols, `0` nulls, `0` dupes, EPSG:4326, MLP/GCN metrics verified to 6 decimals |
| Standalone Vercel build (`frontend/`) | **Passed** | `tsc -b && vite build` clean (`3,319` modules, `12.61 s`, `index.css` `31.96 kB` / `6.37 kB` gzip) |
| Linter (`oxlint src`) | **Passed** | `0` errors, `1` warning (superseded v1 `GlobeIntroCanvas.tsx`) across `71` files |
| Frontend unit tests (`test:frontend`) | **Passed** | **7/7 passed** (API helpers, `/api/v1` stripping, Light/Dark WCAG 2.2 AA contrast) |
| Route & Express proxy tests (`test:proxy`) | **Passed** | **6/6 passed** (incl. allowlisted `/models/explain` & `/inspection/compare`, clean Windows exit) |
| Live Express → FastAPI E2E (`verify_e2e.py`) | **Passed** | **19/19 passed** (1 transient `WinError 10054` reset on Nurdagi GeoJSON retried cleanly) |
| Live v3 browser QA (`127.0.0.1:3095`) | **Passed** | **5/5 routes passed** (`/`, `/app/overview`, `/app/explore`, `/app/research?tab=robustness`, `/app/assess?buildingId=NURDAGI_000026`), zero console errors, zero horizontal overflow |

---

## 3. Honest Remaining Limitations & Blockers
- **Ground-truth provenance:** Supplied `damage_lev` labels still have unresolved independent field ground-truth provenance.
- **Model performance:** Aggregate out-of-fold Macro-F1 remains modest (~`0.313` MLP / ~`0.312` GCN); GCN does not clearly beat MLP on pooled metrics.
- **Proxy graph:** The 50m proximity graph reflects Euclidean centroid distance inside each region — not physical roads, utilities, or structural load paths.
- **Conditional simulations:** Outcomes depend on assumed propagation/containment parameters, not measured earthquake collapse reductions.
- **Cloud deployment:** Live Vercel/Render deployment was **not** performed from this environment (Vercel requires `VITE_API_BASE_URL` pointing to a separately hosted FastAPI server holding the 3.07 GB `data/` folder).
- **Responsive/a11y automation:** Automated Playwright/axe-core multi-viewport sweeps across `1440×900`, `768×1024`, and `390×844` were not run in this container (browser QA verified at `793×844` only).
- **Legacy v1 JSDOM tests:** Older v1 JSDOM tests remain incompatible with JSDOM 31 (`WebKitCSSMatrix` missing in `echarts/zrender`).
