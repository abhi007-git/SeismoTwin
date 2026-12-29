import { useCallback, useEffect, useMemo, useState } from "react";
import type { EChartsOption } from "echarts";
import { Download, FlaskConical, Play, RefreshCw, ShieldAlert, Square } from "lucide-react";
import {
  cancelSimulationJob,
  createSimulationJob,
  DashboardApiError,
  fetchSimulationJob,
  fetchSimulationsBestPolicy,
  fetchSimulationsOverall,
  fetchSimulationsScenarios,
  formatCount,
  formatDecimal,
  formatPercent,
  normalizeInspectionStrategy,
} from "../services/dashboardApi";
import type {
  DashboardData,
  SimulationArchiveResponse,
  SimulationJobRecord,
  SimulationSummaryRecord,
  ThemeMode,
} from "../types/dashboard";
import { EChartSurface } from "../components/ui/EChartSurface";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { EmptyState } from "../components/ui/EmptyState";
import { exportCsvRows, exportJsonFile } from "../utils/exports";

export interface SimulationLaboratoryProps {
  theme?: ThemeMode;
  data?: DashboardData | null;
  apiOnline?: boolean;
  apiStatusCode?: number | null;
  apiError?: string;
  onRetry?: () => void;
}

const JOB_STATES = [
  { id: "queued", label: "Queued", note: "Awaiting writable worker" },
  { id: "running", label: "Running", note: "External FastAPI job" },
  { id: "completed", label: "Completed", note: "Persisted archive row" },
  { id: "failed", label: "Failed", note: "Diagnostic error returned" },
  { id: "cancelled", label: "Cancelled", note: "Stopped by operator" },
] as const;

export function SimulationLaboratory({
  theme = "dark",
  data = null,
  apiOnline = false,
  apiStatusCode = null,
  apiError = "",
  onRetry,
}: SimulationLaboratoryProps) {
  const isDark = theme === "dark";
  const [scenarioFilter, setScenarioFilter] = useState("");
  const [configStrategy, setConfigStrategy] = useState("voi_spatial");
  const [configBudget, setConfigBudget] = useState(100);
  const [configContainment, setConfigContainment] = useState(0.5);
  const [configUnitCost, setConfigUnitCost] = useState(1.0);

  const [overall, setOverall] = useState<SimulationArchiveResponse | null>(null);
  const [bestPolicy, setBestPolicy] = useState<SimulationArchiveResponse | null>(null);
  const [scenarios, setScenarios] = useState<SimulationArchiveResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [simError, setSimError] = useState<{ code: number | null; message: string } | null>(null);
  const [activeJob, setActiveJob] = useState<SimulationJobRecord | null>(null);
  const [jobSubmitting, setJobSubmitting] = useState(false);
  const [jobError, setJobError] = useState<{ code: number | null; message: string } | null>(null);

  useEffect(() => {
    if (!activeJob || (activeJob.status !== "queued" && activeJob.status !== "running")) {
      return;
    }
    const timer = setInterval(() => {
      void fetchSimulationJob(activeJob.job_id)
        .then((updated) => setActiveJob(updated))
        .catch(() => {
          // Keep last known job state on transient poll error
        });
    }, 1000);
    return () => clearInterval(timer);
  }, [activeJob]);

  const handleRunSimulationJob = useCallback(async () => {
    setJobSubmitting(true);
    setJobError(null);
    try {
      const budgetFraction = Math.min(Math.max(configBudget / 10000, 0.01), 0.15);
      const job = await createSimulationJob({
        strategy: normalizeInspectionStrategy(configStrategy) ?? "voi_spatial_weighted",
        allocation: "global",
        budget_fraction: budgetFraction,
        reliability: 75,
        containment_success_probability: configContainment,
        infectious_duration: 2,
        runs: 5,
      });
      setActiveJob(job);
    } catch (err) {
      if (err instanceof DashboardApiError) {
        setJobError({ code: err.status, message: err.detail || err.message });
      } else {
        setJobError({
          code: null,
          message: err instanceof Error ? err.message : "Failed to submit simulation job.",
        });
      }
    } finally {
      setJobSubmitting(false);
    }
  }, [configStrategy, configBudget, configContainment]);

  const handleCancelJob = useCallback(async () => {
    if (!activeJob) return;
    try {
      const updated = await cancelSimulationJob(activeJob.job_id);
      setActiveJob(updated);
    } catch (err) {
      if (err instanceof DashboardApiError) {
        setJobError({ code: err.status, message: err.detail || err.message });
      }
    }
  }, [activeJob]);

  const registeredDatasets = Object.entries(data?.health?.simulation_datasets ?? {});

  const handleLoadArchive = useCallback(async () => {
    setLoading(true);
    setSimError(null);
    try {
      const [ov, bp, sc] = await Promise.all([
        fetchSimulationsOverall(),
        fetchSimulationsBestPolicy(),
        fetchSimulationsScenarios({ scenario: scenarioFilter || undefined }),
      ]);
      setOverall(ov);
      setBestPolicy(bp);
      setScenarios(sc);
    } catch (err) {
      if (err instanceof DashboardApiError) {
        setSimError({ code: err.status, message: err.detail || err.message });
      } else {
        setSimError({
          code: null,
          message: err instanceof Error ? err.message : "Failed to load simulation archives.",
        });
      }
    } finally {
      setLoading(false);
    }
  }, [scenarioFilter]);

  const activeRows: SimulationSummaryRecord[] = useMemo(() => {
    if (scenarios?.items?.length) return scenarios.items;
    if (overall?.items?.length) return overall.items;
    return bestPolicy?.items ?? [];
  }, [overall, bestPolicy, scenarios]);

  const chartOption = useMemo<EChartsOption>(() => {
    const items = (overall?.items ?? []).slice(0, 12);
    return {
      tooltip: { trigger: "axis" },
      grid: { left: 52, right: 20, top: 24, bottom: 52 },
      xAxis: {
        type: "category",
        data: items.map((i, idx) => String(i.policy ?? i.strategy ?? `P${idx + 1}`)),
        axisLabel: { color: isDark ? "#9bb0ca" : "#475569", rotate: 24, fontSize: 10 },
      },
      yAxis: {
        type: "value",
        axisLabel: { color: isDark ? "#9bb0ca" : "#475569" },
        splitLine: { lineStyle: { color: isDark ? "rgba(148,163,184,0.12)" : "#e2e8f0" } },
      },
      series: [
        {
          name: "Mean Score / Loss",
          type: "bar",
          data: items.map((i) => Number((i.mean_score ?? i.mean_loss ?? 0).toFixed(4))),
          itemStyle: { color: isDark ? "#22d3ee" : "#0891b2", borderRadius: [4, 4, 0, 0] },
        },
      ],
    };
  }, [overall, isDark]);

  return (
    <div className="st-module">
      <header className="st-module-header">
        <div>
          <div className="st-meta-line">
            <span>WORKSPACE 06</span>
            <span className="st-meta-sep">·</span>
            <span>SCENARIO ARCHIVE &amp; WORKFLOW</span>
            <span className="st-meta-sep">·</span>
            <span>/API/V1/SIMULATIONS/*</span>
          </div>
          <h1 className="st-module-title">Simulation Laboratory</h1>
          <p className="st-module-desc">
            Inspect archived disruption policies, best-policy selections, and
            scenario confidence intervals. New simulation job execution requires
            a writable backend endpoint; no fake progress or fabricated outputs
            are generated client-side.
          </p>
        </div>

        <div className="st-module-actions">
          <span className={`st-inline-status ${apiOnline ? "is-online" : "is-warn"}`}>
            {apiOnline ? "● Archive Connected" : "▲ Read-Only · Offline"}
          </span>
          <button
            type="button"
            className="st-btn-ghost"
            disabled={activeRows.length === 0}
            onClick={() =>
              exportCsvRows(
                "seismotwin_simulation_archive.csv",
                activeRows as Array<Record<string, unknown>>,
              )
            }
          >
            <Download size={14} aria-hidden="true" />
            <span>CSV</span>
          </button>
          <button
            type="button"
            className="st-btn-primary"
            disabled={loading}
            onClick={() => void handleLoadArchive()}
          >
            <RefreshCw size={14} className={loading ? "spin" : ""} aria-hidden="true" />
            <span>{loading ? "Loading…" : "Load Archive Data"}</span>
          </button>
        </div>
      </header>

      <div className="st-disclaimer">
        <ShieldAlert size={16} aria-hidden="true" />
        <span>
          Archive tables stream from <code>/api/v1/simulations/*</code>. Live
          background jobs execute on the connected FastAPI backend via{" "}
          <code>POST /api/v1/jobs/simulations</code> (allowlisted in{" "}
          <code>server.ts</code>) using the real 50m CSR spatial graph—never
          simulated client-side.
        </span>
      </div>

      {apiError && (
        <ErrorBanner statusCode={apiStatusCode} message={apiError} onRetry={onRetry} />
      )}
      {simError && (
        <ErrorBanner
          statusCode={simError.code}
          message={simError.message}
          loading={loading}
          onRetry={() => void handleLoadArchive()}
        />
      )}

      <div className="st-card">
        <div className="st-card-head">
          <div>
            <h2 className="st-card-title">Scenario Configuration Spec</h2>
            <p className="st-card-sub">
              Define parameters for export or backend submission (no client-side mock execution)
            </p>
          </div>
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            <button
              type="button"
              className="st-btn-primary"
              disabled={jobSubmitting || !apiOnline || activeJob?.status === "running"}
              onClick={() => void handleRunSimulationJob()}
            >
              <Play size={14} aria-hidden="true" />
              <span>{jobSubmitting ? "Submitting…" : "Run Backend Job (5 trials)"}</span>
            </button>
            {activeJob && (activeJob.status === "queued" || activeJob.status === "running") && (
              <button
                type="button"
                className="st-btn-ghost"
                onClick={() => void handleCancelJob()}
              >
                <Square size={14} aria-hidden="true" />
                <span>Cancel Job</span>
              </button>
            )}
            <button
              type="button"
              className="st-btn-ghost"
              onClick={() =>
                exportJsonFile("simulation_scenario_spec.json", {
                  strategy: configStrategy,
                  budget: configBudget,
                  containment_effectiveness: configContainment,
                  unit_inspection_cost: configUnitCost,
                  status: activeJob ? activeJob.status : "draft_not_executed",
                })
              }
            >
              <Download size={14} aria-hidden="true" />
              <span>Export Spec JSON</span>
            </button>
          </div>
        </div>

        {jobError && (
          <ErrorBanner statusCode={jobError.code} message={jobError.message} />
        )}

        <div className="st-grid-4">
          <label className="st-field">
            Policy Strategy
            <select
              className="st-select"
              value={configStrategy}
              onChange={(e) => setConfigStrategy(e.target.value)}
            >
              <option value="random">Random Baseline</option>
              <option value="uncertainty">Highest Uncertainty</option>
              <option value="spatial_degree">Highest Spatial Degree</option>
              <option value="uncertainty_connectivity">Uncertainty × Connectivity</option>
              <option value="voi_unweighted">Unweighted VOI</option>
              <option value="voi_spatial">Spatially Weighted VOI</option>
            </select>
          </label>
          <label className="st-field">
            Budget ({configBudget})
            <input
              type="range"
              min={10}
              max={500}
              step={10}
              value={configBudget}
              onChange={(e) => setConfigBudget(Number(e.target.value))}
            />
          </label>
          <label className="st-field">
            Containment ({configContainment.toFixed(2)})
            <input
              type="range"
              min={0}
              max={1}
              step={0.05}
              value={configContainment}
              onChange={(e) => setConfigContainment(Number(e.target.value))}
            />
          </label>
          <label className="st-field">
            Unit Cost Assumption
            <input
              type="number"
              min={0.1}
              step={0.1}
              className="st-input"
              value={configUnitCost}
              onChange={(e) => setConfigUnitCost(Number(e.target.value) || 1)}
            />
          </label>
        </div>

        <hr className="st-divider" />

        <div className="st-workflow-row" aria-label="Simulation job lifecycle states">
          {JOB_STATES.map((st) => {
            const isActive = activeJob
              ? activeJob.status === st.id
              : st.id === "queued";
            return (
              <div
                key={st.id}
                className={`st-workflow-step ${isActive ? "is-active" : ""}`}
              >
                <strong>{st.label}</strong>
                <span>
                  {activeJob && activeJob.status === st.id
                    ? `${activeJob.completed_runs}/${activeJob.total_runs} runs`
                    : st.note}
                </span>
              </div>
            );
          })}
        </div>

        {activeJob && (
          <div style={{ marginTop: 14, fontSize: "0.84rem" }}>
            <div className="st-meta-line">
              <strong>Job:</strong> <code>{activeJob.job_id}</code>
              <span className="st-meta-sep">·</span>
              <strong>Status:</strong> {activeJob.status}
              <span className="st-meta-sep">·</span>
              <strong>Progress:</strong> {Math.round(activeJob.progress * 100)}%
            </div>
            {activeJob.result && (
              <div className="st-meta-line" style={{ marginTop: 6 }}>
                <strong>Mean Relative Reduction:</strong>{" "}
                {formatPercent(activeJob.result.mean_relative_reduction, 2)}
                <span className="st-meta-sep">·</span>
                <strong>Budget Buildings:</strong>{" "}
                {formatCount(activeJob.result.budget_buildings)}
                <span className="st-meta-sep">·</span>
                <strong>Mean Affected:</strong>{" "}
                {formatDecimal(activeJob.result.mean_affected_buildings, 1)}
              </div>
            )}
            {activeJob.error && (
              <p style={{ color: "#f87171", marginTop: 6 }}>{activeJob.error}</p>
            )}
          </div>
        )}
      </div>

      <div className="st-card">
        <div className="st-card-head">
          <div>
            <h2 className="st-card-title">Registered Simulation Datasets</h2>
            <p className="st-card-sub">Reported verbatim by /api/v1/health</p>
          </div>
          <FlaskConical size={16} aria-hidden="true" />
        </div>
        {registeredDatasets.length > 0 ? (
          <div className="st-meta-line">
            {registeredDatasets.map(([key, count], idx) => (
              <span key={key}>
                {idx > 0 && <span className="st-meta-sep" style={{ marginRight: 8 }}>·</span>}
                <strong>{key}:</strong> {formatCount(count)}
              </span>
            ))}
          </div>
        ) : (
          <p style={{ margin: 0, fontSize: "0.84rem", color: "var(--st-text-muted)" }}>
            No simulation datasets reported until the FastAPI backend connects.
          </p>
        )}
      </div>

      <div className="st-control-bar">
        <label className="st-field" style={{ minWidth: 220 }}>
          Scenario Filter
          <input
            type="text"
            className="st-input"
            value={scenarioFilter}
            onChange={(e) => setScenarioFilter(e.target.value)}
            placeholder="Optional scenario key"
          />
        </label>
        <button
          type="button"
          className="st-btn-ghost"
          disabled={loading}
          onClick={() => void handleLoadArchive()}
        >
          Apply Filter
        </button>
      </div>

      <div className="st-card">
        <h2 className="st-card-title">Policy Archive Comparison</h2>
        {overall?.items?.length ? (
          <EChartSurface
            option={chartOption}
            height={260}
            theme={theme}
            ariaLabel="Archived simulation policy mean score comparison chart"
          />
        ) : (
          <EmptyState
            title="Simulation archive not loaded"
            description="Click Load Archive Data to query /api/v1/simulations/overall, /best-policy, and /scenarios."
          />
        )}
      </div>

      {activeRows.length > 0 && (
        <div className="st-card">
          <h2 className="st-card-title">Archived Summary Rows ({activeRows.length})</h2>
          <div className="st-table-wrap">
            <table className="st-table">
              <thead>
                <tr>
                  <th>Policy / Strategy</th>
                  <th>Scenario</th>
                  <th>Mean</th>
                  <th>CI Low</th>
                  <th>CI High</th>
                  <th>Runs</th>
                </tr>
              </thead>
              <tbody>
                {activeRows.map((row, idx) => (
                  <tr key={idx}>
                    <td>{String(row.policy ?? row.strategy ?? "—")}</td>
                    <td>{String(row.scenario ?? "overall")}</td>
                    <td>{formatDecimal(row.mean_score ?? row.mean_loss, 4)}</td>
                    <td>{formatDecimal(row.ci_low, 4)}</td>
                    <td>{formatDecimal(row.ci_high, 4)}</td>
                    <td>{formatCount(row.runs ?? row.n_runs)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
export default SimulationLaboratory;
