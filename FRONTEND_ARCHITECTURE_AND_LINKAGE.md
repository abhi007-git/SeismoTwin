# SeismoTwin — Complete Frontend Presentation & Project Linkage Guide

> **Authoritative Source:** `C:\Projects\SeismoTwin\SeismoTwin_Final\frontend\`
> **Design Identity:** *Hybrid Scientific Observatory* (React 19 + TypeScript + Vite 8 + ECharts 6 + MapLibre GL 6 + Three.js + Motion 14 + Lucide Icons)
> **Purpose:** Complete, code-verified reference explaining **how the entire frontend looks, behaves, and renders** and **how every screen, component, interaction, and visual links to the real SeismoTwin backend, datasets, spatial graph, PyTorch models, and simulation engine.**

---

## 1. End-to-End Architecture & Data Flow

The frontend **never** fabricates synthetic building records, predictions, or simulation results. Every quantitative figure, map footprint, model metric, ranking, graph summary, and simulation output flows through a single centralized API client (`frontend/src/services/dashboardApi.ts`) to the FastAPI backend (`src/api/dashboard_api.py` + `src/api/observatory_routes.py`), either directly via `VITE_API_BASE_URL` or through the hardened same-origin Express reverse proxy (`server.ts`).

```mermaid
flowchart LR
    U["User Browser\n(React 19 + Vite 8)"] -->|"Same-origin /api/v1/*\n(default via Express)"| P["server.ts\nExpress Reverse Proxy\n(GET + 4 Allowlisted POST)"]
    U -.->|"Standalone Vercel mode\n(VITE_API_BASE_URL)"| F["FastAPI Backend\nsrc.api.dashboard_api:app"]
    P -->|"FASTAPI_BACKEND_URL\n(no redirects, strict limits)"| F

    F --> D1["buildings_experiment_integrated.parquet\n(30,122 buildings)"]
    F --> D2["buildings_{region}.geojson\n(EPSG:4326 footprints)"]
    F --> D3["building_graph_{nodes,edges}_50m.parquet\n(30,122 nodes · 351,434 undir. edges)"]
    F --> D4["models/{baselines,gnn}/*.pt\n(90 PyTorch checkpoints)"]
    F --> D5["experiments/*.csv, *.json\n(79,920 sim runs · 720 max-T tests)"]
```

### Runtime Modes

| Mode | Frontend URL | `VITE_API_BASE_URL` | API Path Used | Proxy Active? |
| --- | --- | --- | --- | --- |
| **Local unified (recommended)** | `http://localhost:3000` | `""` (empty) | Same-origin `/api/v1/*` | Yes (`server.ts` → `FASTAPI_BACKEND_URL`) |
| **Standalone Vite dev** | `http://localhost:5173` | `http://127.0.0.1:8000` | Direct CORS to FastAPI | No |
| **Production (Vercel + Render/Docker)** | `https://<app>.vercel.app` | `https://<api>.onrender.com` | Direct HTTPS + CORS (`CORS_ALLOWED_ORIGINS`) | No |

When `FASTAPI_BACKEND_URL` is missing or invalid in proxy mode, `server.ts` returns **HTTP 503 (`{ status: "unconfigured" }`)**. The frontend detects this via `isUnconfigured503Error()`, displays honest unavailable/offline states, and leaves live figures as `—` rather than filling them with placeholder numbers.

---

## 2. Technology Stack & Entry Pipeline

From `frontend/package.json` and root `package.json`:

| Package | Role |
| --- | --- |
| `react` / `react-dom` (`^19.3.1`) | UI runtime (`src/main.tsx` mounts `<App />`) |
| `typescript` (`~7.0.2`) & `vite` (`^8.4.0`) | Strict type checking (`tsc -b`) and ES-module bundling/code-splitting |
| `echarts` (`^6.1.0`) & `echarts-for-react` (`^3.1.0`) | Data visualizations (donut, grouped bar, histogram, recall, simulation bars) |
| `maplibre-gl` (`^6.20.0`) | Geospatial footprint & centroid workstation (`SpatialExplorer.tsx`) |
| `three` (`^0.187.0`) | Interactive 3D Earth globe (`EarthGlobe3D.tsx`) & 3D structural twin (`BuildingTwin3D.tsx`) |
| `motion` (`^14.14.0`) | Spring/bezier transitions, draggable panels, reduced-motion respect (`<MotionConfig reducedMotion="user">`) |
| `lucide-react` (`^1.84.0`) | Crisp technical iconography |
| `oxlint` (`^1.94.0`) | Fast linting (55 files, 116 rules, 0 warnings/errors) |
| `express` (`^5.3.0`) & `tsx` (`^4.23.15`) | Local dev/production host & secure `/api/v1/*` reverse proxy (`server.ts`) |

### Zero-Flash HTML Boot (`frontend/index.html`)

Before React executes, an inline synchronous script inspects `window.location.pathname`, `window.location.hash`, and `localStorage["seismotwin_theme_overrides_v1"]`:
- Sets `document.documentElement.dataset.theme` to **`light`** on `/app/research-evidence`, **`dark`** on all other routes (unless overridden by user preference).
- Sets `colorScheme` and immediate `backgroundColor` (`#f2f5f9` light / `#040913` dark) so there is zero white/dark flash on first paint.
- Loads Google Fonts: **Manrope** (display headings), **DM Sans** (UI/body prose), and **DM Mono** (numeric telemetry, IDs, kickers, badges).

---

## 3. Visual Identity, Design Tokens & Styling Layers

### Stylesheet Hierarchy (`frontend/src/`)

| File | Responsibility |
| --- | --- |
| `styles/tokens.css` | Authoritative CSS custom properties for Dark Observatory & Scientific Light themes (mirrored 1:1 in `config/themeTokens.ts` and verified by `tests/theme-tokens.test.ts` for WCAG 2.1 contrast) |
| `index.css` | Global resets, font imports, scrollbar/selection styles |
| `App.css` | Shell layout, floating rail, top bar, command dock, contextual inspector, floating draggable panels, responsive breakpoints |
| `styles/remaster.css` | Public portal, hero/3D globe layout, presentation mode, command palette |
| `styles/observatory-modules.css` | Consistent module headers, cards, control bars, tables, disclaimer banners, research dossier, network layout |
| `SimpleDashboard.css` | Additional dashboard primitive styling |

### Exact Color Palette (`config/themeTokens.ts` ↔ `styles/tokens.css`)

| Semantic Token | Dark Observatory Mode | Scientific Light Mode | Usage |
| --- | --- | --- | --- |
| `canvasBg` | `#040913` | `#f2f5f9` | Page & coordinate grid canvas |
| `surfaceHud` | `rgba(9, 17, 31, 0.9)` | `rgba(255, 255, 255, 0.94)` | Floating panels, top bar, rail |
| `surfaceSolid` | `#0a1425` | `#ffffff` | Solid cards, dialogs |
| `surfaceElevated` | `#101e36` | `#f1f5fa` | Hover surfaces, inputs |
| `surfaceRecessed` | `#07101f` | `#f7f9fc` | Code/table wells |
| `textPrimary` | `#eef4fb` | `#0f172a` | Primary headings & metrics |
| `textSecondary` | `#9bb0ca` | `#475569` | Body & descriptions |
| `textMuted` | `#839bb8` | `#52647a` | Kickers, axis labels, footers |
| `accentCyan` / `chart.modelGcn` | `#22d3ee` | `#0891b2` | Active focus, GCN series, primary actions |
| `accentIndigo` / `chart.modelMlp` | `#818cf8` | `#4f46e5` | MLP baseline series |
| `accentTeal` | `#2dd4bf` | `#0d9488` | Geospatial / graph accents |
| `accentAmber` | `#f59e0b` | `#b45309` | Warnings, triage priority, Class 2 |
| `accentEmerald` | `#34d399` | `#059669` | Healthy / live status |
| `accentRose` | `#fb7185` | `#be123c` | Errors / offline alerts |

### Damage Severity Color Ramp (ColorBrewer-informed ordered perceptual steps)

| `damage_lev` | Dark Hex | Light Hex | Label |
| --- | --- | --- | --- |
| Class `1` | `#22d3ee` | `#0891b2` | Intact / Minor |
| Class `2` | `#f59e0b` | `#d97706` | Moderate |
| Class `3` | `#fb923c` | `#ea580c` | Severe |
| Class `4` | `#f43f5e` | `#e11d48` | Collapse Risk |
| Unknown | `#64748b` | `#64748b` | Unclassified / Missing |

### Default Theme Per Route

- **Dark Observatory** (`#040913`): Public portal routes and 8 of 9 observatory workspaces.
- **Scientific Light** (`#f2f5f9`): Default on **Research Evidence** (`/app/research-evidence`) for comfortable long-form scientific reading.
- Users can toggle Dark/Light on any Observatory workspace via the Top Utility Bar; per-page overrides persist in `localStorage["seismotwin_theme_overrides_v1"]`.

### Motion Language (`config/motion.ts`)

- Global ease curve: `MOTION_EASE = [0.16, 1, 0.3, 1]` (crisp exponential deceleration); exit curve: `[0.4, 0, 1, 1]`.
- Page transitions: `0.28s` enter (`opacity: 0, y: 14, scale: 0.992 → 1`), `0.18s` exit.
- Springs: `springSnappy` (`stiffness: 420, damping: 34, mass: 0.85`) for button taps; `springNav` (`stiffness: 460, damping: 36`) for the sliding active pill (`layoutId="observatory-nav-pill"`).
- **Reduced Motion:** `<MotionConfig reducedMotion="user">` wraps the entire app; `BootSequence`, `AnimatedNumber`, `ECharts`, `EarthGlobe3D`, `BuildingTwin3D`, and `FloatingPanel` all honor `prefers-reduced-motion`.

---

## 4. Routing System (`config/routes.ts`)

History-API SPA routing with canonical URLs, legacy normalization, query-param preservation, and explicit 404 fallback.

### Public Scientific Portal Routes

| Path | `PublicRouteId` | Description |
| --- | --- | --- |
| `/` | `portal-home` | Public landing portal with lazy-loaded 3D Earth Globe, verified study regions, workspace launcher cards |
| `/methodology` | `methodology` | Spatially blocked validation rationale, label provenance limits, conditional simulation design |
| `/study-regions` | `study-regions` | Antakya, Jindires, Nurdagi inventory breakdown & coordinate registry |
| `/capabilities` | `capabilities` | Overview of all 9 Observatory workspaces and architecture |

### Observatory Workspace Routes (9 Canonical Workspaces)

| Key | Path | Sidebar Label | Section | Lazy Component |
| --- | --- | --- | --- | --- |
| `1` | `/app/overview` | Observatory | INTELLIGENCE | `Overview` (eagerly loaded) |
| `2` | `/app/spatial-explorer` | Earth Explorer | INTELLIGENCE | `SpatialExplorer` |
| `3` | `/app/buildings` | Building Intelligence | INTELLIGENCE | `BuildingIntelligence` |
| `4` | `/app/spatial-network` | Spatial Network | INTELLIGENCE | `SpatialNetwork` |
| `5` | `/app/damage-inspection` (`?tab=damage\|inspection`) | Inspection Intelligence | DECISION SUPPORT | `DamageInspection` |
| `6` | `/app/simulation-laboratory` | Simulation Laboratory | DECISION SUPPORT | `SimulationLaboratory` |
| `7` | `/app/model-intelligence` | Model Intelligence | EVIDENCE | `ModelIntelligence` |
| `8` | `/app/research-evidence` | Research Evidence | EVIDENCE | `ResearchEvidence` |
| `9` | `/app/control-centre` | Control Centre | SYSTEM | `ControlCentre` |

### Legacy & Alias Normalization

- `/app` → replaces with `/app/overview`.
- `/damage-intelligence`, `/app/damage-intelligence` → `/app/damage-inspection?tab=damage`.
- `/inspection-intelligence`, `/app/inspection-intelligence` → `/app/damage-inspection?tab=inspection`.
- Duplicate/invalid `?tab=` query params are normalized while preserving non-tab query params (e.g. `?region=antakya&limit=25`).
- Legacy hash URLs (`#/app/overview`, `#/spatial-explorer`, etc.) are automatically upgraded to clean History paths.
- Unknown paths render a dedicated **HTTP 404 · Route Not Found** card with buttons to **Open Observatory** (`/app/overview`) or **Portal Home** (`/`).

---

## 5. Persistent Observatory Shell & Global Controls

When on any `/app/*` route, `App.tsx` renders:

1. **`BootSequence.tsx`** (one-time per browser session, skipped if `?autostart=1` or `prefers-reduced-motion`):
   - `2300ms` minimal initialization overlay (`SEISMOTWIN` emblem, concentric rings, progress sweep, `ENTER COMMAND CENTRE` skip button, `Escape` to dismiss).
   - Stores completion in `sessionStorage["seismotwin_observatory_boot_v1"]` (`App.tsx`).
2. **`ObservatoryShell.tsx`**:
   - **Coordinate Grid Backdrop:** Honest static coordinate graticule (`STAGE: COORDINATE OBSERVATORY · STUDY REGIONS: ANTAKYA · JINDIRES · NURDAGI`).
   - **`TopUtilityBar.tsx`:**
     - Left capsule: mobile menu trigger (≤900px), `SEISMOTWIN` wordmark, animated breadcrumb (`SECTION / Page Label`).
     - Right capsule: live API status pill (`LIVE` / `SYNC` / `503 UNCONFIGURED` / `OFFLINE`, showing host + building count e.g. `30,122 bldgs`, tooltip with endpoint & sync timestamp), **Reset Layout** button (shown on Overview, highlighted when panels are moved), **Refresh** telemetry button, and **Dark/Light** toggle.
   - **`FloatingNavRail.tsx`:**
     - Collapsed icon rail on desktop that expands on **hover** or **Pin Rail** toggle; turns into an accessible modal **drawer** (`role="dialog"`, `aria-modal="true"`, Tab focus trap, `inert` when closed, focus restoration on close) on viewports ≤900px.
     - Displays active spring-animated pill (`layoutId="observatory-nav-pill"`) and keyboard hints (`1–9 · ⌘K JUMP`).
   - **`CommandDock.tsx`:** Bottom floating utility dock with 4 instant actions: **3D Portal** (`/`), **Jump (⌘K)**, **Present** (9-slide walkthrough), and **Provenance** (opens Qualification Dossier in Contextual Inspector).
   - **`ContextualInspector.tsx`:** Slide-in right-hand drawer displaying deep dossiers without leaving the current workspace:
     - `kind: "region"` — building count, % of total, EPSG:4326 centroid, recorded `damage_lev` horizontal bar breakdown.
     - `kind: "model-evidence"` — side-by-side MLP vs. GCN macro-F1, accuracy, balanced accuracy, class-level diagnostics.
     - `kind: "qualification"` — uncertainty summary, verbatim backend `research_qualification` statement, dataset health snapshot.
3. **`CommandPalette.tsx` (`Ctrl+K` / `Cmd+K`):**
   - Searchable quick-jump dialog with Arrow Up/Down, Enter, Escape navigation.
   - Groups: `PORTAL`, `INTELLIGENCE`, `DECISION SUPPORT`, `EVIDENCE`, `SYSTEM`, `REGION` (Antakya/Jindires/Nurdagi centroids), `VIEW` (Presentation Mode, Theme toggle), `ACTION` (Refresh telemetry).
4. **`PresentationMode.tsx` (9-Slide Guided Walkthrough):**
   - Keyboard-navigable (`←`/`→`/`Esc`) full-screen deck summarizing all 9 workspaces with **Open Workspace** deep-link buttons.
   - *Note:* Slides 6 and 9 contain legacy prose referring to a "GET-only proxy" and "seven GET endpoints" from before the `server.ts` POST allowlist expansion; the live workspaces (`SimulationLaboratory`, `ControlCentre`) reflect the updated allowlisted proxy.

### Global Keyboard Shortcuts

| Shortcut | Scope | Action |
| --- | --- | --- |
| `1` – `9` | Observatory (outside inputs) | Jump directly to workspaces 1–9 |
| `Ctrl+K` / `Cmd+K` | Global | Open / toggle Command Palette |
| `Esc` | Global | Close Command Palette → Mobile Drawer → Inspector → Boot overlay |
| `Arrow Keys` (`+ Shift` fine 8px) | Focused `FloatingPanel` | Nudge panel position by 20px (or 8px) with screen-reader announcement |

---

## 6. State Management & Persistence (`useObservatoryState.ts`)

`App.tsx` holds global API telemetry (`data`, `loading`, `apiError`, `apiStatusCode`) and uses `AbortController` + monotonic `requestSeqRef` so switching routes or triggering manual refresh cancels stale in-flight requests and prevents race-condition overwrites.

`useObservatoryState` manages UI/navigation state and browser persistence:

| Storage Key | Store | Purpose |
| --- | --- | --- |
| `seismotwin_observatory_panels_v2` | `localStorage` | Persists 4 Overview panel positions (`snap`, `minimized`, `x`, `y`) and authoritative `focusOrder` z-stack (with automatic migration from `sessionStorage["seismotwin_observatory_panels_v1"]` and safe fallback on corrupt JSON) |
| `seismotwin_theme_overrides_v1` | `localStorage` | Per-workspace `dark`/`light` overrides |
| `seismotwin_observatory_boot_v1` | `sessionStorage` | Suppresses boot animation after first view per tab session |

**Shared Cross-Workspace Context:**
- `selectedRegion`: `"all" | "antakya" | "jindires" | "nurdagi"` — propagates between Spatial Explorer, Building Intelligence, Spatial Network, and Inspection Intelligence.
- `selectedBuildingId` & `selectedBuildingRecord`: clicking **Inspect 3D** / **Open 3D Twin** in Spatial Explorer, Spatial Network, Inspection Intelligence, or Model Intelligence hands that exact building record directly into Building Intelligence.

---

## 7. Detailed Breakdown of Every Page & Project Linkage

### A. Public Scientific Portal (`/`, `/methodology`, `/study-regions`, `/capabilities`)
- **Component:** `PublicPortalPlaceholder.tsx` + lazy `EarthGlobe3D.tsx`.
- **Visual Presentation:**
  - Interactive **Three.js procedural 3D Earth Globe** (`GLOBE_RADIUS = 1.65`, canvas-generated continents & graticule texture, `RoomEnvironment` PBR lighting, `OrbitControls`, glowing sector highlight centered on southern Turkey `36.5°E, 36.6°N`, clickable region camera focus for Overview / Antakya / Jindires / Nurdagi).
  - Hero status pill showing live API count if connected (`30,122`) or configured reference totals from `config/regions.ts`.
  - 9 workspace launcher cards linking directly into `/app/*`.
  - Sub-views for Methodology, Study Regions, and Capabilities.
- **Data Linkage:** Verified EPSG:4326 centroids from `config/regions.ts` (Antakya `36.207456°N, 36.154056°E`, Jindires `36.394902°N, 36.688877°E`, Nurdagi `37.180641°N, 36.740453°E`); live `buildingCount` and `apiOnline` from `/api/v1/health` + `/api/v1/overview`.

---

### B. Workspace 1 — Observatory Overview (`/app/overview`)
- **Component:** `Overview.tsx` (wrapped in `FloatingPanel.tsx` drag-and-snap layer).
- **Layout:** 4 draggable, corner-snappable (`TL`/`TR`/`BL`/`BR`), minimizable floating command panels with live resize clamping (auto-stacks cleanly below `1100px`):
  1. **`telemetry-regional` (top-left, standard):** `MetricCard` KPIs (**Buildings Analysed**, **Study Regions**, **MLP Macro-F1**, **GCN Macro-F1** with `pp vs MLP` delta badge, **Disagreement**, **Entropy**, **Accuracy**, **Balanced Acc.**) + `RegionalInventory.tsx` (ECharts regional bar chart + table) + **Inspect region breakdown** buttons opening Contextual Inspector.
  2. **`damage-uncertainty` (top-right, standard):** `DamageDistribution.tsx` (ECharts donut chart of `damage_lev` 1–4 with `AnimatedNumber` total and per-class legend/counts; uses `.default` interop fix for `echarts-for-react`).
  3. **`model-evidence` (bottom-left, wide):** `ModelPerformance.tsx` (grouped ECharts bar chart comparing MLP vs. GCN on Accuracy, Balanced Acc., Macro-F1 + class-wise recall chart highlighting classes below `LOW_RECALL_THRESHOLD = 0.20` + class metrics table) + **Open Model Dossier in Inspector**.
  4. **`research-provenance` (bottom-right, compact):** `ResearchStatus.tsx` (mean normalized entropy, disagreement count, health dataset counts, verbatim backend qualification statement) + **Open Qualification Dossier**.
- **Backend Linkage:**
  - `GET /api/v1/health` → `building_count`, `simulation_datasets`, `statistical_comparisons`, `status`
  - `GET /api/v1/overview` → `regions`, `damage_class_distribution`, `model_metrics.{mlp,gcn}`, `uncertainty`, `research_qualification`
  - `GET /api/v1/regions` → per-region `building_count` and `damage_distribution`

---

### C. Workspace 2 — Earth Explorer (`/app/spatial-explorer`)
- **Component:** `SpatialExplorer.tsx` (MapLibre GL 6).
- **Visual Presentation:**
  - Full interactive map centered on verified EPSG:4326 study-region centroids with quick fly-to buttons (**All Regions**, **Antakya**, **Jindires**, **Nurdagi**).
  - On-demand **GeoJSON footprint loading** per region (30s timeout) with explicit loading/error notices and GeoJSON export.
  - Inline building ID lookup panel returning full building detail (24 scientific features, `dem_raw`, `epicenter_raw`, `fault_raw`, `lithology_raw`, `pgv_raw`, MLP/GCN predictions, uncertainty, VOI scores) and handoff button to Building Intelligence.
- **Backend Linkage:**
  - `GET /api/v1/regions/{region}/geojson` → streams real `data/processed/dashboard/buildings_{region}.geojson` (`application/geo+json`).
  - `GET /api/v1/buildings/{building_id}` → unwraps `{ building, class_probabilities, qualification }`.
  - *(API helper `fetchBuildingsViewport` for `GET /api/v1/buildings/viewport` is also ready in `dashboardApi.ts`.)*

---

### D. Workspace 3 — Building Intelligence (`/app/buildings`)
- **Component:** `BuildingIntelligence.tsx` + lazy `BuildingTwin3D.tsx` (Three.js).
- **Visual Presentation:**
  - **Interactive 3D Structural Digital Twin:** Composite multi-story building mesh with procedural concrete `CanvasTexture`, `RoomEnvironment` lighting, `OrbitControls`, wireframe structural overlay toggle, reset camera button, **PNG snapshot export** (`exportCanvasPng`), and collapsible bottom control dock.
  - **Damage Class Modes (1–4):** Color-coded structural states (`#22d3ee`, `#f59e0b`, `#fb923c`, `#f43f5e`) plus play/pause illustrative damage progression slider — **explicitly labeled as an Illustrative Visualization** (not finite-element structural engineering).
  - **Live Record vs. Archetype Mode:** Shows 4 labeled illustrative archetype presets (RC Mid-Rise 5-Storey, Corner Frame Block 7-Storey, Low-Rise 3-Storey, Slender Tower 9-Storey) when no live building is selected. When a real `building_id` is looked up or passed from another workspace, displays verbatim backend attributes and JSON export.
  - Graceful fallback when WebGL is unavailable (`hasWebGLSupport()` / `detectSoftwareWebGL()`).
- **Backend Linkage:**
  - `GET /api/v1/buildings/{building_id}` → exact building record (`building` + `class_probabilities` + `qualification`).
  - `GET /api/v1/buildings?region=&limit=` → live candidate picker table.

---

### E. Workspace 4 — Spatial Network (`/app/spatial-network`)
- **Component:** `SpatialNetwork.tsx`.
- **Visual Presentation:**
  - **Focal Building Ego-Network Canvas:** HTML5 `<canvas>` rendering neighborhood topology around the selected building.
  - **50m Graph Summary Header:** Shows exact backend counts when loaded (**30,122 nodes · 351,434 undirected edges · 87 isolated**).
  - **Degree Distribution Histogram:** ECharts bar chart bucketed (`0`, `1–5`, `6–15`, `16–30`, `31–60`, `61–100`, `101+`).
  - **Sampled Graph Nodes Table:** Clickable rows to focus a building or jump directly to **Open 3D Twin**, plus CSV export.
  - Explicit scientific disclaimer: proximity edges represent geographic 50m Euclidean distance, **not** verified road/utility/load-bearing links.
- **Backend Linkage:**
  - `GET /api/v1/graph/summary` → real CSR adjacency stats from `building_graph_{nodes,edges}_50m.parquet` (`observatory_service.py`).
  - `GET /api/v1/graph/building/{building_id}/neighbors?hops=1&limit=80` → real 1- or 2-hop ego-network nodes & edges with `distance_m`.
  - `GET /api/v1/buildings?region=&limit=` → sampled node table.
  - *(Helper `fetchGraphEdges` for `GET /api/v1/graph/edges` is ready in `dashboardApi.ts`.)*

---

### F. Workspace 5 — Damage & Inspection Intelligence (`/app/damage-inspection`)
- **Container:** `DamageInspection.tsx` with accessible `role="tablist"` switching cleanly between `?tab=damage` and `?tab=inspection`.

#### Tab 1: Damage Intelligence (`DamageIntelligence.tsx`)
- Class-wise recall bar chart (MLP vs. GCN, Classes 1–4), confusion matrix viewer toggle (`gcn` / `mlp`), uncertainty summary.
- Filterable building predictions table: **Region**, **Damage Class (1–4)**, and **Disagreement Only** checkbox (queries real backend `disagreement=true` filter across all 30,122 buildings, e.g. `66` disagreements in Nurdagi).
- **Backend Linkage:** `GET /api/v1/overview` + `GET /api/v1/buildings?region=&damage_class=&disagreement=&limit=25&offset=0`.

#### Tab 2: Inspection Intelligence (`InspectionIntelligence.tsx`)
- **Six Canonical Prioritization Strategies:**
  1. `random` — Random Baseline
  2. `highest_uncertainty` — Highest Uncertainty (Entropy)
  3. `highest_spatial_degree` — Highest Spatial Degree
  4. `uncertainty_x_connectivity` — Uncertainty × Connectivity
  5. `voi_unweighted` — Unweighted VOI
  6. `voi_spatial_weighted` — Spatially Weighted VOI
- **Controls:** Strategy, Region Scope, **Allocation** (`global` / `region_stratified`), **Reliability `q`** (`60%` / `75%` / `90%`), **Budget Fraction** (`1%`–`10%`), **Rows** (`10`–`200`), **Min Entropy filter** (`0.00`–`1.00`).
- **Visuals & Actions:** Top-20 priority score ECharts bar chart, **deterministic step-by-step replay** controls (Play/Back/Forward through exact API rank order), ranked table with handoff to 3D Twin, CSV/JSON export.
- **Backend Linkage:** `GET /api/v1/inspection/rankings` (aliases normalized inside `dashboardApi.ts`).

---

### G. Workspace 6 — Simulation Laboratory (`/app/simulation-laboratory`)
- **Component:** `SimulationLaboratory.tsx`.
- **Visual Presentation:**
  - **Scenario Configuration Spec:** Policy strategy selector, budget slider, containment effectiveness slider (`0.00–1.00`), unit cost assumption, **Export Spec JSON**.
  - **Live Backend Job Runner:** **Run Backend Job (5 trials)** button submitting a real paired Monte Carlo job over the 50m CSR spatial graph; **5-state workflow tracker** (`Queued → Running → Completed / Failed / Cancelled`) polling every 1 second; **Cancel Job** button for in-flight runs. Displays exact `job_id`, progress %, `mean_relative_reduction`, `budget_buildings`, and `mean_affected_buildings` once completed.
  - **Registered Simulation Datasets Card:** Displays live row counts reported by `/api/v1/health` (`overall: 432`, `scenario: 3,996`, `best_policy: 72`, `run_metrics: 79,920`).
  - **Policy Archive Comparison:** ECharts bar chart + filterable archive table (CSV/JSON export).
- **Backend Linkage:**
  - `GET /api/v1/simulations/overall`, `/best-policy`, `/scenarios` (normalizes `results` → `items`).
  - `POST /api/v1/jobs/simulations` *(allowlisted POST in `server.ts`)* → executes `_execute_simulation_job()` in background thread pool.
  - `GET /api/v1/jobs/{job_id}` → live progress polling.
  - `POST /api/v1/jobs/{job_id}/cancel` *(allowlisted POST in `server.ts`)* → clean cooperative cancellation.

---

### H. Workspace 7 — Model Intelligence (`/app/model-intelligence`)
- **Component:** `ModelIntelligence.tsx`.
- **Visual Presentation:**
  - **MLP vs. GCN Validation Bar Chart:** Macro-F1, Balanced Accuracy, Accuracy (from out-of-fold spatial validation).
  - **Confusion Matrix & Class-Wise Table:** Toggleable GCN / MLP confusion matrix and per-class precision/recall/F1/support.
  - **Model Registry & Live PyTorch Inference Panel:**
    - **Load Registry** fetches saved checkpoint counts (`SpatialMLP: 15 checkpoints`, `SeismoGCN: 15 checkpoints` + ablation variants) and canonical `feature_order` (`dem_raw`, `epicenter_raw`, `fault_raw`, `lithology_raw`, `pgv_raw`).
    - **Predict** runs a live PyTorch forward pass on a chosen model (`mlp` or `gcn` with 2-hop 50m ego-graph), checkpoint region (`antakya` / `jindires` / `nurdagi`), fold (`1–5`), and `building_id`. Outputs exact `checkpoint`, `predicted_class`, `observed_damage_lev`, `confidence`, `normalized_entropy`, `subgraph_nodes`, and all 4 class probabilities.
  - **Per-Building Predictions Sample Table:** Toggle **Only Disagreement**, load live sample, export CSV, click **Inspect 3D**.
- **Backend Linkage:**
  - `GET /api/v1/overview`, `GET /api/v1/buildings`
  - `GET /api/v1/models/registry`
  - `POST /api/v1/models/predict` *(allowlisted POST in `server.ts`, loads real `.pt` weights via PyTorch)*

---

### I. Workspace 8 — Research & Evidence (`/app/research-evidence`)
- **Component:** `ResearchEvidence.tsx` (**Scientific Light theme default**).
- **Visual Presentation:**
  - Academic reading layout with sticky left **Table of Contents** (`1. Motivation`, `2. Study Regions`, `3. Data Provenance`, `4. Model Comparison`, `5. Statistical Tests`, `6. Limitations`).
  - Verified EPSG:4326 coordinate registry table paired with live API building counts.
  - **Audit Verification Strip** (loaded from `/api/v1/evidence/summary`): `54 passed / 0 failed`, `79,920 corrected runs`, `0 truncated`, `16 loss ablation rows`.
  - **Paired Max-T Statistical Comparisons Table:** Loads all 720 bootstrap comparisons (`comparison`, `metric`, `statistic`, `adjusted_p_value / p_value`, `effect_size`).
  - **Export Report (`.md`):** Downloads a structured Markdown summary (`seismotwin_research_evidence.md`).
  - Clear limitations and responsible-use checklist.
- **Backend Linkage:** `GET /api/v1/overview`, `GET /api/v1/regions`, `GET /api/v1/statistics/comparisons`, `GET /api/v1/evidence/summary`.

---

### J. Workspace 9 — Control Centre (`/app/control-centre`)
- **Component:** `ControlCentre.tsx`.
- **Visual Presentation:**
  - **Proxy Security Boundary Banner:** Documents that `server.ts` forwards `GET /api/v1/*` and only the 4 explicitly allowlisted `POST` routes.
  - **API Endpoint Diagnostics Table:** One-click **Probe All Endpoints** tests **11 live GET endpoints** (Health, Overview, Regions, Buildings, Rankings, Simulation Archive, Statistical Comparisons, 50m Graph Summary, Model Registry, Evidence Summary, Dataset Registry), showing HTTP status, latency (ms), and response detail, with JSON export.
  - **Client-Side File Schema Validator:** Pick or paste CSV, JSON, or GeoJSON (capped at 5 MB client-side preview / 120 KB slice) to validate syntax, feature geometries, and detect canonical SeismoTwin keys (`building_id`, `region`, `damage_lev`, `damage_class`).
  - *(Helper `inspectUploadedDataset` for server-side Shapely geometry auditing via `POST /api/v1/datasets/inspect-upload` is ready in `dashboardApi.ts`.)*
- **Backend Linkage:** Uses shared `probeApiEndpoint()` helper (15s timeout, reports timeouts cleanly as HTTP `504`).

---

## 8. Shared UI Primitives, Exports & Error Handling

| File | Purpose |
| --- | --- |
| `components/ui/EChartSurface.tsx` | Safe ECharts wrapper with `echarts-for-react` `.default` interop, theme sync, ResizeObserver, reduced motion |
| `components/ui/ErrorBanner.tsx` | Surfaces HTTP status codes (`400`, `404`, `422`, `500`, `502`, `503 unconfigured`, `504 timeout`) with retry action |
| `components/ui/ErrorBoundary.tsx` | Per-route React error boundary so one module error never crashes the shell |
| `components/ui/EmptyState.tsx` | Clean empty/not-loaded state messaging with zero fake data |
| `components/ui/LoadingState.tsx` | Skeleton/spinner loading placeholders |
| `components/motion/AnimatedNumber.tsx` | Smooth number counter (respects `prefers-reduced-motion`) |
| `components/motion/PageTransition.tsx` | Route entry/exit transitions |
| `components/motion/RevealSection.tsx` | Staggered section reveal |
| `utils/exports.ts` | Browser download helpers: `exportCsvRows`, `exportJsonFile`, `exportMarkdownReport`, `exportCanvasPng` |

---

## 9. Centralized API Client & Express Proxy Contract

Every HTTP request flows through `frontend/src/services/dashboardApi.ts`:

- **Base URL Safety:** `normalizeApiBaseUrl()` accepts only `http:` / `https:`, rejects embedded credentials, strips trailing slashes.
- **Timeouts:** Merged `AbortController` signals (`15s` default GET, `30s` GeoJSON & POST); timeouts surface cleanly as `DashboardApiError(504, ...)`.
- **Error Parsing:** Extracts JSON `{ detail }` (including FastAPI Pydantic validation arrays) or falls back to HTTP status text.
- **Response Normalization:** Reconciles exact FastAPI keys (`buildings`, `building`, `rankings`, `results`, `mlp_predicted`, `gcn_predicted`, `uncertainty`, `inspection_spatial_degree`, `evsi_spatial_weighted`) and strategy aliases (`uncertainty` → `highest_uncertainty`, `spatial_degree` → `highest_spatial_degree`, `uncertainty_connectivity` → `uncertainty_x_connectivity`, `voi_spatial` → `voi_spatial_weighted`).

### Proxy Allowlist Summary (`server.ts`)

- **GET `/api/v1/*`:** Allowed with strict path validation (blocks `%2e`, `%2f`, `%5c`, `%00`, `%25`, `.`/`..`, `;`, `//`, `\`), base-path preservation, manual redirect handling (`3xx` → `502`), upstream header allowlisting, and abort propagation.
- **POST Allowlist (4 routes only, `application/json` required → `415` otherwise):**
  1. `POST /api/v1/models/predict` (max 64 KB, 30s)
  2. `POST /api/v1/jobs/simulations` (max 64 KB, 30s)
  3. `POST /api/v1/jobs/sim-[a-f0-9]+/cancel` (max 64 KB, 15s)
  4. `POST /api/v1/datasets/inspect-upload` (max 10 MB, 30s)
- **All other mutating requests:** Rejected with **HTTP 405 Method Not Allowed** and an accurate `Allow` header.

For the complete request/response field table of every endpoint, see [API_ENDPOINT_MAPPING.md](./API_ENDPOINT_MAPPING.md).

---

## 10. Verification Summary & Developer Scripts

| Command | Scope | Verified Result |
| --- | --- | --- |
| `npm run build` | `tsc -b && vite build` | **Passed** (0 TS errors; 3,334 modules in 3.29s) |
| `npm run lint` | `oxlint` (55 files, 116 rules) | **Passed** (0 warnings, 0 errors) |
| `npm run test:frontend` | `dashboard-api.test.ts` + `theme-tokens.test.ts` | **Passed (9/9)** |
| `npm run test:proxy` | `routes.test.ts` + `server-proxy.test.ts` | **Passed (8/8)** |
| Live FastAPI → Express E2E | Real `server.ts` → `src.api.dashboard_api:app` | **Passed (15/15)** |
| Direct FastAPI (`TestClient`) | All GET + POST endpoints incl. MLP/GCN inference | **Passed (28/28)** |
| JSDOM UI/lifecycle tests | `app-lifecycle-and-a11y`, `floating-panels`, `ui-primitives` | **Partially failed (1/6)** — `useObservatoryState` passed; 5 blocked by JSDOM 31 missing `WebKitCSSMatrix` in `echarts/zrender` & 512 MB Node zone limit |

### Known Minor Polish Items
- `PresentationMode.tsx` slides 6 & 9 still reference the earlier GET-only proxy copy ("7 GET endpoints") and can be updated whenever desired to mention the 4 allowlisted POST routes and 11 probed GET endpoints.
- `SpatialExplorer.tsx` and `ControlCentre.tsx` already have `fetchBuildingsViewport`, `fetchGraphEdges`, and `inspectUploadedDataset` helpers exported from `dashboardApi.ts` ready for optional UI expansion.
