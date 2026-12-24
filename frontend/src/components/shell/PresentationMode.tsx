import { useEffect, useState } from "react";
import { ArrowLeft, ArrowRight, ExternalLink, X } from "lucide-react";
import type { PageId } from "../../types/dashboard";

interface SlideDef {
  pageId: PageId;
  kicker: string;
  title: string;
  summary: string;
  honestNote: string;
}

const SLIDES: SlideDef[] = [
  {
    pageId: "overview",
    kicker: "01 · OBSERVATORY",
    title: "Integrated Seismic Research Observatory",
    summary:
      "Draggable, snap-to-corner command panels unifying regional building inventory, damage label distributions, MLP vs. GCN validation scores, and provenance boundaries.",
    honestNote:
      "All quantitative telemetry streams strictly from /api/v1/* on the FastAPI backend—never fabricated.",
  },
  {
    pageId: "spatial-explorer",
    kicker: "02 · EARTH EXPLORER",
    title: "Verified EPSG:4326 Geographic Exploration",
    summary:
      "MapLibre GL workstation anchored on the verified centroids for Antakya, Jindires, and Nurdagi with on-demand GeoJSON footprint loading and GeoJSON export.",
    honestNote:
      "Offline graticule and reference centroids render immediately; building footprints load live from the backend.",
  },
  {
    pageId: "buildings",
    kicker: "03 · BUILDING INTELLIGENCE",
    title: "Composite 3D Structural Digital Twin",
    summary:
      "Interactive Three.js multi-story building inspector with Class 1–4 visual states, structural wireframe toggle, PNG snapshots, and a collapsible bottom control dock.",
    honestNote:
      "Damage progression animation is explicitly labeled Illustrative Visualization (not finite-element structural engineering).",
  },
  {
    pageId: "spatial-network",
    kicker: "04 · SPATIAL NETWORK",
    title: "Proximity Graph Topology & Ego-Networks",
    summary:
      "Inspect spatial degree distributions, isolated structures, and focal building ego-networks wired to live /api/v1/buildings payloads.",
    honestNote:
      "Proximity edges reflect geographic distance relationships, not verified utility or load-bearing links.",
  },
  {
    pageId: "damage-inspection",
    kicker: "05 · INSPECTION INTELLIGENCE",
    title: "Six-Strategy Triage & Deterministic Replay",
    summary:
      "Compare Random, Entropy, Spatial Degree, Combined, Unweighted VOI, and Spatially Weighted VOI strategies with configurable budgets, thresholds, and deterministic replay.",
    honestNote:
      "Replay steps strictly through the ranked order returned by /api/v1/inspection/rankings.",
  },
  {
    pageId: "simulation-laboratory",
    kicker: "06 · SIMULATION LABORATORY",
    title: "Scenario Specification & Archive Explorer",
    summary:
      "Configure reproducible scenario parameters for JSON export and explore archived disruption policy evaluations with confidence intervals.",
    honestNote:
      "Server-side job execution stays disabled under the GET-only proxy; zero fake progress bars are shown.",
  },
  {
    pageId: "model-intelligence",
    kicker: "07 · MODEL INTELLIGENCE",
    title: "MLP Baseline vs. Spatial GCN Diagnostics",
    summary:
      "Inspect Macro-F1, balanced accuracy, accuracy, class-wise precision/recall/F1, confusion matrices, and MLP/GCN disagreement flags.",
    honestNote:
      "Metrics reflect out-of-fold spatial cross-validation returned verbatim from the research backend.",
  },
  {
    pageId: "research-evidence",
    kicker: "08 · RESEARCH EVIDENCE",
    title: "Archival Methodology & Provenance Dossier",
    summary:
      "Scientific Light reading layout featuring sticky navigation, coordinate provenance, paired statistical comparisons, limitations, and Markdown report export.",
    honestNote:
      "Explicitly separates reference registry facts from live analytical outputs.",
  },
  {
    pageId: "control-centre",
    kicker: "09 · CONTROL CENTRE",
    title: "Live Proxy Diagnostics & Schema Validator",
    summary:
      "Probe all seven GET /api/v1/* endpoints, validate CSV/GeoJSON files locally in the browser, and export telemetry snapshots cleanly.",
    honestNote:
      "Security boundary preserves server.ts as a strict GET-only reverse proxy targeting FASTAPI_BACKEND_URL.",
  },
];

export interface PresentationModeProps {
  open: boolean;
  onClose: () => void;
  onOpenWorkspace: (page: PageId) => void;
}

export function PresentationMode({
  open,
  onClose,
  onOpenWorkspace,
}: PresentationModeProps) {
  const [index, setIndex] = useState(0);

  useEffect(() => {
    if (!open) return;
    function onKey(e: KeyboardEvent) {
      if (e.key === "Escape") onClose();
      if (e.key === "ArrowRight") setIndex((i) => Math.min(SLIDES.length - 1, i + 1));
      if (e.key === "ArrowLeft") setIndex((i) => Math.max(0, i - 1));
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  if (!open) return null;
  const slide = SLIDES[index];

  return (
    <div
      className="st-pres-backdrop"
      role="dialog"
      aria-modal="true"
      aria-label="SeismoTwin Presentation Walkthrough"
      onClick={onClose}
    >
      <div className="st-pres-card" onClick={(e) => e.stopPropagation()}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12 }}>
          <div className="st-meta-line">
            <span>PRESENTATION MODE</span>
            <span className="st-meta-sep">·</span>
            <span>
              SLIDE {index + 1} / {SLIDES.length}
            </span>
          </div>
          <button
            type="button"
            className="st-btn-ghost"
            style={{ minHeight: 32, padding: "0 10px" }}
            onClick={onClose}
            aria-label="Close presentation mode"
          >
            <X size={15} />
            <span>Close</span>
          </button>
        </div>

        <div className="st-pres-steps" role="tablist" aria-label="Walkthrough slides">
          {SLIDES.map((s, idx) => (
            <button
              key={s.pageId}
              type="button"
              role="tab"
              aria-selected={idx === index}
              aria-label={`Go to slide ${idx + 1}: ${s.title}`}
              className={`st-pres-step-dot ${idx === index ? "active" : ""}`}
              onClick={() => setIndex(idx)}
            />
          ))}
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
          <div className="st-module-kicker" style={{ marginBottom: 0 }}>
            {slide.kicker}
          </div>
          <h2 className="st-module-title" style={{ fontSize: "clamp(1.5rem, 2.8vw, 2.2rem)" }}>
            {slide.title}
          </h2>
          <p className="st-module-desc" style={{ fontSize: "1rem", maxWidth: "64ch" }}>
            {slide.summary}
          </p>
          <div className="st-card-subtle">
            <span className="st-context-label">Scientific Integrity Boundary</span>
            <p style={{ margin: 0, fontSize: "0.86rem", color: "var(--st-text-secondary)", lineHeight: 1.55 }}>
              {slide.honestNote}
            </p>
          </div>
        </div>

        <div className="st-pres-footer">
          <div style={{ display: "flex", gap: 8 }}>
            <button
              type="button"
              className="st-btn-ghost"
              disabled={index === 0}
              onClick={() => setIndex((i) => Math.max(0, i - 1))}
            >
              <ArrowLeft size={14} aria-hidden="true" />
              <span>Previous</span>
            </button>
            <button
              type="button"
              className="st-btn-ghost"
              disabled={index === SLIDES.length - 1}
              onClick={() => setIndex((i) => Math.min(SLIDES.length - 1, i + 1))}
            >
              <span>Next</span>
              <ArrowRight size={14} aria-hidden="true" />
            </button>
          </div>

          <button
            type="button"
            className="st-btn-primary"
            onClick={() => {
              onOpenWorkspace(slide.pageId);
              onClose();
            }}
          >
            <span>Open Workspace</span>
            <ExternalLink size={14} aria-hidden="true" />
          </button>
        </div>
      </div>
    </div>
  );
}

export default PresentationMode;
