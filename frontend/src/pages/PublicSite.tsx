import {
  ArrowRight,
  BookOpen,
  Compass,
  FlaskConical,
  Layers,
  ListChecks,
  Monitor,
  Moon,
  ShieldCheck,
  Sun,
} from "lucide-react";
import { PUBLIC_NAV } from "../config/navigation";
import type { PublicRouteId } from "../config/navigation";
import { VERIFIED_REGIONS } from "../config/regions";
import type { ThemePreference } from "../config/themeTokens";
import { formatCount } from "../services/dashboardApi";
import { SeismoTwinMark } from "../components/ui/SeismoTwinMark";
import { StatusPill } from "../components/ui/StatusPill";

interface PublicSiteProps {
  routeId: PublicRouteId;
  onNavigate: (path: string) => void;
  themePreference: ThemePreference;
  onChangeThemePreference: (pref: ThemePreference) => void;
  apiOnline: boolean;
  buildingCount: number | null;
}

/** Accurate relative EPSG:4326 geographic overview SVG (no Three.js weight on landing page) */
function StudyRegionsOverviewSvg({
  onSelectRegion,
}: {
  onSelectRegion: (region: string) => void;
}) {
  // Bounds around Antakya (36.207, 36.154), Jindires (36.395, 36.689), Nurdagi (37.181, 36.740)
  const minLon = 35.85;
  const maxLon = 37.1;
  const minLat = 35.95;
  const maxLat = 37.42;
  const W = 440;
  const H = 330;

  const project = (lat: number, lon: number) => ({
    x: ((lon - minLon) / (maxLon - minLon)) * (W - 60) + 30,
    y: H - (((lat - minLat) / (maxLat - minLat)) * (H - 56) + 28),
  });

  const regions = Object.values(VERIFIED_REGIONS);
  const pts = regions.map((r) => ({ ...r, ...project(r.centroidLat, r.centroidLon) }));

  return (
    <div className="sx-hero-map-card">
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 10 }}>
        <span style={{ fontSize: "0.78rem", fontWeight: 600, color: "var(--st-text-secondary)" }}>
          Study region locations (EPSG:4326)
        </span>
        <span className="sx-mono" style={{ fontSize: "0.72rem", color: "var(--st-text-muted)" }}>
          Southern Turkey / NW Syria
        </span>
      </div>
      <svg
        viewBox={`0 0 ${W} ${H}`}
        role="img"
        aria-label="Geographic overview map plotting Antakya, Jindires, and Nurdagi at their true EPSG:4326 relative coordinates"
        style={{ width: "100%", height: "auto", display: "block", borderRadius: 10, background: "var(--st-surface-recessed)", border: "1px solid var(--st-border-subtle)" }}
      >
        {/* Subtle graticule lines */}
        {[36.0, 36.25, 36.5, 36.75, 37.0].map((lon) => {
          const p = project(minLat, lon);
          return <line key={`lon-${lon}`} x1={p.x} y1={0} x2={p.x} y2={H} stroke="var(--st-border-subtle)" strokeWidth="1" />;
        })}
        {[36.2, 36.5, 36.8, 37.1].map((lat) => {
          const p = project(lat, minLon);
          return <line key={`lat-${lat}`} x1={0} y1={p.y} x2={W} y2={p.y} stroke="var(--st-border-subtle)" strokeWidth="1" />;
        })}

        {/* Subtle topographic contour motif */}
        <path
          d="M 40 280 C 120 220, 180 210, 260 155 C 320 115, 360 75, 420 55"
          fill="none"
          stroke="var(--st-accent-primary)"
          strokeOpacity="0.16"
          strokeWidth="1.5"
          strokeDasharray="4 4"
        />
        <path
          d="M 10 245 C 110 185, 195 170, 290 115 C 345 80, 385 50, 435 28"
          fill="none"
          stroke="var(--st-border-default)"
          strokeWidth="1"
        />
        <path
          d="M 75 315 C 155 255, 225 240, 315 185 C 365 150, 405 118, 435 95"
          fill="none"
          stroke="var(--st-border-default)"
          strokeWidth="1"
        />

        {/* Inter-region dashed reference vector */}
        <polyline
          points={pts.map((p) => `${p.x},${p.y}`).join(" ")}
          fill="none"
          stroke="var(--st-accent-primary)"
          strokeOpacity="0.28"
          strokeWidth="1.2"
          strokeDasharray="3 4"
        />

        {/* Real region centroid markers scaled softly by inventory */}
        {pts.map((r) => {
          const radius = r.region === "antakya" ? 24 : r.region === "jindires" ? 15 : 8;
          const labelOffsetX = r.region === "antakya" ? 30 : r.region === "jindires" ? 20 : -118;
          const labelOffsetY = r.region === "nurdagi" ? 4 : 4;
          return (
            <g
              key={r.region}
              style={{ cursor: "pointer" }}
              onClick={() => onSelectRegion(r.region)}
              role="button"
              tabIndex={0}
              aria-label={`Explore ${r.label} (${formatCount(r.geojsonFeatureCount)} buildings)`}
              onKeyDown={(e) => {
                if (e.key === "Enter" || e.key === " ") {
                  e.preventDefault();
                  onSelectRegion(r.region);
                }
              }}
            >
              <circle cx={r.x} cy={r.y} r={radius} fill="var(--st-accent-primary)" fillOpacity="0.14" stroke="var(--st-accent-primary)" strokeWidth="1.4" />
              <circle cx={r.x} cy={r.y} r={4.5} fill="var(--st-accent-primary)" />
              <text
                x={r.x + labelOffsetX}
                y={r.y + labelOffsetY - 6}
                fill="var(--st-text-primary)"
                fontSize="13"
                fontWeight="600"
                fontFamily="DM Sans, sans-serif"
              >
                {r.label}
              </text>
              <text
                x={r.x + labelOffsetX}
                y={r.y + labelOffsetY + 10}
                fill="var(--st-text-muted)"
                fontSize="10.5"
                fontFamily="DM Mono, monospace"
              >
                {formatCount(r.geojsonFeatureCount)} bldgs
              </text>
            </g>
          );
        })}
      </svg>
      <p style={{ margin: "10px 0 0", fontSize: "0.78rem", color: "var(--st-text-muted)" }}>
        Click a study region to open its footprints directly in Explore. Circle area is illustrative; exact counts come from the processed GeoJSON registry.
      </p>
    </div>
  );
}

export function PublicSite({
  routeId,
  onNavigate,
  themePreference,
  onChangeThemePreference,
  apiOnline,
  buildingCount,
}: PublicSiteProps) {
  const regions = Object.values(VERIFIED_REGIONS);
  const totalConfigured = regions.reduce((s, r) => s + r.geojsonFeatureCount, 0);

  return (
    <div className="sx-pub-page">
      <header className="sx-pub-header">
        <button
          type="button"
          className="sx-brand-link"
          onClick={() => onNavigate("/")}
        >
          <SeismoTwinMark size={22} />
          <span>SeismoTwin</span>
        </button>

        <nav className="sx-pub-nav" aria-label="Public site navigation">
          {PUBLIC_NAV.map((item) => (
            <button
              key={item.id}
              type="button"
              className={`sx-pub-nav-link ${routeId === item.id ? "is-active" : ""}`}
              onClick={() => onNavigate(item.path)}
            >
              {item.label}
            </button>
          ))}
        </nav>

        <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
          <div className="sx-theme-group sx-hide-sm" role="group" aria-label="Color theme">
            {(
              [
                { id: "light", label: "Light", icon: Sun },
                { id: "dark", label: "Dark", icon: Moon },
                { id: "system", label: "System", icon: Monitor },
              ] as const
            ).map(({ id, label, icon: Icon }) => (
              <button
                key={id}
                type="button"
                className={`sx-theme-btn ${themePreference === id ? "is-active" : ""}`}
                onClick={() => onChangeThemePreference(id)}
                aria-label={`${label} theme`}
                aria-pressed={themePreference === id}
              >
                <Icon size={14} />
              </button>
            ))}
          </div>
          <button
            type="button"
            className="sx-btn sx-btn-primary"
            onClick={() => onNavigate("/app/overview")}
          >
            <span>Open app</span>
            <ArrowRight size={15} aria-hidden="true" />
          </button>
        </div>
      </header>

      <main className="sx-pub-main">
        {routeId === "home" && (
          <>
            <section className="sx-hero">
              <div>
                <StatusPill
                  tone={apiOnline ? "ok" : "accent"}
                  label={
                    apiOnline && buildingCount
                      ? `Live API connected · ${formatCount(buildingCount)} buildings`
                      : `Research platform · ${formatCount(totalConfigured)} building records`
                  }
                />
                <h1 className="sx-hero-h1">
                  Transparent earthquake damage assessment &amp; inspection prioritisation
                </h1>
                <p className="sx-hero-lead">
                  SeismoTwin helps researchers, spatial analysts, and evaluators
                  explore post-earthquake building damage labels, compare
                  tabular (MLP) and spatial-graph (GCN) predictions, surface
                  model uncertainty, and evaluate inspection strategies across
                  Antakya, Jindires, and Nurdagi.
                </p>
                <div className="sx-hero-actions">
                  <button
                    type="button"
                    className="sx-btn sx-btn-primary"
                    onClick={() => onNavigate("/app/overview")}
                  >
                    <span>Open application</span>
                    <ArrowRight size={15} aria-hidden="true" />
                  </button>
                  <button
                    type="button"
                    className="sx-btn"
                    onClick={() => onNavigate("/app/explore")}
                  >
                    <Compass size={15} aria-hidden="true" />
                    <span>Explore study areas</span>
                  </button>
                  <button
                    type="button"
                    className="sx-btn sx-btn-ghost"
                    onClick={() => onNavigate("/methodology")}
                  >
                    Read methodology
                  </button>
                </div>
              </div>

              <StudyRegionsOverviewSvg
                onSelectRegion={(reg) => onNavigate(`/app/explore?region=${reg}`)}
              />
            </section>

            <section>
              <div style={{ marginBottom: 18 }}>
                <h2 className="sx-section-title">What SeismoTwin helps you do</h2>
                <p className="sx-section-sub">
                  Six focused workflows connected directly to the real Python research backend.
                </p>
              </div>
              <div className="sx-grid-3">
                {[
                  {
                    icon: Compass,
                    title: "Explore real footprints",
                    desc: "Browse Antakya, Jindires, and Nurdagi on an interactive MapLibre map with damage filters and direct building selection.",
                    path: "/app/explore",
                  },
                  {
                    icon: Layers,
                    title: "Assess uncertainty & context",
                    desc: "Inspect each building's record, compare MLP vs. GCN probabilities, check disagreement, and view its 50m proximity neighborhood.",
                    path: "/app/assess",
                  },
                  {
                    icon: ListChecks,
                    title: "Prioritise limited inspections",
                    desc: "Rank buildings across six strategies—from random baselines to spatially weighted value-of-information (VOI)—under budget limits.",
                    path: "/app/prioritise",
                  },
                  {
                    icon: FlaskConical,
                    title: "Run conditional simulations",
                    desc: "Submit real background Monte Carlo trials on the 50m spatial graph and compare against 79,920 archived runs.",
                    path: "/app/simulate",
                  },
                  {
                    icon: BookOpen,
                    title: "Verify statistical evidence",
                    desc: "Review out-of-fold spatial validation metrics, confusion matrices, loss ablations, and 720 paired max-T bootstrap tests.",
                    path: "/app/research",
                  },
                  {
                    icon: ShieldCheck,
                    title: "Keep scope honest",
                    desc: "Research outputs are never presented as certified structural engineering assessments or official emergency directives.",
                    path: "/methodology",
                  },
                ].map(({ icon: Icon, title, desc, path }) => (
                  <button
                    key={title}
                    type="button"
                    className="sx-action-card"
                    onClick={() => onNavigate(path)}
                  >
                    <div className="sx-action-card-top">
                      <Icon size={18} aria-hidden="true" />
                      <ArrowRight size={14} aria-hidden="true" />
                    </div>
                    <h3>{title}</h3>
                    <p>{desc}</p>
                  </button>
                ))}
              </div>
            </section>

            <section className="sx-card">
              <div className="sx-card-head">
                <div>
                  <h2 className="sx-card-title">Three study regions covered</h2>
                  <p className="sx-card-desc">
                    Building footprints use EPSG:4326 for geographic display and EPSG:32637 for metric 50m proximity graph construction.
                  </p>
                </div>
              </div>
              <div className="sx-grid-3">
                {regions.map((r) => (
                  <div key={r.region} className="sx-kv-item" style={{ padding: 14 }}>
                    <span style={{ fontWeight: 600, color: "var(--st-text-primary)", fontSize: "0.94rem" }}>
                      {r.label}
                    </span>
                    <strong style={{ fontSize: "1.35rem", marginTop: 4 }}>
                      {formatCount(r.geojsonFeatureCount)}
                    </strong>
                    <span style={{ marginTop: 4 }}>
                      {r.centroidLat.toFixed(4)}°N, {r.centroidLon.toFixed(4)}°E
                    </span>
                    <button
                      type="button"
                      className="sx-link-btn"
                      style={{ marginTop: 10, fontSize: "0.82rem" }}
                      onClick={() => onNavigate(`/app/explore?region=${r.region}`)}
                    >
                      Open in Explore →
                    </button>
                  </div>
                ))}
              </div>
            </section>
          </>
        )}

        {routeId === "methodology" && (
          <article className="sx-prose">
            <h1 className="sx-page-title">Methodology &amp; scientific boundaries</h1>
            <p style={{ marginTop: 12 }}>
              SeismoTwin evaluates how spatial context, prediction uncertainty, and
              value-of-information (VOI) scoring affect post-earthquake inspection
              prioritisation. Every metric in the application comes directly from
              out-of-fold experiments executed by the Python pipeline.
            </p>
            <h2>1. Features &amp; coordinate reference systems</h2>
            <p>
              Both the tabular baseline (<code>SpatialMLP</code>) and graph model
              (<code>SeismoGCN</code>) use five raw hazard/site features:
              <code>dem_raw</code>, <code>epicenter_raw</code>, <code>fault_raw</code>,{" "}
              <code>lithology_raw</code>, and <code>pgv_raw</code>. Geographic outputs
              use <strong>EPSG:4326</strong>; metric 50m proximity graphs are built in{" "}
              <strong>EPSG:32637</strong> (30,122 nodes, 351,434 undirected edges,
              87 isolated buildings).
            </p>
            <h2>2. Spatial validation &amp; uncertainty</h2>
            <p>
              Models are trained and evaluated across 5 spatially blocked folds per
              region (90 saved PyTorch checkpoints including loss-weighting ablations).
              Normalized predictive entropy and MLP/GCN disagreement highlight
              buildings where models are uncertain rather than masking disagreement.
            </p>
            <h2>3. Scope &amp; honest limitations</h2>
            <ul>
              <li>Not an official emergency response or structural engineering certification tool.</li>
              <li>Damage labels (<code>damage_lev</code> 1–4) carry unresolved independent ground-truth provenance.</li>
              <li>50m graph edges represent Euclidean centroid proximity—not verified roads, utilities, or physical lifelines.</li>
              <li>Simulation results are conditional on assumed transmission and containment parameters.</li>
            </ul>
            <button
              type="button"
              className="sx-btn sx-btn-primary"
              style={{ marginTop: 12 }}
              onClick={() => onNavigate("/app/research")}
            >
              <span>Inspect full evidence inside the app</span>
              <ArrowRight size={15} />
            </button>
          </article>
        )}

        {routeId === "study-regions" && (
          <div className="sx-stack">
            <div style={{ maxWidth: "68ch" }}>
              <h1 className="sx-page-title">Study regions</h1>
              <p className="sx-page-desc">
                The integrated dataset covers 30,122 buildings across three heavily
                affected municipalities with markedly different inventory sizes and
                spatial density.
              </p>
            </div>
            <div className="sx-grid-3">
              {regions.map((r) => (
                <div key={r.region} className="sx-card sx-stack" style={{ gap: 10 }}>
                  <h2 className="sx-card-title">{r.label}</h2>
                  <div className="sx-kpi-value">{formatCount(r.geojsonFeatureCount)}</div>
                  <p className="sx-card-desc">
                    Centroid: <span className="sx-mono">{r.centroidLat.toFixed(6)}°N, {r.centroidLon.toFixed(6)}°E</span>
                  </p>
                  <button
                    type="button"
                    className="sx-btn"
                    onClick={() => onNavigate(`/app/explore?region=${r.region}`)}
                  >
                    Explore {r.label} footprints
                  </button>
                </div>
              ))}
            </div>
          </div>
        )}

        {routeId === "capabilities" && (
          <div className="sx-stack">
            <div style={{ maxWidth: "68ch" }}>
              <h1 className="sx-page-title">Platform capabilities</h1>
              <p className="sx-page-desc">
                Every workflow pairs plain-language interpretation with expandable
                technical depth so both first-time evaluators and academic reviewers
                can use the same product cleanly.
              </p>
            </div>
            <div className="sx-table-wrap">
              <table className="sx-table">
                <thead>
                  <tr>
                    <th>Workflow</th>
                    <th>What it answers</th>
                    <th>Real backend connection</th>
                  </tr>
                </thead>
                <tbody>
                  <tr>
                    <td><strong>Overview</strong></td>
                    <td>What data is available and where should I start?</td>
                    <td><code>/api/v1/health</code>, <code>/overview</code>, <code>/regions</code></td>
                  </tr>
                  <tr>
                    <td><strong>Explore</strong></td>
                    <td>Where are the buildings and how are damage levels distributed geographically?</td>
                    <td><code>/regions/&#123;region&#125;/geojson</code>, <code>/buildings/viewport</code></td>
                  </tr>
                  <tr>
                    <td><strong>Assess</strong></td>
                    <td>What do the models predict for a building, how uncertain are they, and who are its neighbors?</td>
                    <td><code>/buildings</code>, <code>/buildings/&#123;id&#125;</code>, <code>/graph/summary</code>, <code>/graph/building/&#123;id&#125;/neighbors</code></td>
                  </tr>
                  <tr>
                    <td><strong>Prioritise</strong></td>
                    <td>Which buildings should limited inspection teams check first under each strategy?</td>
                    <td><code>/inspection/rankings</code></td>
                  </tr>
                  <tr>
                    <td><strong>Simulate</strong></td>
                    <td>How do inspection policies perform under hypothetical spatial disruption scenarios?</td>
                    <td><code>/simulations/*</code>, <code>POST /jobs/simulations</code>, <code>/jobs/&#123;id&#125;/cancel</code></td>
                  </tr>
                  <tr>
                    <td><strong>Research</strong></td>
                    <td>How strong is the model and statistical evidence, and what are the limitations?</td>
                    <td><code>/models/registry</code>, <code>POST /models/predict</code>, <code>/statistics/comparisons</code>, <code>/evidence/summary</code></td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        )}
      </main>

      <footer className="sx-pub-footer">
        <span>SeismoTwin — Research platform for earthquake damage &amp; inspection prioritisation.</span>
        <span>Not an official emergency response or structural certification system.</span>
      </footer>
    </div>
  );
}
