# SeismoTwin Design System

**Updated:** 2026-12-29
**Implementation:** `frontend/src/styles/tokens.css`, `frontend/src/config/themeTokens.ts`, `frontend/src/styles/redesign.css`

---

## 1. Design Philosophy

SeismoTwin uses a calm, precise, high-legibility **Scientific Instrument** design language inspired by Apple HIG (hierarchy & progressive disclosure), Linear (low-saturation neutral surfaces & recessed chrome), Vercel Geist (hairline structure & crisp typography), and NASA Earthdata GIS (spatial clarity).

- **Content leads; chrome recedes:** Sidebars and headers use slightly recessed neutral tones with single `1px` hairlines instead of glowing neon borders.
- **Global theme consistency:** Users choose **Light**, **Dark**, or **System** globally (persisted in `localStorage["seismotwin_theme_mode_v2"]`). Default follows the OS preference (`prefers-color-scheme`), falling back to **Light** for crisp daytime scientific readability.
- **No color-only encoding:** Damage classes (`1`–`4`) always pair semantic color with numeric labels and short textual descriptors (`1 · Minor`, `2 · Moderate`, `3 · Severe`, `4 · Collapse Risk`).

---

## 2. Color Tokens (WCAG 2.2 AA Checked)

| Token | Light Mode | Dark Mode | Purpose |
| --- | --- | --- | --- |
| `--st-bg-canvas` | `#f7f8f8` | `#0f1318` | Outer page & recessed chrome canvas |
| `--st-surface-solid` | `#ffffff` | `#161c24` | Primary cards, tables, panels |
| `--st-surface-elevated` | `#f0f3f4` | `#1d2530` | Hover states, subtle inset headers, active pills |
| `--st-surface-recessed` | `#eef1f2` | `#12171e` | Recessed sidebar & code blocks |
| `--st-border-subtle` | `#e4e8eb` | `#232c38` | Dividers, table rows |
| `--st-border-default` | `#d2d8de` | `#2f3b4a` | Card & input hairlines |
| `--st-border-strong` | `#9aa5b1` | `#4b5a6e` | Focus/hover emphasis |
| `--st-text-primary` | `#111827` | `#eef2f6` | Headings, primary metrics, body lead |
| `--st-text-secondary` | `#3d4a5c` | `#b6c2d1` | Body prose, table cells |
| `--st-text-muted` | `#5b6778` | `#8b99ab` | Captions, metadata, placeholders |
| `--st-accent-primary` | `#0f766e` | `#2dd4bf` | Refined teal primary accent (links, active nav, CTAs) |
| `--st-accent-primary-hover` | `#0d5f59` | `#5eead4` | Interactive hover state |
| `--st-accent-primary-soft` | `rgba(15, 118, 110, 0.08)` | `rgba(45, 212, 191, 0.12)` | Active nav pill, subtle highlights |
| `--st-model-mlp` | `#4338ca` | `#818cf8` | MLP baseline chart series |
| `--st-model-gcn` | `#0f766e` | `#2dd4bf` | Spatial GCN chart series |
| `--st-severity-1` | `#0e7490` | `#38bdf8` | Damage Class 1 (Intact / Minor) |
| `--st-severity-2` | `#b45309` | `#f59e0b` | Damage Class 2 (Moderate) |
| `--st-severity-3` | `#c2410c` | `#fb923c` | Damage Class 3 (Severe) |
| `--st-severity-4` | `#be123c` | `#fb7185` | Damage Class 4 (Collapse Risk) |
| `--st-status-ok` | `#047857` | `#34d399` | Live / Healthy / Passed |
| `--st-status-warn` | `#b45309` | `#fbbf24` | Offline / Unconfigured / Caution |
| `--st-status-error` | `#b91c1c` | `#f87171` | Failed / Validation Error |

---

## 3. Typography

- **Display / Headings:** `"Manrope"` (`-0.025em` to `-0.015em` tight tracking, weights `600` / `700`, sentence case).
- **UI & Body Prose:** `"DM Sans"` (readable line height `1.55–1.65`, comfortable measure `≤ 68ch` on prose).
- **Numeric Telemetry & IDs:** `"DM Mono"` with `font-variant-numeric: tabular-nums` so numbers align vertically in tables and KPI rows.

| Role | Size | Weight | Line Height |
| --- | --- | --- | --- |
| Public Hero H1 | `clamp(2.2rem, 4.4vw, 3.4rem)` | `700` | `1.08` |
| Page Title H1 | `clamp(1.5rem, 2.2vw, 1.9rem)` | `650` | `1.2` |
| Section Heading H2 | `1.125rem` (18px) | `600` | `1.3` |
| Card Title H3 | `0.95rem` (15.2px) | `600` | `1.35` |
| Body Copy | `0.9375rem` (15px) | `400` | `1.6` |
| UI / Table Text | `0.84rem` (13.4px) | `400` / `500` | `1.45` |
| Secondary / Caption | `0.78rem` (12.5px) | `400` / `500` | `1.4` |

*(Minimum readable font size enforced: no microscopic `<11px` labels in body UI.)*

---

## 4. Spacing, Radii & Elevation

- **Spacing grid:** `4px` base (`4 / 8 / 12 / 16 / 20 / 24 / 32 / 48 / 64px`).
- **Radii:** `--st-radius-sm: 6px` (inputs, badges), `--st-radius-md: 10px` (buttons, inner boxes), `--st-radius-lg: 14px` (cards, dialogs).
- **Elevation:** Flat hairline-first hierarchy on light/dark surfaces; subtle soft shadow reserved strictly for floating overlays (mobile drawer, command palette, popovers).
- **Layout:** Fixed recessed left sidebar (`240px`) on desktop (≥960px), sticky slim header (`56px`), fluid main container (`max-width: 1320px`, generous outer padding `24px–32px`), full-bleed friendly layout on **Explore** map workspace.

---

## 5. Motion Language

- Global wrapper: `<MotionConfig reducedMotion="user">` (`motion/react`).
- **Page entry/exit:** Subtle `opacity` + `8px` vertical fade (`0.2s`, ease `[0.16, 1, 0.3, 1]`).
- **Active nav indicator:** Shared `layoutId="primary-nav-indicator"` crisp spring slide.
- **Drawers & Command Palette:** `0.18s` calm fade/slide.
- **Zero blocking boot screens**, zero perpetual pulsing/bouncing decorations, zero layout-shift animations.

---

## 6. Reusable Primitive Components (`frontend/src/components/ui/`)

- `PageHeader` — Consistent title, optional breadcrumb, concise subtitle, live status badge, and right-aligned primary action.
- `DisclosurePanel` — Accessible expandable `<details>`-style progressive disclosure section for advanced features, raw JSON/attributes, and accessible chart data tables.
- `ChartCard` — Wraps every ECharts visualization with a **question-based title**, plain-language **interpretation note**, unit caption, and optional **View Data Table** toggle (ensuring charts never rely solely on visuals or color).
- `StatusPill` — Calm semantic dot + short text label (`Live`, `Offline`, `503 Unconfigured`, `Running`, `Completed`).
- `ErrorBanner`, `EmptyState`, `LoadingState`, `ErrorBoundary`, `EChartSurface`.

---

## 7. Brand Motif

Subtle, restrained topographic contour lines and a minimal geometric fault/wave emblem (`SeismoTwinMark.tsx`) used sparingly in the sidebar header and public hero alongside the genuine EPSG:4326 geographic overview map of Antakya, Jindires, and Nurdagi.
