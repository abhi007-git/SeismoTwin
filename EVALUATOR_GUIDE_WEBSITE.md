# SeismoTwin — Evaluator Guide (Part 1): What the Website Is & How to Use It

> **Who this guide is for:** Project evaluators, reviewers, faculty, and anyone seeing SeismoTwin for the first time.
> **Companion guide:** Read [EVALUATOR_GUIDE_TRAINING_AND_RESEARCH.md](./EVALUATOR_GUIDE_TRAINING_AND_RESEARCH.md) to understand how the data, 50m spatial graph, AI models, and simulations were actually built and trained.

---

## 1. What Is SeismoTwin Used For?

After a major earthquake, engineering teams cannot physically inspect every single damaged building right away—there are tens of thousands of buildings and very limited inspectors.

**SeismoTwin** is a **research and decision-support web platform** built around **30,122 buildings** across three heavily affected regions:

| Study Region | Buildings | Geographic Center (EPSG:4326) |
| --- | ---: | --- |
| **Antakya** | 23,167 | `36.2075°N, 36.1541°E` |
| **Jindires** | 6,081 | `36.3949°N, 36.6889°E` |
| **Nurdagi** | 874 | `37.1806°N, 36.7405°E` |
| **Total** | **30,122** | — |

It helps users answer five practical questions:
1. **Where** are the buildings and how are recorded damage levels distributed across each city?
2. **What** do two different AI models (tabular **MLP** vs. graph **GCN**) predict for a specific building—and where do they disagree?
3. **Which** buildings should limited inspection teams check **first** under a tight budget?
4. **How** do different inspection policies affect hypothetical disruption spread in simulations?
5. **How reliable** is the evidence—including honest limitations and uncertainty?

> **Important Scope Note:** SeismoTwin is a **scientific research platform**, not an official emergency response system or certified structural engineering inspection tool.

---

## 2. How to Start It & Check That It Is Connected

You need two running processes locally (one Python backend, one web frontend/proxy):

1. **Terminal 1 — Python FastAPI Backend (port 8000):**
   ```powershell
   cd "C:\Projects\SeismoTwin\SeismoTwin_Final"
   C:\Projects\SeismoTwin\.venv\Scripts\python.exe -m uvicorn src.api.dashboard_api:app --host 127.0.0.1 --port 8000
   ```
2. **Terminal 2 — Web App & Express Proxy (port 3000):**
   ```powershell
   cd "C:\Projects\SeismoTwin\SeismoTwin_Final"
   $env:FASTAPI_BACKEND_URL = "http://127.0.0.1:8000"
   $env:PORT = "3000"
   npm run dev
   ```
3. Open **`http://localhost:3000`** in your browser.
4. Look at the **status pill in the top-right corner**:
   - Green **`Live · 30,122 buildings`** → Frontend and backend are connected and serving real data.
   - Amber **`503 Unconfigured`** or red **`Offline`** → The Python backend is not running or `FASTAPI_BACKEND_URL` is not set. (SeismoTwin never shows fake numbers when disconnected.)

---

## 3. Complete Tour of Everything Inside the Website

### Public Pages (For First-Time Visitors)
- **Home (`/`):** Plain-language introduction, real relative **EPSG:4326 SVG map** of Antakya, Jindires, and Nurdagi (click any city to jump straight into its map), quick cards for all capabilities, and **Open application** button.
- **Methodology (`/methodology`):** Short summary of features, coordinate systems, spatial validation, and honest limitations.
- **Study Regions (`/study-regions`):** Inventory cards comparing Antakya, Jindires, and Nurdagi.
- **Capabilities (`/capabilities`):** One-table overview mapping each workflow to its real backend API endpoint.

### The 6 Main Application Workflows (`/app/*`)

#### 1. Overview (`/app/overview`)
The calm starting dashboard after clicking **Open application**:
- **4 summary numbers:** Total buildings (`30,122`), MLP/GCN disagreements (`641` — verify live pill), Macro-F1 scores (`MLP / GCN`), and simulation run count (`79,920` runs, `720` statistical tests).
- **Two clear charts** (each includes a question-based title, plain-language explanation, and a **View underlying data table** dropdown for accessibility):
  - *How are damage levels distributed?* (Classes `1`–`4`)
  - *Which study region holds the most buildings?*
- **What would you like to do next?** cards leading straight into Explore, Assess, Prioritise, Simulate, and Research.

#### 2. Explore (`/app/explore`)
Interactive geographic map built with **MapLibre GL** (works completely **offline**, zero dependency on external paid tile servers):
- **Auto-loads Nurdagi's 874 real building polygons** as soon as the backend connects and zooms straight in.
- Switch across **4 map analytics layers**: *Damage class* (exact footprints), *Uncertainty (entropy)*, *Model disagreement* (MLP ≠ GCN), and *50m graph degree* — each with a dynamic legend and tooltip noting visual patterns vs. statistical clusters.
- Switch regions (**Antakya**, **Jindires**, **Nurdagi**, or **All regions overview**).
- Filter by **Damage class (`1`–`4`)**, **Min uncertainty**, **Min 50m degree**, **Disagreements only**, and toggle region centroids.
- Click any building polygon/point or search by ID (e.g., `NURDAGI_000026`) → inspect its summary on the right → click **Open in Assess** to jump directly to its full record and explanation.
- **Export GeoJSON** downloads the active layer.

#### 3. Assess (`/app/assess`)
Unified building-level damage, uncertainty, explainability, and neighborhood inspection with **3 tabs**:
- **Building record:** Displays recorded class, MLP & GCN predictions, normalized entropy (`MethodTooltip`), model disagreement flag, 50m neighbor count, **class-probability bar chart**, **live SpatialMLP explainability** (`Why did the model predict this class?` — fold selector `1–5`, plain-language rationale bullets, diverging `ΔP` bar chart, exact `Input × Gradient` table, non-causal caveat), **Report (PDF)** export, expandable hazard features, and an **optional collapsed illustrative 3D preview**.
- **Predictions & disagreements:** Auto-loads a real building table. Filter by **Region**, **Damage class**, and check **MLP/GCN disagreement only** (e.g., 66 disagreements in Nurdagi). Exports CSV.
- **Spatial context (50m graph):** Auto-loads the real 50m graph summary (`30,122` nodes, `351,434` undirected edges, `702,868` directed edges, `87` isolated buildings), draws a live **1-hop ego-network** canvas around the selected building, and plots the **degree distribution histogram**.

#### 4. Prioritise (`/app/prioritise`)
Two tabs for real inspection decision support:
- **Ranked queue:** Guided 3-step ranking (6 plain-language strategies, *Global* vs. *Region-stratified*, reliability `q`, budget `1%`–`10%`), auto-loads default queue (`1,506` ranked), top-20 bar chart, deterministic step-by-step replay, CSV / **Report (PDF)** export, and one-click **Assess →** handoff.
- **Compare strategies:** Multi-select **2 to 6 strategies** under **identical** population, budget, allocation, and reliability `q` (`POST /api/v1/inspection/compare`). Displays a grouped ECharts trade-off chart, **pairwise Jaccard overlap heatmap**, unique-selection counts, **consensus priority buildings** (selected by ≥2 strategies), and JSON / **Report (PDF)** export.

#### 5. Simulate (`/app/simulate`)
Interactive conditional disruption laboratory:
- Configure **policy**, **region** (Nurdagi defaults first so trials finish in seconds!), and **budget fraction**, with collapsible **Advanced simulation parameters** (allocation, containment probability with `MethodTooltip`, duration, paired Monte Carlo trials).
- Click **Run real trials** → executes a **real background job on the Python backend** over the 50m CSR spatial graph (via allowlisted `POST /api/v1/jobs/simulations`). Tracks live status (`Queued → Running → Completed / Cancelled / Failed`) and supports real cancellation.
- Displays **mean relative reduction**, **inspected budget**, and **mean affected buildings (policy vs. baseline)**, plus JSON / **Report (PDF)** export.
- **Archived experiment results** auto-load the real horizon-corrected experiment CSVs (`overall: 432`, `scenario: 3,996`, `best_policy: 72`, `run_metrics: 79,920`) with chart, table, and CSV export.

#### 6. Research (`/app/research`)
Readable academic evidence hub with **5 tabs**:
- **Methodology & data:** Features, CRS definitions (`EPSG:4326` display vs. `EPSG:32637` metric graph), verified regional table.
- **Model comparison:** MLP vs. GCN grouped bar chart, **both confusion matrices**, **per-class Precision / Recall / F1 / Support table**, saved checkpoint registry loader (`15 MLP + 15 GCN` + ablation variants), and **live PyTorch inference** (`POST /api/v1/models/predict` on real `.pt` weights!).
- **Robustness & ablations:** Auto-loads **7 completed experiment blocks** (`GET /api/v1/experiments/robustness`) — spatial feature ablation, GCN class-weighting loss ablation, fold-by-fold spatial CV variation, **external comparison matching confidence** (Microsoft Nurdagi `834` / `637 ≥90%`, UNOSAT Jindires `500` exact), and VOI reliability stability table.
- **Statistical evidence:** Auto-loads the **54/54 audit verification strip**, **79,920 corrected runs**, **0 truncated runs**, and **720 paired max-T simultaneous bootstrap comparisons** (with exact `mean_paired_difference`, `95% max-T CI`, and `Includes 0?` columns).
- **Limitations:** Clear responsible-use summary and **Export (.md)** / **Report (PDF)**.

#### Secondary Utility: System & Diagnostics (`/app/system`)
Accessible quietly from the bottom of the left sidebar:
- Runs **11 live GET endpoint health probes** showing status codes and latency (ms).
- Displays the **Backend dataset registry** (every parquet, GeoJSON, and CSV table with row counts).
- Provides an **In-memory CSV / GeoJSON schema audit** (`POST /api/v1/datasets/inspect-upload`) that validates files and Shapely geometries without ever modifying repository research data.

### Helpful Extras (v3)
- **Dismissible 6-step Quick Guide** on first visit (reopenable anytime via the **Guide** button in the top bar).
- **EvidenceBadges & MethodToolTips** throughout the UI clearly separating *Verified from source*, *Generated by model*, *Simulated*, and *Comparison only* outputs, with plain-language metric explanations.
- **Light / Dark / System theme toggle** in the top bar (global and saved automatically).
- **Quick Jump (`Ctrl+K` / `Cmd+K`)** optional keyboard palette and **`1`–`6`** workspace shortcuts.

---

## 4. Suggested 5-Minute Live Demo Script for Your Evaluator

1. **Start on Home (`/`, 30 sec):** Show the green live badge (`30,122 buildings`) and click **Nurdagi** on the SVG map to jump straight into **Explore**.
2. **Explore (45 sec):** Show the 874 real Nurdagi footprints, toggle **Uncertainty (entropy)** and **Model disagreement** layer pills, filter to disagreements, and click **Open in Assess**.
3. **Assess (60 sec):** Show the building's real recorded class vs. MLP/GCN probabilities, point out the live **Why did the model predict this class?** sensitivity chart & plain-language rationale, mention **Report (PDF)**, then glance at **Spatial context (50m graph)**.
4. **Prioritise → Compare (60 sec):** Show the ranked queue, switch to **Compare strategies**, and highlight the **Jaccard overlap heatmap** and **consensus priority buildings** under identical constraints.
5. **Simulate (45 sec):** Click **Run 5 real trials** on Nurdagi, watch the live job progress from *Queued → Running → Completed*, and compare with the archived experiment chart.
6. **Research (60 sec):** Show honest MLP vs. GCN Macro-F1 (~31%), confusion matrices, open **Robustness & ablations** (feature ablation, GCN loss ablation, fold variance, external matching confidence), and **Statistical evidence** (`54/54` audit checks, `720` max-T tests).

---

## 5. Quick Answers to Likely Evaluator Questions

- **"Is any data fake or hardcoded?"** — No. Every metric, polygon, graph edge, ranking, model prediction, simulation run, and bootstrap interval comes live from the real Python backend. When the backend is disconnected, the UI explicitly shows offline / `503 unconfigured`.
- **"Why are the Macro-F1 scores around 31%?"** — Because the models only use 5 regional/site hazard features (`dem_raw`, `epicenter_raw`, `fault_raw`, `lithology_raw`, `pgv_raw`), face strong class imbalance, and are evaluated rigorously with **spatial block cross-validation** (no random split leakage!). Showing modest, honest scores is a scientific strength—and motivates why **uncertainty & human-in-the-loop prioritisation** matter.
- **"Is the 3D building viewer an engineering simulation?"** — No. It is clearly labeled an **illustrative preview** and is lazy-loaded only on demand so it never slows down the rest of the website.
