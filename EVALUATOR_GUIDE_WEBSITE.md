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
- Switch regions (**Antakya**, **Jindires**, **Nurdagi**, or **All regions overview**).
- Choose **Load viewport sample** (fast points for huge cities like Antakya) or **Load GeoJSON** (exact polygon footprints, including `MultiPolygon`).
- Filter by **Damage class (`1`–`4`)** and toggle region centroids.
- Click any building polygon/point or search by ID (e.g., `NURDAGI_000026`) → inspect its summary on the right → click **Open in Assess** to jump directly to its full record.
- **Export GeoJSON** downloads the active layer.

#### 3. Assess (`/app/assess`)
Unified building-level damage, uncertainty, and neighborhood inspection with **3 tabs**:
- **Building record:** Displays the selected building's recorded class, MLP prediction, GCN prediction, normalized entropy (uncertainty), whether the models disagree, 50m neighbor count, **class-probability bar chart**, expandable **Technical site & hazard features** (`dem_raw`, `epicenter_raw`, `fault_raw`, `lithology_raw`, `pgv_raw`, VOI scores), and an **optional lazy-loaded 3D structural preview** (clearly labeled as *illustrative*, not a CAD model). Exports JSON.
- **Predictions & disagreements:** Auto-loads a real building table. Filter by **Region**, **Damage class**, and check **MLP/GCN disagreement only** (e.g., 66 disagreements in Nurdagi). Exports CSV.
- **Spatial context (50m graph):** Auto-loads the real 50m graph summary (`30,122` nodes, `351,434` undirected edges, `702,868` directed edges, `87` isolated buildings), draws a live **1-hop ego-network** canvas around the selected building, and plots the **degree distribution histogram**.

#### 4. Prioritise (`/app/prioritise`)
A **guided 3-step inspection ranking workflow** that auto-loads default results immediately:
1. **Choose a strategy** (each explained in plain language): *Spatially Weighted VOI*, *Unweighted VOI*, *Uncertainty × Connectivity*, *Highest Uncertainty (Entropy)*, *Highest Spatial Degree*, or *Random Baseline*.
2. **Set scope & budget:** Region, allocation rule (*Global* vs. *Region-stratified*), inspection reliability `q` (`60%`, `75%`, `90%`), budget fraction (`1%`–`10%`), and rows returned.
3. **Review ranked results:** Top-20 score bar chart, **deterministic step-by-step replay** (`←` / `→` / `Assess #N`), full table showing rank, degree, entropy, and EVSI score, CSV/JSON export, and one-click **Assess →** handoff.

#### 5. Simulate (`/app/simulate`)
Interactive conditional disruption laboratory:
- Configure **policy**, **region** (Nurdagi defaults first so trials finish in seconds!), and **budget fraction**, with collapsible **Advanced simulation parameters** (allocation, containment probability, duration, paired Monte Carlo trials).
- Click **Run real trials** → executes a **real background job on the Python backend** over the 50m CSR spatial graph (via allowlisted `POST /api/v1/jobs/simulations`). Tracks live status (`Queued → Running → Completed / Cancelled / Failed`) and supports real cancellation.
- Displays **mean relative reduction**, **inspected budget**, and **mean affected buildings (policy vs. baseline)**.
- **Archived experiment results** auto-load the real horizon-corrected experiment CSVs (`overall: 432`, `scenario: 3,996`, `best_policy: 72`, `run_metrics: 79,920`) with chart, table, and CSV export.

#### 6. Research (`/app/research`)
Readable academic evidence hub with **4 tabs**:
- **Methodology & data:** Features, CRS definitions (`EPSG:4326` display vs. `EPSG:32637` metric graph), verified regional table.
- **Model comparison:** MLP vs. GCN grouped bar chart, **both confusion matrices**, **per-class Precision / Recall / F1 / Support table**, saved checkpoint registry loader (`15 MLP + 15 GCN` + ablation variants), and **live PyTorch inference** (`POST /api/v1/models/predict` on real `.pt` weights!).
- **Statistical evidence:** Auto-loads the **54/54 audit verification strip**, **79,920 corrected runs**, **0 truncated runs**, and **720 paired max-T simultaneous bootstrap comparisons** (with exact `mean_paired_difference`, `95% max-T CI`, and `Includes 0?` columns).
- **Limitations:** Clear responsible-use summary and **Export summary (.md)**.

#### Secondary Utility: System & Diagnostics (`/app/system`)
Accessible quietly from the bottom of the left sidebar:
- Runs **11 live GET endpoint health probes** showing status codes and latency (ms).
- Displays the **Backend dataset registry** (every parquet, GeoJSON, and CSV table with row counts).
- Provides an **In-memory CSV / GeoJSON schema audit** (`POST /api/v1/datasets/inspect-upload`) that validates files and Shapely geometries without ever modifying repository research data.

### Helpful Extras
- **Light / Dark / System theme toggle** in the top bar (global and saved automatically).
- **Quick Jump (`Ctrl+K` / `Cmd+K`)** optional keyboard palette for fast navigation.
- **Keyboard shortcuts `1`–`6`** jump directly between main workspaces.

---

## 4. Suggested 5-Minute Live Demo Script for Your Evaluator

1. **Start on Home (`/`, 30 sec):** Show the green live badge (`30,122 buildings`) and click **Nurdagi** on the SVG map to jump straight into **Explore**.
2. **Explore (45 sec):** Point out the real polygon footprints colored by damage class (`1`–`4`), filter to Class `4`, click one building, and click **Open in Assess**.
3. **Assess (60 sec):** Show the building's real recorded class vs. MLP/GCN probabilities, open **Technical site & hazard features**, optionally open the **Illustrative 3D preview**, then click **Spatial context (50m graph)** to show its real 50m neighbor ego-network.
4. **Prioritise (45 sec):** Show the 6 plain-language strategies, switch between *Global* and *Region-stratified*, point out the top-20 priority chart and **Assess →** handoff.
5. **Simulate (60 sec):** Click **Run 5 real trials** on Nurdagi, watch the live job progress from *Queued → Running → Completed*, and show the real reduction vs. no-inspection baseline alongside the archived experiment chart.
6. **Research (60 sec):** Show the **honest** MLP vs. GCN Macro-F1 (~31%), confusion matrices, run one live PyTorch prediction on `NURDAGI_000026`, and open **Statistical evidence** to show the `54/54` audit checks and `720` paired max-T bootstrap tests.

---

## 5. Quick Answers to Likely Evaluator Questions

- **"Is any data fake or hardcoded?"** — No. Every metric, polygon, graph edge, ranking, model prediction, simulation run, and bootstrap interval comes live from the real Python backend. When the backend is disconnected, the UI explicitly shows offline / `503 unconfigured`.
- **"Why are the Macro-F1 scores around 31%?"** — Because the models only use 5 regional/site hazard features (`dem_raw`, `epicenter_raw`, `fault_raw`, `lithology_raw`, `pgv_raw`), face strong class imbalance, and are evaluated rigorously with **spatial block cross-validation** (no random split leakage!). Showing modest, honest scores is a scientific strength—and motivates why **uncertainty & human-in-the-loop prioritisation** matter.
- **"Is the 3D building viewer an engineering simulation?"** — No. It is clearly labeled an **illustrative preview** and is lazy-loaded only on demand so it never slows down the rest of the website.
