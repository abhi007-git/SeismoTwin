import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { EChartsOption } from "echarts";
import { Download, FileText, Play, RefreshCw, ShieldAlert, Square } from "lucide-react";
import { getChartThemeTokens } from "../config/themeTokens";
import {
  cancelSimulationJob,
  createSimulationJob,
  DashboardApiError,
  fetchSimulationJob,
  fetchSimulationsBestPolicy,
  fetchSimulationsOverall,
  formatCount,
  formatDecimal,
  formatPercent,
} from "../services/dashboardApi";
import type {
  DashboardData,
  SimulationArchiveResponse,
  SimulationJobRecord,
  ThemeMode,
} from "../types/dashboard";
import { DisclosurePanel } from "../components/ui/DisclosurePanel";
import { EChartSurface } from "../components/ui/EChartSurface";
import { EmptyState } from "../components/ui/EmptyState";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { EvidenceBadge } from "../components/ui/EvidenceBadge";
import { MethodTooltip } from "../components/ui/MethodTooltip";
import { PageHeader } from "../components/ui/PageHeader";
import { StatusPill } from "../components/ui/StatusPill";
import { exportCsvRows, exportJsonFile } from "../utils/exports";
import { openPrintableReport } from "../utils/reportGenerator";

interface SimulatePageProps {
  theme: ThemeMode;
  data: DashboardData | null;
  apiOnline: boolean;
}

const JOB_STEPS = [
  { id: "queued", label: "Queued", note: "Waiting for worker" },
  { id: "running", label: "Running", note: "Executing on 50m graph" },
  { id: "completed", label: "Completed", note: "Results ready" },
  { id: "cancelled", label: "Cancelled", note: "Stopped cleanly" },
  { id: "failed", label: "Failed", note: "See error detail" },
] as const;

export function SimulatePage({ theme, data, apiOnline }: SimulatePageProps) {
  const ct = useMemo(() => getChartThemeTokens(theme), [theme]);
  const [strategy, setStrategy] = useState("voi_spatial_weighted");
  const [allocation, setAllocation] = useState<"global" | "region_stratified">("global");
  const [budgetFraction, setBudgetFraction] = useState(0.05);
  const [containment, setContainment] = useState(0.7);
  const [duration, setDuration] = useState(2);
  const [runs, setRuns] = useState(5);
  const [region, setRegion] = useState<"" | "antakya" | "jindires" | "nurdagi">("nurdagi");

  const [job, setJob] = useState<SimulationJobRecord | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [jobErr, setJobErr] = useState<{ code: number | null; message: string } | null>(null);

  const [overall, setOverall] = useState<SimulationArchiveResponse | null>(null);
  const [bestPolicy, setBestPolicy] = useState<SimulationArchiveResponse | null>(null);
  const [archLoading, setArchLoading] = useState(false);
  const [archErr, setArchErr] = useState<{ code: number | null; message: string } | null>(null);

  useEffect(() => {
    if (!job || (job.status !== "queued" && job.status !== "running")) return;
    const t = setInterval(() => {
      void fetchSimulationJob(job.job_id)
        .then((u) => setJob(u))
        .catch(() => {});
    }, 900);
    return () => clearInterval(t);
  }, [job]);

  const handleSubmit = useCallback(async () => {
    setSubmitting(true);
    setJobErr(null);
    try {
      const created = await createSimulationJob({
        strategy,
        allocation,
        budget_fraction: budgetFraction,
        reliability: 75,
        containment_success_probability: containment,
        infectious_duration: duration,
        runs,
        region: region || null,
      });
      setJob(created);
    } catch (e) {
      if (e instanceof DashboardApiError) setJobErr({ code: e.status, message: e.detail });
      else setJobErr({ code: null, message: e instanceof Error ? e.message : "Failed to start simulation job." });
    } finally {
      setSubmitting(false);
    }
  }, [strategy, allocation, budgetFraction, containment, duration, runs, region]);

  const handleCancel = useCallback(async () => {
    if (!job) return;
    try {
      setJob(await cancelSimulationJob(job.job_id));
    } catch (e) {
      if (e instanceof DashboardApiError) setJobErr({ code: e.status, message: e.detail });
    }
  }, [job]);

  const handleLoadArchive = useCallback(async () => {
    setArchLoading(true);
    setArchErr(null);
    try {
      const [ov, bp] = await Promise.all([fetchSimulationsOverall(), fetchSimulationsBestPolicy()]);
      setOverall(ov);
      setBestPolicy(bp);
    } catch (e) {
      if (e instanceof DashboardApiError) setArchErr({ code: e.status, message: e.detail });
      else setArchErr({ code: null, message: e instanceof Error ? e.message : "Failed to load archive." });
    } finally {
      setArchLoading(false);
    }
  }, []);

  const autoArchRef = useRef(false);
  useEffect(() => {
    if (!apiOnline || autoArchRef.current || overall) return;
    autoArchRef.current = true;
    void handleLoadArchive();
  }, [apiOnline, overall, handleLoadArchive]);

  const chartOption = useMemo<EChartsOption>(() => {
    const rows = (overall?.items ?? []).slice(0, 12);
    return {
      tooltip: {
        trigger: "axis",
        backgroundColor: ct.tooltipBg,
        borderColor: ct.tooltipBorder,
        textStyle: { color: ct.tooltipText },
      },
      grid: { left: 54, right: 16, top: 20, bottom: 56 },
      xAxis: {
        type: "category",
        data: rows.map((r, i) => String(r.strategy ?? r.policy ?? `S${i + 1}`)),
        axisLabel: { color: ct.axisText, rotate: 28, fontSize: 10 },
      },
      yAxis: {
        type: "value",
        axisLabel: { color: ct.axisText, fontFamily: ct.fontMono },
        splitLine: { lineStyle: { color: ct.splitLine, type: "dashed" } },
      },
      series: [
        {
          name: "Mean reduction / score",
          type: "bar",
          itemStyle: { color: ct.modelGcn, borderRadius: [5, 5, 0, 0] },
          data: rows.map((r) => Number((r.mean_relative_reduction ?? r.mean_score ?? r.mean_loss ?? 0).toFixed(4))),
        },
      ],
    };
  }, [overall, ct]);

  const regDatasets = Object.entries(data?.health?.simulation_datasets ?? {});

  const handleExportSimPdf = () => {
    openPrintableReport({
      reportType: "Simulation Result Report",
      title: `Conditional Disruption Simulation — ${strategy}`,
      subtitle: `${region || "All regions"} · ${(budgetFraction * 100).toFixed(0)}% budget · containment=${containment.toFixed(2)} · duration=${duration}`,
      subjectId: job?.job_id ?? `ARCHIVE_${strategy.toUpperCase()}`,
      provenance: job?.result
        ? `Live backend job ${job.job_id} (${job.completed_runs}/${job.total_runs} paired trials)`
        : "Horizon-corrected archive: experiments/repeated_transmission_sensitivity_horizon_extension/corrected_complete_results/",
      methodology:
        "Runs paired Monte Carlo propagation trials over the 50m Euclidean proximity graph (EPSG:32637) comparing the selected inspection strategy against a no-inspection baseline under identical random seeds.",
      assumptions: [
        `Containment success probability: ${containment.toFixed(2)}.`,
        `Active infectious duration: ${duration} discrete steps.`,
        `Budget fraction: ${(budgetFraction * 100).toFixed(0)}% (${allocation}).`,
      ],
      limitations: [
        "Simulation outcomes are conditional on the assumed proximity graph, transmission probability, and containment model.",
        "They are NOT measured earthquake damage reductions, casualties prevented, or guaranteed economic savings.",
      ],
      sections: [
        ...(job?.result
          ? [
              {
                heading: "Live Simulation Job Outcome",
                kv: [
                  { label: "Job ID", value: job.job_id },
                  { label: "Status", value: job.status },
                  { label: "Inspected Budget", value: `${formatCount(job.result.budget_buildings)} buildings` },
                  { label: "Mean Relative Reduction", value: formatPercent(job.result.mean_relative_reduction, 2) },
                  { label: "Mean Affected (Policy)", value: formatDecimal(job.result.mean_affected_buildings, 1) },
                  { label: "Mean Affected (Baseline)", value: formatDecimal(job.result.mean_baseline_affected_buildings, 1) },
                ],
              },
            ]
          : []),
        ...(bestPolicy?.items?.length
          ? [
              {
                heading: "Archived Best Policy Summary (First 15 Rows)",
                table: {
                  headers: ["Strategy", "Allocation", "Duration", "Containment", "Mean Reduction"],
                  rows: bestPolicy.items.slice(0, 15).map((r) => [
                    String(r.strategy ?? r.policy ?? "—"),
                    String(r.allocation ?? "—"),
                    String(r.infectious_duration ?? "—"),
                    formatDecimal(r.containment_success_probability, 2),
                    formatDecimal(r.mean_relative_reduction ?? r.mean_score, 4),
                  ]),
                },
              },
            ]
          : []),
      ],
    });
  };

  return (
    <div className="sx-stack">
      <PageHeader
        breadcrumb="Workspace / Simulate"
        title="Simulate conditional disruption"
        description="Configure hypothetical inspection-and-containment scenarios, run real paired Monte Carlo trials on the 50m spatial graph, and compare archived policies."
        status={<StatusPill tone={apiOnline ? "ok" : "warn"} label={apiOnline ? "Backend runner ready" : "Offline"} />}
        actions={
          <>
            <EvidenceBadge status="simulated" />
            <button type="button" className="sx-btn" onClick={() => exportJsonFile("seismotwin_scenario_spec.json", { strategy, allocation, budgetFraction, containment, duration, runs, region: region || "all", job })}>
              <Download size={14} />
              <span>Export JSON</span>
            </button>
            <button type="button" className="sx-btn" disabled={!job?.result && !overall?.items?.length} onClick={handleExportSimPdf}>
              <FileText size={14} />
              <span>Report (PDF)</span>
            </button>
          </>
        }
      />

      <section className="sx-card sx-stack" style={{ gap: 16 }}>
        <div>
          <h2 className="sx-card-title">Scenario configuration</h2>
          <p className="sx-card-desc">Choose a strategy and region to run real paired trials against a no-inspection baseline on the backend.</p>
        </div>

        <div className="sx-grid-3">
          <label className="sx-field">
            Inspection policy
            <select className="sx-select" value={strategy} onChange={(e) => setStrategy(e.target.value)}>
              <option value="voi_spatial_weighted">Spatially Weighted VOI</option>
              <option value="voi_unweighted">Unweighted VOI</option>
              <option value="uncertainty_x_connectivity">Uncertainty × Connectivity</option>
              <option value="highest_uncertainty">Highest Uncertainty</option>
              <option value="highest_spatial_degree">Highest Spatial Degree</option>
              <option value="random">Random Baseline</option>
            </select>
          </label>
          <label className="sx-field">
            Region scope (Nurdagi runs fastest)
            <select className="sx-select" value={region} onChange={(e) => setRegion(e.target.value as "" | "antakya" | "jindires" | "nurdagi")}>
              <option value="nurdagi">Nurdagi (874 buildings)</option>
              <option value="jindires">Jindires (6,081 buildings)</option>
              <option value="antakya">Antakya (23,167 buildings)</option>
              <option value="">All regions (30,122 buildings)</option>
            </select>
          </label>
          <label className="sx-field">
            Budget fraction: {(budgetFraction * 100).toFixed(0)}%
            <input type="range" min={0.01} max={0.15} step={0.01} value={budgetFraction} onChange={(e) => setBudgetFraction(Number(e.target.value))} />
          </label>
        </div>

        <DisclosurePanel title="Advanced simulation parameters" summary={`Containment ${(containment * 100).toFixed(0)}% · Duration ${duration} · ${runs} trials`}>
          <div className="sx-grid-4">
            <label className="sx-field">
              Allocation
              <select className="sx-select" value={allocation} onChange={(e) => setAllocation(e.target.value as "global" | "region_stratified")}>
                <option value="global">Global</option>
                <option value="region_stratified">Region-stratified</option>
              </select>
            </label>
            <label className="sx-field">
              <span>
                Containment prob.: {containment.toFixed(2)}
                <MethodTooltip
                  term="Containment probability"
                  plain="Chance that inspecting a building successfully stops further simulated spread from that node."
                  technical="Applied conditionally on inspected buildings in the Monte Carlo propagation loop."
                />
              </span>
              <input type="range" min={0} max={1} step={0.05} value={containment} onChange={(e) => setContainment(Number(e.target.value))} />
            </label>
            <label className="sx-field">
              Active duration (steps)
              <input type="number" min={1} max={6} className="sx-input" value={duration} onChange={(e) => setDuration(Number(e.target.value) || 2)} />
            </label>
            <label className="sx-field">
              Paired Monte Carlo trials
              <input type="number" min={1} max={30} className="sx-input" value={runs} onChange={(e) => setRuns(Number(e.target.value) || 5)} />
            </label>
          </div>
        </DisclosurePanel>

        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          <button
            type="button"
            className="sx-btn sx-btn-primary"
            disabled={submitting || !apiOnline || job?.status === "running"}
            onClick={() => void handleSubmit()}
          >
            <Play size={14} />
            <span>{submitting ? "Starting…" : `Run ${runs} real trials`}</span>
          </button>
          {job && (job.status === "queued" || job.status === "running") && (
            <button type="button" className="sx-btn" onClick={() => void handleCancel()}>
              <Square size={13} />
              <span>Cancel job</span>
            </button>
          )}
        </div>

        {jobErr && <ErrorBanner statusCode={jobErr.code} message={jobErr.message} />}

        <div className="sx-stepper" aria-label="Job status progression">
          {JOB_STEPS.map((st) => (
            <div key={st.id} className={`sx-step ${job?.status === st.id ? "is-active" : ""}`}>
              <strong>{st.label}</strong>
              <span>
                {job?.status === st.id
                  ? `${job.completed_runs}/${job.total_runs} trials (${Math.round(job.progress * 100)}%)`
                  : st.note}
              </span>
            </div>
          ))}
        </div>

        {job?.result && (
          <div className="sx-kv-grid">
            <div className="sx-kv-item"><span>Job ID</span><strong>{job.job_id}</strong></div>
            <div className="sx-kv-item"><span>Inspected budget</span><strong>{formatCount(job.result.budget_buildings)} buildings</strong></div>
            <div className="sx-kv-item"><span>Mean relative reduction</span><strong>{formatPercent(job.result.mean_relative_reduction, 2)}</strong></div>
            <div className="sx-kv-item"><span>Mean affected (policy / base)</span><strong>{formatDecimal(job.result.mean_affected_buildings, 1)} / {formatDecimal(job.result.mean_baseline_affected_buildings, 1)}</strong></div>
          </div>
        )}
      </section>

      <section className="sx-card sx-stack" style={{ gap: 14 }}>
        <div className="sx-card-head" style={{ marginBottom: 0 }}>
          <div>
            <h2 className="sx-card-title">Archived experiment results</h2>
            <p className="sx-card-desc">
              {regDatasets.length
                ? regDatasets.map(([k, v]) => `${k}: ${formatCount(v)}`).join(" · ")
                : "Connect the backend to inspect archived policy evaluations."}
            </p>
          </div>
          <div style={{ display: "flex", gap: 8 }}>
            <button
              type="button"
              className="sx-btn"
              disabled={!overall?.items?.length}
              onClick={() => overall?.items && exportCsvRows("seismotwin_simulations_overall.csv", overall.items as Array<Record<string, unknown>>)}
            >
              <Download size={14} />
              <span>CSV</span>
            </button>
            <button type="button" className="sx-btn" disabled={archLoading} onClick={() => void handleLoadArchive()}>
              <RefreshCw size={14} className={archLoading ? "spin" : ""} />
              <span>{archLoading ? "Loading…" : "Load archive"}</span>
            </button>
          </div>
        </div>

        {archErr && <ErrorBanner statusCode={archErr.code} message={archErr.message} />}

        {overall?.items?.length ? (
          <>
            <EChartSurface option={chartOption} height={240} theme={theme} ariaLabel="Archived simulation policy comparison bar chart" />
            {bestPolicy?.items?.length ? (
              <DisclosurePanel title="Best policy summary rows" summary={`${bestPolicy.items.length} rows`}>
                <div className="sx-table-wrap">
                  <table className="sx-table">
                    <thead>
                      <tr><th>Strategy</th><th>Allocation</th><th>Duration</th><th>Containment</th><th>Mean reduction</th></tr>
                    </thead>
                    <tbody>
                      {bestPolicy.items.slice(0, 20).map((r, i) => (
                        <tr key={i}>
                          <td>{String(r.strategy ?? r.policy ?? "—")}</td>
                          <td>{String(r.allocation ?? "—")}</td>
                          <td className="sx-mono">{String(r.infectious_duration ?? "—")}</td>
                          <td className="sx-mono">{formatDecimal(r.containment_success_probability, 2)}</td>
                          <td className="sx-mono">{formatDecimal(r.mean_relative_reduction ?? r.mean_score, 4)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </DisclosurePanel>
            ) : null}
          </>
        ) : (
          <EmptyState
            title="Simulation archive not loaded"
            description="Click Load archive to read horizon-corrected policy evaluations from /api/v1/simulations/*."
          />
        )}
      </section>

      <div className="sx-notice">
        <ShieldAlert size={16} />
        <span>
          <strong>Conditional model note:</strong> Simulation outputs depend strictly on the assumed 50m proximity graph, transmission probability, and containment model. They are not measured reductions in physical earthquake collapse.
        </span>
      </div>
    </div>
  );
}
