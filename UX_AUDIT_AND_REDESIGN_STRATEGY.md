# SeismoTwin — UX Audit & Redesign Strategy

**Date:** 2026-12-29
**Scope:** Complete product-experience redesign of `C:\Projects\SeismoTwin\SeismoTwin_Final\frontend\` while preserving 100% of the FastAPI backend (`src/api/`), research datasets (`data/`), PyTorch checkpoints (`models/`), experiment outputs (`experiments/`), and secure Express proxy (`server.ts`).

---

## 1. Honest Audit of the Previous Frontend (Source-Verified)

Inspecting every route, shell component, stylesheet, and workspace in the merged `SeismoTwin_Final` frontend revealed the following UX, visual, navigation, and architectural issues:

### A. Visual & Identity Problems
- **Neon "hacker console" aesthetic:** `#040913` near-black canvas paired with saturated electric cyan (`#22d3ee`), glowing radial gradients, sharp hairline console chrome, and monospace uppercase kickers on nearly every card (`OBSERVATORY TELEMETRY · OVERVIEW + REGIONS`, `WORKSPACE 05 · DECISION SUPPORT · /API/V1/INSPECTION/RANKINGS`). This reads as an internal monitoring terminal rather than a trustworthy scientific research platform.
- **Arbitrary route-forced theme switching:** `/app/research-evidence` forced Light mode while the other 8 workspaces forced Dark mode, creating jarring flashes and inconsistent mental models when browsing across modules.
- **Excessive micro-labels & technical jargon on primary surfaces:** API paths (`/api/v1/inspection/rankings`), internal column names (`damage_lev`, `voi_evsi_spatial_weighted_q75`), and model abbreviations (`MLP`, `GCN`, `EVSI`) appeared directly in headers before explaining what they mean to a first-time visitor.

### B. Navigation & Information Architecture Overload
- **9 competing workspaces + 4 public routes + 3 simultaneous chrome layers:** A floating hover/pin left rail, a floating top utility bar, a floating bottom `CommandDock`, and a slide-out `ContextualInspector` all competed for viewport attention.
- **Duplicate/overlapping workflows:** `Overview`, `Model Intelligence`, `Damage Intelligence`, and `Research Evidence` repeated the same MLP vs. GCN metrics and disclaimers. `Building Intelligence` and `Spatial Explorer` split single-building lookup awkwardly.
- **Blocking entry friction:** `BootSequence.tsx` played a 2.3-second full-screen initialization dialog (`role="dialog" aria-modal="true"`) on first visit to `/app/*`, delaying immediate access to actual information.
- **Draggable floating windows on Overview:** Defaulting Overview to 4 draggable, corner-snappable floating panels (`FloatingPanel.tsx`) created unnecessary overlap risk, cognitive load, and layout-management controls (`TL/TR/BL/BR`, `Reset Layout`) that have no value for someone trying to understand earthquake damage findings.

### C. Workflow & Progressive Disclosure Gaps
- **Missing "What am I looking at? / What does this mean? / What can I do next?" narrative:** KPI cards showed numbers (`31.2%`) without plain-language interpretation or clear next actions.
- **Dense forms without guidance:** `InspectionIntelligence` and `SimulationLaboratory` showed technical knobs without short human-readable explanations of what each strategy or parameter does.
- **Public portal hero relied on a decorative 3D globe:** Downloading Three.js (`~570 KB` chunk) on `/` for a procedural spinning globe added heavy bundle weight without clearly communicating the three real study regions (Antakya, Jindires, Nurdagi) and actual building counts.
- **Outdated copy in Presentation Mode:** Slides 6 & 9 still described the earlier GET-only proxy ("7 GET endpoints") even after `server.ts` was upgraded to allowlist 4 POST routes.
- **Unused backend helpers:** `fetchBuildingsViewport` (`GET /api/v1/buildings/viewport`), `fetchGraphEdges`, and `inspectUploadedDataset` existed in `dashboardApi.ts` but were not wired cleanly into the primary workflows.

### D. What Is Already Strong & Must Be Preserved
- **Zero fabricated data:** Every figure comes directly from the real FastAPI backend (`30,122` buildings, `351,434` undirected graph edges, `90` PyTorch checkpoints, `79,920` simulation runs, `720` max-T bootstrap tests).
- **Offline-safe MapLibre GL setup:** `SpatialExplorer.tsx` already configures a self-contained worker and graticule/centroid reference style without depending on restricted public tile servers.
- **Hardened API client & Express proxy:** `dashboardApi.ts` (timeouts, `AbortController`, key normalization, honest `503 unconfigured`) and `server.ts` (GET + 4 allowlisted POST routes, path traversal protection, `405`/`413`/`415` enforcement).
- **Scientific transparency:** Clear separation between illustrative 3D twin geometry and real building records, plus explicit caveats about spatial validation and unresolved ground-truth provenance.
- **Legacy URL resolution:** `config/routes.ts` handles History API paths, query params, and legacy hash routes cleanly.

---

## 2. Reference Product & Design-System Research

| Reference | Principles Extracted | Applied to SeismoTwin |
| --- | --- | --- |
| **Apple HIG** (Clarity, Hierarchy, Depth) | Content is the hero; calm reading order from top-leading edge; progressive disclosure keeps top-level views uncluttered; ≥44px touch targets; adaptive light/dark semantic colors. | Replace floating-window Overview with calm editorial flow; plain-language headings; disclosure panels for raw features and API metadata. |
| **Linear** (Calm UI & Navigation Density) | Softer, low-saturation neutral grays reduce eye strain; recessed sidebars let content lead; unified headers/tabs build muscle memory across workflows. | Single clean left sidebar (or mobile drawer) with recessed surface; consistent page headers & underline tabs across all 6 workflows. |
| **Vercel Geist** (Typography & Subtraction) | Precision hairline borders (`1px`), restrained grayscale ink scale, binary/tight font weights (`400`/`500`/`600`), tight negative heading tracking, sentence-case headings, sparing accent usage. | Crisp neutral palette (`#f8faf9` / `#ffffff` light, `#0f1419` / `#161d26` dark), restrained teal-slate primary accent (`#0f766e` light / `#2dd4bf` dark), sentence-case headings. |
| **NASA Earthdata GIS** | Spatial map exploration anchors around region selection, clear layer toggles, unobtrusive legends, contextual side inspection without losing map room. | Generous Explore workspace with viewport-based loading toggle, clean damage legend, filter bar, and integrated right-hand building detail drawer. |
| **Motion for React** (Accessibility) | Wrap app in `<MotionConfig reducedMotion="user">`; prefer subtle `opacity` / tiny `y` shifts over large spatial sweeps; zero perpetual or blocking animations. | Remove 2.3s blocking `BootSequence`; crisp 160–220ms state/page transitions; respect `prefers-reduced-motion` everywhere. |
| **Radix UI / WCAG 2.2 AA** | Keyboard-first focus management, visible focus rings, `aria-selected`/`aria-expanded` semantics, `role="dialog"` drawers with Escape dismissal, non-color-only encoding. | Accessible tabs, modals, drawers, skip-to-content link, chart data-table alternatives, and labels pairing text + shape/badge alongside damage color. |

---

## 3. Redesigned Information Architecture (6 Primary Workflows + System Utility)

We critically evaluated the original 9-workspace structure and consolidated it into **6 intuitive, task-oriented workflows** plus **1 quiet System Diagnostics utility** in the sidebar footer:

| Primary Nav | Path | Legacy Aliases Preserved | Purpose & Consolidated Capabilities |
| --- | --- | --- | --- |
| **Overview** | `/app/overview` | `/app` | Clear starting point: plain-language summary, live backend status, 3 study-region cards, key verified findings, and direct CTAs into core tasks. |
| **Explore** | `/app/explore` | `/app/spatial-explorer` | MapLibre GL geographic exploration across Antakya, Jindires, and Nurdagi with **GeoJSON + Viewport loading**, damage-class filters, legend, search, and building handoff. |
| **Assess** | `/app/assess` | `/app/buildings`, `/app/spatial-network`, `/app/damage-inspection?tab=damage` | Unified building & damage assessment with 3 tabs: **Building Record** (real record, MLP/GCN predictions, uncertainty, expandable features, clearly labeled optional 3D twin), **Disagreements & Table** (filterable predictions), and **Spatial Context** (50m graph summary + ego-network canvas & degree histogram). |
| **Prioritise** | `/app/prioritise` | `/app/damage-inspection?tab=inspection` | Guided 3-step inspection prioritisation workflow (Strategy explanation → Region/Allocation/Budget → Ranked queue with deterministic replay, rationale columns, CSV/JSON export, and link to Assess). |
| **Simulate** | `/app/simulate` | `/app/simulation-laboratory` | Calm scenario builder with plain-language parameter descriptions, collapsible advanced settings, real backend job execution (`POST /api/v1/jobs/simulations`), polling, cancellation, and policy archive comparison. |
| **Research** | `/app/research` | `/app/model-intelligence`, `/app/research-evidence` | Structured academic hub with 4 tabs: **Overview & Methodology**, **Model Comparison** (MLP vs. GCN, class metrics, confusion matrices, live registry & PyTorch inference), **Statistical Evidence** (720 max-T tests, audit strip), and **Limitations & Export**. |
| *System* (footer utility) | `/app/system` | `/app/control-centre` | Quiet utility view: 11 live GET health probes, dataset registry, local CSV/GeoJSON validator + server-side Shapely audit (`POST /api/v1/datasets/inspect-upload`). |

### Public Scientific Website (Redesigned)
- **`/` (Home):** Editorial hero explaining SeismoTwin in plain language, paired with a **lightweight, accurate EPSG:4326 SVG geographic schematic** of southern Turkey (plotting Antakya, Jindires, and Nurdagi at their true relative coordinates with subtle topographic contour lines — zero Three.js bundle cost on `/`), clear CTAs (**Open application**, **Explore study areas**, **Read methodology**), 3 concise problem/approach pillars, verified study-region cards, and honest scope statement.
- **`/methodology`**, **`/study-regions`**, **`/capabilities`**: Clean scannable prose, visual flow diagrams, and direct links into matching app workflows.

### Eliminated Friction
- **Removed** the 2.3s blocking `BootSequence` dialog.
- **Removed** default draggable floating windows (`FloatingPanel`) and `Reset Layout` clutter on Overview.
- **Removed** competing bottom `CommandDock` (actions consolidated cleanly into the single sidebar + top header; `Ctrl/Cmd+K` Command Palette remains available as an optional power-user shortcut).
- **Removed** arbitrary forced dark/light switching per route; users choose **Light**, **Dark**, or **System** globally.
- **Deferred** Three.js so it loads **only** when a user explicitly opens the optional 3D Building Twin inside **Assess**.

---

## 4. Verification Plan
- Run `npm run build` (`tsc -b && vite build`), `npm run lint` (`oxlint`), `npm run test:proxy`, and `npm run test:frontend`.
- Update route & theme tests to cover the new canonical routes, legacy aliases, and Light/Dark/System tokens.
- Run live FastAPI + Express proxy and inspect all 6 user journeys visually in the browser at desktop (`1440×900`), tablet (`768×1024`), and mobile (`390×844`) viewports where supported.
- Re-package `SeismoTwin_Final.zip` and update all 7 required markdown deliverables.
