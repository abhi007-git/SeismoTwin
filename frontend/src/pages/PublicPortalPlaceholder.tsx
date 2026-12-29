import { lazy, Suspense, useState } from "react";
import {
  Activity,
  ArrowRight,
  BookOpen,
  BrainCircuit,
  Building2,
  ClipboardCheck,
  Compass,
  FlaskConical,
  Layers,
  MapPin,
  SlidersHorizontal,
  Target,
  Waypoints,
} from "lucide-react";
import { useReducedMotion } from "motion/react";
import { VERIFIED_REGIONS } from "../config/regions";
import { formatCount } from "../services/dashboardApi";
import type { PublicRouteId } from "../types/dashboard";

const EarthGlobe3D = lazy(() => import("../components/three/EarthGlobe3D"));

export interface PublicPortalPlaceholderProps {
  routeId: PublicRouteId;
  onNavigatePath: (path: string) => void;
  apiOnline?: boolean;
  apiStatusCode?: number | null;
  buildingCount?: number | null;
}

const PORTAL_LINKS: { id: PublicRouteId; label: string; path: string }[] = [
  { id: "portal-home", label: "Overview", path: "/" },
  { id: "methodology", label: "Methodology", path: "/methodology" },
  { id: "study-regions", label: "Study Regions", path: "/study-regions" },
  { id: "capabilities", label: "Capabilities", path: "/capabilities" },
];

export function PublicPortalPlaceholder({
  routeId,
  onNavigatePath,
  apiOnline = false,
  apiStatusCode = null,
  buildingCount = null,
}: PublicPortalPlaceholderProps) {
  const shouldReduceMotion = useReducedMotion();
  const [selectedRegion, setSelectedRegion] = useState<
    "overview" | "antakya" | "jindires" | "nurdagi"
  >("overview");

  const regionEntries = Object.values(VERIFIED_REGIONS);
  const configuredTotal = regionEntries.reduce(
    (sum, r) => sum + r.geojsonFeatureCount,
    0,
  );

  const workspaces = [
    {
      icon: Activity,
      color: "#22d3ee",
      title: "Observatory",
      desc: "Draggable, snap-to-corner command panels for regional inventory, damage class distribution, and validation telemetry.",
      path: "/app/overview",
      cta: "Open Observatory",
    },
    {
      icon: Layers,
      color: "#2dd4bf",
      title: "Earth Explorer",
      desc: "Interactive MapLibre GL map anchored on verified EPSG:4326 centroids with on-demand GeoJSON footprint loading.",
      path: "/app/spatial-explorer",
      cta: "Open Map",
    },
    {
      icon: Building2,
      color: "#38bdf8",
      title: "Building Intelligence",
      desc: "Composite Three.js 3D structural twin with Class 1–4 states, wireframe toggle, and illustrative damage progression.",
      path: "/app/buildings",
      cta: "Launch 3D Twin",
    },
    {
      icon: Waypoints,
      color: "#2dd4bf",
      title: "Spatial Network",
      desc: "Graph topology diagnostics, spatial-degree histogram, isolated buildings, and ego-network canvas view.",
      path: "/app/spatial-network",
      cta: "Inspect Graph",
    },
    {
      icon: ClipboardCheck,
      color: "#f59e0b",
      title: "Inspection Intelligence",
      desc: "Six prioritization strategies, budget & entropy filters, deterministic replay, and CSV/JSON exports.",
      path: "/app/damage-inspection?tab=inspection",
      cta: "Open Triage",
    },
    {
      icon: FlaskConical,
      color: "#f59e0b",
      title: "Simulation Laboratory",
      desc: "Scenario specification workbench and read-only explorer for archived disruption policy evaluations.",
      path: "/app/simulation-laboratory",
      cta: "Explore Lab",
    },
    {
      icon: BrainCircuit,
      color: "#818cf8",
      title: "Model Intelligence",
      desc: "MLP vs. GCN out-of-fold validation scores, class-wise precision/recall/F1, confusion matrices, and disagreement.",
      path: "/app/model-intelligence",
      cta: "Inspect Models",
    },
    {
      icon: BookOpen,
      color: "#38bdf8",
      title: "Research Evidence",
      desc: "Archival light-theme dossier documenting provenance, methodology, statistical comparisons, and limitations.",
      path: "/app/research-evidence",
      cta: "Read Dossier",
    },
    {
      icon: SlidersHorizontal,
      color: "#22d3ee",
      title: "Control Centre",
      desc: "Multi-endpoint GET proxy diagnostics, client-side CSV/GeoJSON schema validation, and snapshot exports.",
      path: "/app/control-centre",
      cta: "Open Diagnostics",
    },
  ];

  return (
    <div className="st-portal">
      <header className="st-portal-nav">
        <button
          type="button"
          className="st-portal-brand"
          onClick={() => onNavigatePath("/")}
        >
          <span
            style={{
              width: 34,
              height: 34,
              borderRadius: 9,
              display: "grid",
              placeItems: "center",
              background: "rgba(34, 211, 238, 0.12)",
              border: "1px solid rgba(34, 211, 238, 0.35)",
              color: "#22d3ee",
            }}
            aria-hidden="true"
          >
            <Activity size={18} />
          </span>
          <span className="st-portal-brand-text">
            <strong>SeismoTwin</strong>
            <small>SCIENTIFIC OBSERVATORY</small>
          </span>
        </button>

        <nav className="st-portal-links" aria-label="Portal navigation">
          {PORTAL_LINKS.map((link) => (
            <button
              key={link.id}
              type="button"
              className={`st-portal-link ${routeId === link.id ? "active" : ""}`}
              aria-current={routeId === link.id ? "page" : undefined}
              onClick={() => onNavigatePath(link.path)}
            >
              {link.label}
            </button>
          ))}
        </nav>

        <div style={{ display: "flex", alignItems: "center", gap: 14 }}>
          <span
            className={`st-inline-status ${apiOnline ? "is-online" : "is-warn"}`}
            style={{ color: apiOnline ? "#2dd4bf" : "#f59e0b" }}
          >
            {apiOnline
              ? "● API Online"
              : apiStatusCode === 503
                ? "▲ API Unconfigured"
                : "▲ API Offline"}
          </span>
          <button
            type="button"
            className="st-btn-primary"
            onClick={() => onNavigatePath("/app/overview")}
          >
            <span>Open Observatory</span>
            <ArrowRight size={15} aria-hidden="true" />
          </button>
        </div>
      </header>

      <main className="st-portal-main">
        {routeId === "portal-home" && (
          <>
            <section className="st-hero-grid" aria-label="SeismoTwin hero">
              <div>
                <div className="st-meta-line" style={{ color: "#22d3ee", marginBottom: 8 }}>
                  <span>SPATIAL GRAPH ML</span>
                  <span className="st-meta-sep">·</span>
                  <span>UNCERTAINTY &amp; TRIAGE</span>
                  <span className="st-meta-sep">·</span>
                  <span>NINE WORKSPACES</span>
                </div>
                <h1 className="st-hero-title">
                  Planetary Seismic Risk Intelligence, Grounded in Evidence.
                </h1>
                <p className="st-hero-lead">
                  Explore building damage classification, predictive entropy,
                  spatial graph topology, inspection prioritization, and
                  interactive 3D structural inspection across Antakya, Jindires,
                  and Nurdagi. All analytical metrics stream strictly from the
                  live FastAPI backend—never fabricated.
                </p>

                <div style={{ display: "flex", flexWrap: "wrap", gap: 12, marginBottom: 28 }}>
                  <button
                    type="button"
                    className="st-btn-primary"
                    onClick={() => onNavigatePath("/app/overview")}
                  >
                    <span>Launch Observatory</span>
                    <ArrowRight size={15} aria-hidden="true" />
                  </button>
                  <button
                    type="button"
                    className="st-btn-ghost"
                    style={{ color: "#eef4fb", borderColor: "rgba(148,163,184,0.34)" }}
                    onClick={() => onNavigatePath("/app/buildings")}
                  >
                    <Building2 size={15} aria-hidden="true" />
                    <span>Open 3D Building Twin</span>
                  </button>
                </div>

                <div className="st-portal-metrics">
                  <div className="st-portal-metric">
                    <span>Study Regions</span>
                    <strong>{regionEntries.length}</strong>
                    <small>EPSG:4326 reference registry</small>
                  </div>
                  <div className="st-portal-metric">
                    <span>Configured GeoJSON</span>
                    <strong>{formatCount(configuredTotal)}</strong>
                    <small>Reference feature count</small>
                  </div>
                  <div className="st-portal-metric">
                    <span>Live API Records</span>
                    <strong style={{ color: apiOnline ? "#2dd4bf" : "#f59e0b" }}>
                      {buildingCount !== null ? formatCount(buildingCount) : "—"}
                    </strong>
                    <small>{apiOnline ? "Synced from backend" : "Requires backend URL"}</small>
                  </div>
                </div>
              </div>

              <Suspense
                fallback={
                  <div className="st-globe-frame">
                    <div className="st-globe-fallback">Loading 3D Earth Intelligence Globe…</div>
                  </div>
                }
              >
                <EarthGlobe3D
                  selectedRegion={selectedRegion}
                  onSelectRegion={setSelectedRegion}
                  reducedMotion={Boolean(shouldReduceMotion)}
                />
              </Suspense>
            </section>

            <section aria-label="Observatory workspaces">
              <div className="st-meta-line" style={{ color: "#22d3ee", marginBottom: 6 }}>
                <span>INTEGRATED ARCHITECTURE</span>
                <span className="st-meta-sep">·</span>
                <span>CROSS-WORKSPACE CONTEXT</span>
              </div>
              <h2 className="st-module-title" style={{ color: "#f8fafc", marginBottom: 20 }}>
                Nine Connected Research Workspaces
              </h2>
              <div className="st-grid-3">
                {workspaces.map((ws) => {
                  const Icon = ws.icon;
                  return (
                    <article className="st-portal-card" key={ws.path}>
                      <Icon size={19} color={ws.color} aria-hidden="true" />
                      <h3>{ws.title}</h3>
                      <p>{ws.desc}</p>
                      <button
                        type="button"
                        className="st-btn-ghost"
                        style={{
                          alignSelf: "flex-start",
                          marginTop: "auto",
                          color: "#eef4fb",
                          borderColor: "rgba(148,163,184,0.28)",
                        }}
                        onClick={() => onNavigatePath(ws.path)}
                      >
                        {ws.cta}
                      </button>
                    </article>
                  );
                })}
              </div>
            </section>
          </>
        )}

        {routeId === "methodology" && (
          <section style={{ display: "flex", flexDirection: "column", gap: 20 }}>
            <div className="st-module-kicker">PUBLIC DOSSIER · METHODOLOGY</div>
            <h1 className="st-hero-title" style={{ fontSize: "clamp(1.9rem, 3.2vw, 2.7rem)" }}>
              Spatially Blocked Graph Learning &amp; Uncertainty Triage
            </h1>
            <div className="st-grid-2">
              <div className="st-portal-card">
                <h3>1. Tabular vs. Spatial-Graph Baselines</h3>
                <p>
                  The research backend reports paired out-of-fold evaluations
                  for a non-spatial MLP baseline and a spatial Graph
                  Convolutional Network (GCN) operating over numeric{" "}
                  <code>damage_lev</code> classes.
                </p>
              </div>
              <div className="st-portal-card">
                <h3>2. Predictive Entropy &amp; Disagreement</h3>
                <p>
                  Rather than hiding low-confidence predictions, SeismoTwin
                  tracks mean normalized entropy and MLP/GCN disagreement counts
                  to flag uncertain structures for human field review.
                </p>
              </div>
              <div className="st-portal-card">
                <h3>3. Six Prioritization Policies</h3>
                <p>
                  The Inspection Intelligence workspace supports Random,
                  Highest Uncertainty, Spatial Degree, Uncertainty × Connectivity,
                  Unweighted VOI, and Spatially Weighted VOI under configurable
                  budgets and thresholds.
                </p>
              </div>
              <div className="st-portal-card">
                <h3>4. Read-Only Scientific Proxy</h3>
                <p>
                  The Express host exposes only GET requests to{" "}
                  <code>/api/v1/*</code>, forwarding to{" "}
                  <code>FASTAPI_BACKEND_URL</code> with path validation,
                  redirect blocking, and strict timeouts.
                </p>
              </div>
            </div>
          </section>
        )}

        {routeId === "study-regions" && (
          <section style={{ display: "flex", flexDirection: "column", gap: 20 }}>
            <div className="st-module-kicker">EPSG:4326 REFERENCE REGIONS</div>
            <h1 className="st-hero-title" style={{ fontSize: "clamp(1.9rem, 3.2vw, 2.7rem)" }}>
              Verified Study Regions
            </h1>
            <p className="st-hero-lead">
              The coordinates and configured GeoJSON feature counts below come
              directly from the repository&apos;s verified region registry. Live
              damage distributions require the FastAPI backend.
            </p>
            <div className="st-grid-3">
              {regionEntries.map((reg) => (
                <article className="st-portal-card" key={reg.region}>
                  <div style={{ display: "flex", alignItems: "center", gap: 8, color: "#22d3ee" }}>
                    <MapPin size={18} aria-hidden="true" />
                    <h3>{reg.label}</h3>
                  </div>
                  <p>
                    Centroid:{" "}
                    <code>
                      {reg.centroidLat.toFixed(6)}°N, {reg.centroidLon.toFixed(6)}°E
                    </code>
                  </p>
                  <p>
                    Configured GeoJSON features:{" "}
                    <strong style={{ color: "#f8fafc" }}>
                      {formatCount(reg.geojsonFeatureCount)}
                    </strong>
                  </p>
                  <button
                    type="button"
                    className="st-btn-ghost"
                    style={{
                      alignSelf: "flex-start",
                      marginTop: 6,
                      color: "#eef4fb",
                      borderColor: "rgba(148,163,184,0.28)",
                    }}
                    onClick={() => onNavigatePath("/app/spatial-explorer")}
                  >
                    Fly to {reg.label}
                  </button>
                </article>
              ))}
            </div>
          </section>
        )}

        {routeId === "capabilities" && (
          <section style={{ display: "flex", flexDirection: "column", gap: 20 }}>
            <div className="st-module-kicker">PLATFORM CAPABILITIES</div>
            <h1 className="st-hero-title" style={{ fontSize: "clamp(1.9rem, 3.2vw, 2.7rem)" }}>
              Interactive Engineering &amp; Research Features
            </h1>
            <div className="st-grid-2">
              <div className="st-portal-card">
                <Target size={18} color="#22d3ee" aria-hidden="true" />
                <h3>Floating Command Panels &amp; Shared Context</h3>
                <p>
                  Drag, snap to four corners, minimize, restore, and propagate
                  selected region and building state seamlessly across all nine
                  workspaces.
                </p>
              </div>
              <div className="st-portal-card">
                <Compass size={18} color="#2dd4bf" aria-hidden="true" />
                <h3>Keyboard-First Navigation &amp; Presentation Mode</h3>
                <p>
                  Use keys 1–9 to switch workspaces, Ctrl/Cmd+K for quick jump,
                  and launch the guided 9-slide Presentation Mode from the dock.
                </p>
              </div>
            </div>
          </section>
        )}
      </main>

      <footer className="st-portal-footer">
        <span>SeismoTwin Scientific Observatory · Remastered Platform</span>
        <span>All analytical metrics require a live FastAPI backend at FASTAPI_BACKEND_URL</span>
      </footer>
    </div>
  );
}
