import { useCallback, useMemo, useState } from "react";
import { BookOpen, Download, RefreshCw } from "lucide-react";
import { VERIFIED_REGIONS } from "../config/regions";
import {
  DashboardApiError,
  fetchEvidenceSummary,
  fetchStatisticalComparisons,
  formatCount,
  formatDecimal,
  formatPercent,
} from "../services/dashboardApi";
import type {
  DashboardData,
  EvidenceSummaryResponse,
  StatisticalComparisonRecord,
} from "../types/dashboard";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { EmptyState } from "../components/ui/EmptyState";
import { exportMarkdownReport } from "../utils/exports";

export interface ResearchEvidenceProps {
  data?: DashboardData | null;
  apiOnline?: boolean;
  apiStatusCode?: number | null;
  apiError?: string;
  onRetry?: () => void;
}

export function ResearchEvidence({
  data = null,
  apiOnline = false,
  apiStatusCode = null,
  apiError = "",
  onRetry,
}: ResearchEvidenceProps) {
  const regions = useMemo(() => Object.values(VERIFIED_REGIONS), []);
  const mlp = data?.overview?.model_metrics?.mlp;
  const gcn = data?.overview?.model_metrics?.gcn;
  const qualification = data?.overview?.research_qualification;

  const [comparisons, setComparisons] = useState<StatisticalComparisonRecord[]>([]);
  const [compLoading, setCompLoading] = useState(false);
  const [compError, setCompError] = useState<{ code: number | null; message: string } | null>(null);
  const [evidenceSummary, setEvidenceSummary] = useState<EvidenceSummaryResponse | null>(null);

  const handleLoadComparisons = useCallback(async () => {
    setCompLoading(true);
    setCompError(null);
    try {
      const [res, ev] = await Promise.all([
        fetchStatisticalComparisons(),
        fetchEvidenceSummary().catch(() => null),
      ]);
      setComparisons(res.items);
      if (ev) setEvidenceSummary(ev);
    } catch (err) {
      if (err instanceof DashboardApiError) {
        setCompError({ code: err.status, message: err.detail || err.message });
      } else {
        setCompError({
          code: null,
          message: err instanceof Error ? err.message : "Unable to load statistical comparisons.",
        });
      }
    } finally {
      setCompLoading(false);
    }
  }, []);

  return (
    <div className="st-module">
      <header className="st-module-header">
        <div>
          <div className="st-module-kicker">05 · SCIENTIFIC LIGHT DOSSIER · EVIDENCE &amp; PROVENANCE</div>
          <h1 className="st-module-title">Research &amp; Evidence</h1>
          <p className="st-module-desc">
            Structured documentation of SeismoTwin&apos;s verified coordinate
            registry, ML evaluation schema, paired statistical comparisons, and
            explicit interpretation boundaries.
          </p>
        </div>
        <div className="st-module-actions">
          <span className={`st-inline-status ${apiOnline ? "is-online" : "is-warn"}`}>
            {apiOnline ? "● Evidence API Connected" : "▲ Reference Registry Only"}
          </span>
          <button
            type="button"
            className="st-btn-ghost"
            onClick={() => {
              const lines = [
                "# SeismoTwin — Research & Evidence Summary",
                "",
                `Generated: ${new Date().toISOString()}`,
                `Backend Live: ${apiOnline ? "Yes" : "No (reference registry only)"}`,
                "",
                "## Verified Study Regions (EPSG:4326)",
                ...regions.map(
                  (r) =>
                    `- ${r.label}: ${r.centroidLat.toFixed(6)}°N, ${r.centroidLon.toFixed(6)}°E (configured features: ${r.geojsonFeatureCount})`,
                ),
                "",
                "## Model Evaluation Summary",
                `- MLP Macro-F1: ${formatPercent(mlp?.macro_f1)}`,
                `- GCN Macro-F1: ${formatPercent(gcn?.macro_f1)}`,
                "",
                "## Qualification",
                qualification ?? "Backend qualification statement unavailable while disconnected.",
              ];
              exportMarkdownReport("seismotwin_research_evidence.md", lines.join("\n"));
            }}
          >
            <Download size={14} aria-hidden="true" />
            <span>Export Report (.md)</span>
          </button>
        </div>
      </header>

      {apiError && (
        <ErrorBanner statusCode={apiStatusCode} message={apiError} onRetry={onRetry} />
      )}

      <div className="st-research-layout">
        <nav className="st-research-toc" aria-label="Dossier table of contents">
          <strong style={{ fontSize: "0.72rem", fontFamily: "var(--st-font-mono)", letterSpacing: "0.1em", color: "var(--st-text-muted)", marginBottom: 4 }}>
            CONTENTS
          </strong>
          <a href="#motivation">1. Motivation</a>
          <a href="#regions">2. Study Regions</a>
          <a href="#provenance">3. Data Provenance</a>
          <a href="#models">4. Model Comparison</a>
          <a href="#statistics">5. Statistical Tests</a>
          <a href="#limitations">6. Limitations</a>
        </nav>

        <article className="st-research-article">
          <section className="st-research-section" id="motivation">
            <h2>1. Research Motivation</h2>
            <p>
              Post-earthquake structural triage requires balancing limited
              engineering inspection capacity against spatial clustering and
              model uncertainty. SeismoTwin presents damage predictions
              alongside predictive entropy and model disagreement so uncertain
              buildings are surfaced rather than masked.
            </p>
          </section>

          <section className="st-research-section" id="regions">
            <h2>2. Verified Study Regions (EPSG:4326)</h2>
            <div className="st-table-wrap">
              <table className="st-table">
                <thead>
                  <tr>
                    <th>Region</th>
                    <th>Centroid Latitude</th>
                    <th>Centroid Longitude</th>
                    <th>Configured GeoJSON</th>
                    <th>Live API Count</th>
                  </tr>
                </thead>
                <tbody>
                  {regions.map((reg) => {
                    const live = data?.regions.regions.find(
                      (r) => r.region.toLowerCase() === reg.region,
                    );
                    return (
                      <tr key={reg.region}>
                        <td><strong>{reg.label}</strong></td>
                        <td><code>{reg.centroidLat.toFixed(6)}°N</code></td>
                        <td><code>{reg.centroidLon.toFixed(6)}°E</code></td>
                        <td>{formatCount(reg.geojsonFeatureCount)}</td>
                        <td>{formatCount(live?.building_count)}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </section>

          <section className="st-research-section" id="provenance">
            <h2>3. Data Provenance &amp; Read-Only Architecture</h2>
            <p>
              {qualification
                ? qualification
                : "Qualification statement is loaded verbatim from /api/v1/overview once the FastAPI research backend is connected."}
            </p>
            <p>
              This frontend connects solely through a GET-only Express reverse
              proxy targeting <code>FASTAPI_BACKEND_URL</code>. No synthetic
              model metrics, fabricated polygons, or mock inspection queues are
              embedded in the repository.
            </p>
          </section>

          <section className="st-research-section" id="models">
            <h2>4. Model Evaluation Summary</h2>
            <div className="st-table-wrap">
              <table className="st-table">
                <thead>
                  <tr>
                    <th>Model</th>
                    <th>Samples</th>
                    <th>Accuracy</th>
                    <th>Balanced Acc.</th>
                    <th>Macro-F1</th>
                  </tr>
                </thead>
                <tbody>
                  <tr>
                    <td><strong>MLP Baseline</strong></td>
                    <td>{formatCount(mlp?.sample_count)}</td>
                    <td>{formatPercent(mlp?.accuracy)}</td>
                    <td>{formatPercent(mlp?.balanced_accuracy)}</td>
                    <td>{formatPercent(mlp?.macro_f1)}</td>
                  </tr>
                  <tr>
                    <td><strong>Spatial GCN</strong></td>
                    <td>{formatCount(gcn?.sample_count)}</td>
                    <td>{formatPercent(gcn?.accuracy)}</td>
                    <td>{formatPercent(gcn?.balanced_accuracy)}</td>
                    <td>{formatPercent(gcn?.macro_f1)}</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </section>

          <section className="st-research-section" id="statistics">
            <div className="st-card-head">
              <h2>5. Paired Statistical Comparisons</h2>
              <button
                type="button"
                className="st-btn-ghost"
                disabled={compLoading}
                onClick={() => void handleLoadComparisons()}
              >
                <RefreshCw size={14} className={compLoading ? "spin" : ""} aria-hidden="true" />
                <span>{compLoading ? "Loading…" : "Load Comparisons"}</span>
              </button>
            </div>
            {compError && (
              <ErrorBanner
                statusCode={compError.code}
                message={compError.message}
                loading={compLoading}
                onRetry={() => void handleLoadComparisons()}
              />
            )}
            {evidenceSummary && (
              <div className="st-meta-line" style={{ marginBottom: 12 }}>
                <strong>Audit Verification:</strong>{" "}
                {evidenceSummary.audit_verification.checks_passed} passed /{" "}
                {evidenceSummary.audit_verification.checks_failed} failed
                <span className="st-meta-sep">·</span>
                <strong>Corrected Runs:</strong>{" "}
                {formatCount(evidenceSummary.audit_verification.total_corrected_runs)}
                <span className="st-meta-sep">·</span>
                <strong>Truncated:</strong>{" "}
                {evidenceSummary.audit_verification.horizon_truncated_runs}
                <span className="st-meta-sep">·</span>
                <strong>Loss Ablation Rows:</strong>{" "}
                {evidenceSummary.gcn_loss_ablation.length}
              </div>
            )}
            {comparisons.length === 0 ? (
              <EmptyState
                title="Statistical comparisons not loaded"
                description="Click Load Comparisons to query /api/v1/statistics/comparisons from the FastAPI research backend."
              />
            ) : (
              <div className="st-table-wrap">
                <table className="st-table">
                  <thead>
                    <tr>
                      <th>Comparison</th>
                      <th>Metric</th>
                      <th>Statistic</th>
                      <th>p-value</th>
                      <th>Effect Size</th>
                    </tr>
                  </thead>
                  <tbody>
                    {comparisons.map((row, idx) => (
                      <tr key={idx}>
                        <td>{String(row.comparison ?? `${row.model_a ?? "A"} vs ${row.model_b ?? "B"}`)}</td>
                        <td>{String(row.metric ?? "—")}</td>
                        <td>{formatDecimal(row.statistic, 4)}</td>
                        <td>{formatDecimal(row.adjusted_p_value ?? row.p_value, 4)}</td>
                        <td>{formatDecimal(row.effect_size, 4)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          <section className="st-research-section" id="limitations">
            <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
              <BookOpen size={18} aria-hidden="true" />
              <h2>6. Limitations &amp; Responsible Use</h2>
            </div>
            <ul style={{ paddingLeft: 20, display: "flex", flexDirection: "column", gap: 8 }}>
              <li>Outputs are statistical research estimates, not certified structural engineering inspections.</li>
              <li>High entropy or MLP/GCN disagreement indicates buildings that warrant prioritized human field assessment.</li>
              <li>Model evaluation metrics reflect specific study cohorts and may not generalize across regions or seismic regimes without recalibration.</li>
              <li>When the backend is unconfigured (HTTP 503), all analytical figures remain intentionally blank.</li>
            </ul>
          </section>
        </article>
      </div>
    </div>
  );
}
export default ResearchEvidence;
