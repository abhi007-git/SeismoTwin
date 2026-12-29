import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { EChartsOption } from "echarts";
import { Download, FileText, GitCompareArrows, Play, RefreshCw, SkipBack, SkipForward } from "lucide-react";
import { getChartThemeTokens } from "../config/themeTokens";
import {
  compareInspectionStrategies,
  DashboardApiError,
  fetchInspectionRankings,
  formatCount,
  formatDecimal,
  formatRegionName,
} from "../services/dashboardApi";
import type {
  BuildingRecord,
  InspectionRankingRecord,
  InspectionRankingsResponse,
  StrategyComparisonResponse,
  StudyRegionFilter,
  ThemeMode,
} from "../types/dashboard";
import { ChartCard } from "../components/ui/ChartCard";
import { EChartSurface } from "../components/ui/EChartSurface";
import { EmptyState } from "../components/ui/EmptyState";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { EvidenceBadge } from "../components/ui/EvidenceBadge";
import { MethodTooltip } from "../components/ui/MethodTooltip";
import { PageHeader } from "../components/ui/PageHeader";
import { exportCsvRows, exportJsonFile } from "../utils/exports";
import { openPrintableReport } from "../utils/reportGenerator";

interface PrioritisePageProps {
  theme: ThemeMode;
  selectedRegion: StudyRegionFilter;
  onChangeRegion: (r: StudyRegionFilter) => void;
  onAssessBuilding: (id: string, record: BuildingRecord | null) => void;
}

const STRATEGIES = [
  {
    id: "voi_spatial_weighted",
    label: "Spatially Weighted VOI",
    explain: "Combines expected value of inspection information (EVSI) with 50m spatial connectivity.",
  },
  {
    id: "voi_unweighted",
    label: "Unweighted VOI",
    explain: "Prioritises buildings by standalone expected value of information without neighbor weighting.",
  },
  {
    id: "uncertainty_x_connectivity",
    label: "Uncertainty × Connectivity",
    explain: "Multiplies predictive entropy by spatial degree to target uncertain urban hubs.",
  },
  {
    id: "highest_uncertainty",
    label: "Highest Uncertainty (Entropy)",
    explain: "Checks the buildings where model class probabilities are most spread out.",
  },
  {
    id: "highest_spatial_degree",
    label: "Highest Spatial Degree",
    explain: "Prioritises the densest building clusters regardless of model uncertainty.",
  },
  {
    id: "random",
    label: "Random Baseline",
    explain: "Uninformed baseline used to measure whether structured strategies actually help.",
  },
] as const;

export function PrioritisePage({
  theme,
  selectedRegion,
  onChangeRegion,
  onAssessBuilding,
}: PrioritisePageProps) {
  const ct = useMemo(() => getChartThemeTokens(theme), [theme]);
  const [strategy, setStrategy] = useState<string>("voi_spatial_weighted");
  const [allocation, setAllocation] = useState<"global" | "region_stratified">("global");
  const [reliability, setReliability] = useState<60 | 75 | 90>(75);
  const [budgetFraction, setBudgetFraction] = useState<number>(0.05);
  const [rowLimit, setRowLimit] = useState<number>(50);

  const [resp, setResp] = useState<InspectionRankingsResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState<{ code: number | null; message: string } | null>(null);
  const [replayIdx, setReplayIdx] = useState(0);

  // Enhancement 3: Strategy Comparison Laboratory state
  const [activeTab, setActiveTab] = useState<"queue" | "compare">("queue");
  const [compareIds, setCompareIds] = useState<string[]>([
    "random",
    "highest_uncertainty",
    "highest_spatial_degree",
    "voi_spatial_weighted",
  ]);
  const [compareResp, setCompareResp] = useState<StrategyComparisonResponse | null>(null);
  const [compareLoading, setCompareLoading] = useState(false);
  const [compareErr, setCompareErr] = useState<{ code: number | null; message: string } | null>(null);

  const activeStrat = STRATEGIES.find((s) => s.id === strategy) ?? STRATEGIES[0];
  const items: InspectionRankingRecord[] = useMemo(() => resp?.items ?? [], [resp]);
  const replayItem = items[replayIdx] ?? null;

  const handleRun = useCallback(async () => {
    setLoading(true);
    setErr(null);
    setReplayIdx(0);
    try {
      const data = await fetchInspectionRankings({
        strategy,
        allocation,
        reliability,
        budget_fraction: budgetFraction,
        region: selectedRegion === "all" ? undefined : selectedRegion,
        limit: rowLimit,
      });
      setResp(data);
    } catch (e) {
      if (e instanceof DashboardApiError) setErr({ code: e.status, message: e.detail });
      else setErr({ code: null, message: e instanceof Error ? e.message : "Ranking request failed." });
    } finally {
      setLoading(false);
    }
  }, [strategy, allocation, reliability, budgetFraction, selectedRegion, rowLimit]);

  const autoRanRef = useRef(false);
  useEffect(() => {
    if (autoRanRef.current || resp) return;
    autoRanRef.current = true;
    void handleRun();
  }, [handleRun, resp]);

  const handleRunCompare = useCallback(async () => {
    if (compareIds.length < 2) {
      setCompareErr({ code: 400, message: "Select at least 2 strategies to compare." });
      return;
    }
    setCompareLoading(true);
    setCompareErr(null);
    try {
      const data = await compareInspectionStrategies({
        strategies: compareIds,
        allocation,
        budget_fraction: budgetFraction,
        reliability,
        region: selectedRegion === "all" ? undefined : selectedRegion,
      });
      setCompareResp(data);
    } catch (e) {
      if (e instanceof DashboardApiError) setCompareErr({ code: e.status, message: e.detail });
      else setCompareErr({ code: null, message: e instanceof Error ? e.message : "Strategy comparison failed." });
    } finally {
      setCompareLoading(false);
    }
  }, [compareIds, allocation, budgetFraction, reliability, selectedRegion]);

  const autoCmpRef = useRef(false);
  useEffect(() => {
    if (activeTab === "compare" && !autoCmpRef.current && !compareResp) {
      autoCmpRef.current = true;
      void handleRunCompare();
    }
  }, [activeTab, compareResp, handleRunCompare]);

  const toggleCompareId = (id: string) => {
    setCompareIds((prev) =>
      prev.includes(id)
        ? prev.length > 2
          ? prev.filter((x) => x !== id)
          : prev
        : prev.length < 6
          ? [...prev, id]
          : prev,
    );
  };

  const stratLabel = (id: string) => STRATEGIES.find((s) => s.id === id)?.label ?? id;

  const compareChartOption = useMemo<EChartsOption>(() => {
    const sums = compareResp?.summaries ?? [];
    return {
      tooltip: {
        trigger: "axis",
        axisPointer: { type: "shadow" },
        backgroundColor: ct.tooltipBg,
        borderColor: ct.tooltipBorder,
        textStyle: { color: ct.tooltipText },
      },
      legend: { top: 0, textStyle: { color: ct.axisText } },
      grid: { left: 52, right: 16, top: 36, bottom: 52 },
      xAxis: {
        type: "category",
        data: sums.map((s) => stratLabel(s.strategy)),
        axisLabel: { color: ct.axisText, rotate: 16, fontSize: 10 },
      },
      yAxis: [
        {
          type: "value",
          name: "Entropy / EVSI",
          max: 1,
          axisLabel: { color: ct.axisText, fontFamily: ct.fontMono },
          splitLine: { lineStyle: { color: ct.splitLine, type: "dashed" } },
        },
        {
          type: "value",
          name: "Avg degree",
          axisLabel: { color: ct.axisText, fontFamily: ct.fontMono },
          splitLine: { show: false },
        },
      ],
      series: [
        {
          name: "Mean Entropy",
          type: "bar",
          itemStyle: { color: "#d97706", borderRadius: [4, 4, 0, 0] },
          data: sums.map((s) => Number((s.mean_normalized_entropy ?? 0).toFixed(3))),
        },
        {
          name: "Mean EVSI (spatial)",
          type: "bar",
          itemStyle: { color: "#0f766e", borderRadius: [4, 4, 0, 0] },
          data: sums.map((s) => Number((s.mean_evsi_spatial_weighted ?? 0).toFixed(4))),
        },
        {
          name: "Mean 50m degree",
          type: "line",
          yAxisIndex: 1,
          smooth: true,
          itemStyle: { color: "#0ea5e9" },
          data: sums.map((s) => Number((s.mean_spatial_degree ?? 0).toFixed(1))),
        },
      ],
    };
  }, [compareResp, ct]);

  const handleExportRegionalPdf = () => {
    if (!resp) return;
    openPrintableReport({
      reportType: "Regional Inspection Summary",
      title: `${activeStrat.label} — ${selectedRegion === "all" ? "All Regions" : formatRegionName(selectedRegion)}`,
      subtitle: `${(budgetFraction * 100).toFixed(0)}% budget (${formatCount(resp.requested_budget)} buildings) · ${allocation} · q=${reliability}%`,
      subjectId: `QUEUE_${selectedRegion.toUpperCase()}_${strategy}`,
      provenance: `Source: GET /api/v1/inspection/rankings (column ${resp.ranking_column ?? strategy})`,
      methodology: activeStrat.explain,
      assumptions: [
        `Allocation rule: ${allocation}.`,
        `Assumed inspection reliability quantile: q=${reliability}%.`,
        "50m proximity graph reflects Euclidean centroid distance inside each region (EPSG:32637).",
      ],
      limitations: [
        resp.qualification ?? "Simulated inspection-priority rankings, not observed field inspection outcomes.",
        "Not a certified structural engineering safety certification.",
      ],
      sections: [
        {
          heading: "Queue Parameters",
          kv: [
            { label: "Strategy", value: activeStrat.label },
            { label: "Region", value: selectedRegion === "all" ? "All regions" : formatRegionName(selectedRegion) },
            { label: "Requested Budget", value: formatCount(resp.requested_budget) },
            { label: "Selected Total", value: formatCount(resp.selected_total) },
            { label: "Allocation", value: allocation },
            { label: "Reliability (q)", value: `${reliability}%` },
          ],
        },
        {
          heading: `Top ${Math.min(25, items.length)} Priority Buildings`,
          table: {
            headers: ["Rank", "Building ID", "Region", "Damage", "50m Degree", "Entropy", "EVSI (spatial)"],
            rows: items.slice(0, 25).map((r, i) => [
              r.rank ?? i + 1,
              String(r.building_id),
              formatRegionName(String(r.region ?? "")),
              `Class ${String(r.damage_lev ?? "—")}`,
              r.spatial_degree ?? "—",
              formatDecimal(r.normalized_entropy, 3),
              formatDecimal(r.evsi_spatial_weighted, 4),
            ]),
          },
        },
      ],
    });
  };

  const handleExportComparePdf = () => {
    if (!compareResp) return;
    openPrintableReport({
      reportType: "Inspection Strategy Comparison",
      title: `Strategy Trade-Offs — ${compareResp.constraints.region === "all" ? "All Regions" : formatRegionName(compareResp.constraints.region)}`,
      subtitle: `Identical constraints: ${(compareResp.constraints.budget_fraction * 100).toFixed(0)}% budget (${formatCount(compareResp.constraints.requested_budget)} buildings) · ${compareResp.constraints.allocation} · q=${compareResp.constraints.reliability}%`,
      subjectId: `COMPARE_${compareResp.constraints.region.toUpperCase()}_Q${compareResp.constraints.reliability}`,
      provenance: "Source: POST /api/v1/inspection/compare across buildings_experiment_integrated.parquet",
      methodology:
        "Every selected strategy is evaluated against the exact same building population, budget, allocation rule, and reliability quantile to ensure apples-to-apples comparison.",
      assumptions: [
        "Jaccard similarity = |A ∩ B| / |A ∪ B| between selected building ID sets.",
        "Unique selections count buildings chosen ONLY by that strategy among the compared set.",
      ],
      limitations: [compareResp.qualification],
      sections: [
        {
          heading: "Strategy Summary Metrics",
          table: {
            headers: ["Strategy", "Selected", "Unique", "Mean Entropy", "Mean Degree", "Disagree", "EVSI (spatial)"],
            rows: compareResp.summaries.map((s) => [
              stratLabel(s.strategy),
              s.selected_count,
              s.unique_count,
              formatDecimal(s.mean_normalized_entropy, 3),
              formatDecimal(s.mean_spatial_degree, 1),
              s.disagreement_count,
              formatDecimal(s.mean_evsi_spatial_weighted, 4),
            ]),
          },
        },
        {
          heading: "Top Consensus Buildings (Selected by ≥2 Strategies)",
          table: {
            headers: ["Building ID", "Region", "Selected By", "Entropy", "50m Degree", "EVSI (spatial)"],
            rows: compareResp.consensus_buildings.slice(0, 20).map((b) => [
              b.building_id,
              formatRegionName(b.region),
              `${b.selected_by_count} / ${compareResp.strategies.length}`,
              formatDecimal(b.normalized_entropy, 3),
              b.spatial_degree ?? "—",
              formatDecimal(b.evsi_spatial_weighted, 4),
            ]),
          },
        },
      ],
    });
  };

  const chartOption = useMemo<EChartsOption>(() => {
    const top = items.slice(0, 20);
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
        data: top.map((r) => String(r.building_id)),
        axisLabel: { color: ct.axisText, rotate: 32, fontSize: 10, fontFamily: ct.fontMono },
      },
      yAxis: {
        type: "value",
        axisLabel: { color: ct.axisText, fontFamily: ct.fontMono },
        splitLine: { lineStyle: { color: ct.splitLine, type: "dashed" } },
      },
      series: [
        {
          name: "Priority score",
          type: "bar",
          itemStyle: { color: ct.modelGcn, borderRadius: [4, 4, 0, 0] },
          data: top.map((r) => Number((r.priority_score ?? r.evsi_spatial_weighted ?? r.normalized_entropy ?? 0).toFixed(4))),
        },
      ],
    };
  }, [items, ct]);

  return (
    <div className="sx-stack">
      <PageHeader
        breadcrumb="Workspace / Prioritise"
        title="Prioritise & compare strategies"
        description="Rank buildings under a fixed inspection budget, or compare up to six strategies side by side using identical constraints, overlap matrices, and consensus buildings."
        actions={
          <>
            <EvidenceBadge status="simulated" />
            {activeTab === "queue" ? (
              <>
                <button type="button" className="sx-btn" disabled={items.length === 0} onClick={() => exportCsvRows(`seismotwin_rankings_${strategy}.csv`, items as Array<Record<string, unknown>>)}>
                  <Download size={14} /><span>CSV</span>
                </button>
                <button type="button" className="sx-btn" disabled={!resp} onClick={handleExportRegionalPdf}>
                  <FileText size={14} /><span>Report (PDF)</span>
                </button>
              </>
            ) : (
              <>
                <button type="button" className="sx-btn" disabled={!compareResp} onClick={() => compareResp && exportJsonFile("seismotwin_strategy_comparison.json", compareResp)}>
                  <Download size={14} /><span>JSON</span>
                </button>
                <button type="button" className="sx-btn" disabled={!compareResp} onClick={handleExportComparePdf}>
                  <FileText size={14} /><span>Report (PDF)</span>
                </button>
              </>
            )}
          </>
        }
      />

      <div className="sx-tabs" role="tablist" aria-label="Prioritisation views">
        <button type="button" role="tab" aria-selected={activeTab === "queue"} className={`sx-tab ${activeTab === "queue" ? "is-active" : ""}`} onClick={() => setActiveTab("queue")}>
          Ranked queue
        </button>
        <button type="button" role="tab" aria-selected={activeTab === "compare"} className={`sx-tab ${activeTab === "compare" ? "is-active" : ""}`} onClick={() => setActiveTab("compare")}>
          Compare strategies
        </button>
      </div>

      {activeTab === "queue" && (
        <>

      {/* Step 1: Strategy Picker */}
      <section className="sx-card sx-stack" style={{ gap: 14 }}>
        <div>
          <h2 className="sx-card-title">1. Choose a prioritisation strategy</h2>
          <p className="sx-card-desc">{activeStrat.explain}</p>
        </div>
        <div className="sx-grid-3">
          {STRATEGIES.map((s) => {
            const active = strategy === s.id;
            return (
              <button
                key={s.id}
                type="button"
                className="sx-action-card"
                style={{
                  padding: 14,
                  borderColor: active ? "var(--st-accent-primary)" : undefined,
                  background: active ? "var(--st-accent-primary-soft)" : undefined,
                }}
                onClick={() => setStrategy(s.id)}
              >
                <strong style={{ fontSize: "0.88rem", color: active ? "var(--st-accent-primary)" : "var(--st-text-primary)" }}>
                  {s.label}
                </strong>
                <span style={{ fontSize: "0.79rem", color: "var(--st-text-secondary)", lineHeight: 1.4 }}>
                  {s.explain}
                </span>
              </button>
            );
          })}
        </div>
      </section>

      {/* Step 2: Budget & Scope */}
      <section className="sx-card sx-stack" style={{ gap: 14 }}>
        <h2 className="sx-card-title">2. Set scope &amp; inspection budget</h2>
        <div className="sx-filter-bar" style={{ padding: 0, border: "none", background: "transparent" }}>
          <label className="sx-field">
            Region
            <select className="sx-select" value={selectedRegion} onChange={(e) => onChangeRegion(e.target.value as StudyRegionFilter)}>
              <option value="all">All regions</option>
              <option value="antakya">Antakya</option>
              <option value="jindires">Jindires</option>
              <option value="nurdagi">Nurdagi</option>
            </select>
          </label>
          <label className="sx-field">
            Allocation rule
            <select className="sx-select" value={allocation} onChange={(e) => setAllocation(e.target.value as "global" | "region_stratified")}>
              <option value="global">Global (pool all regions)</option>
              <option value="region_stratified">Region-stratified (proportional quota)</option>
            </select>
          </label>
          <label className="sx-field">
            Inspection reliability (q)
            <select className="sx-select" value={reliability} onChange={(e) => setReliability(Number(e.target.value) as 60 | 75 | 90)}>
              <option value={60}>60%</option>
              <option value={75}>75% (default)</option>
              <option value={90}>90%</option>
            </select>
          </label>
          <label className="sx-field">
            Budget: {(budgetFraction * 100).toFixed(0)}% of buildings
            <input type="range" min={0.01} max={0.1} step={0.01} value={budgetFraction} onChange={(e) => setBudgetFraction(Number(e.target.value))} />
          </label>
          <label className="sx-field">
            Rows returned ({rowLimit})
            <input type="range" min={10} max={200} step={10} value={rowLimit} onChange={(e) => setRowLimit(Number(e.target.value))} />
          </label>
          <button type="button" className="sx-btn sx-btn-primary" style={{ marginLeft: "auto" }} disabled={loading} onClick={() => void handleRun()}>
            <RefreshCw size={14} className={loading ? "spin" : ""} />
            <span>{loading ? "Ranking…" : "Run ranking"}</span>
          </button>
        </div>
      </section>

      {err && <ErrorBanner statusCode={err.code} message={err.message} onRetry={() => void handleRun()} />}

      {/* Step 3: Results */}
      {items.length === 0 ? (
        <EmptyState
          title="3. Results will appear here"
          description="Select a strategy and budget above, then click Run ranking to fetch the real prioritised building queue from the backend."
        />
      ) : (
        <div className="sx-stack">
          <ChartCard
            title="Which buildings score highest at the top of the queue?"
            interpretation={`Top 20 buildings under ${activeStrat.label} (${allocation === "global" ? "global pool" : "region-stratified quotas"}, ${(budgetFraction * 100).toFixed(0)}% budget = ${formatCount(resp?.requested_budget)} buildings).`}
            limitation={resp?.qualification}
          >
            <EChartSurface option={chartOption} height={240} theme={theme} ariaLabel="Top 20 prioritised buildings bar chart" />
          </ChartCard>

          <section className="sx-card sx-stack" style={{ gap: 12 }}>
            <div className="sx-card-head" style={{ marginBottom: 0 }}>
              <div>
                <h2 className="sx-card-title">Ranked inspection queue ({items.length} shown of {formatCount(resp?.selected_total)})</h2>
                <p className="sx-card-desc">Step deterministically through the exact ranked order returned by the backend.</p>
              </div>
              <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
                <button type="button" className="sx-btn sx-btn-icon" aria-label="Previous building" onClick={() => setReplayIdx((i) => Math.max(0, i - 1))}>
                  <SkipBack size={14} />
                </button>
                <span className="sx-mono" style={{ fontSize: "0.8rem", minWidth: 56, textAlign: "center" }}>
                  {replayIdx + 1} / {items.length}
                </span>
                <button type="button" className="sx-btn sx-btn-icon" aria-label="Next building" onClick={() => setReplayIdx((i) => Math.min(items.length - 1, i + 1))}>
                  <SkipForward size={14} />
                </button>
                {replayItem && (
                  <button
                    type="button"
                    className="sx-btn"
                    onClick={() => onAssessBuilding(String(replayItem.building_id), null)}
                  >
                    <Play size={13} />
                    <span>Assess #{replayIdx + 1}</span>
                  </button>
                )}
              </div>
            </div>

            <div className="sx-table-wrap">
              <table className="sx-table">
                <thead>
                  <tr>
                    <th>Rank</th>
                    <th>Building ID</th>
                    <th>Region</th>
                    <th>Recorded</th>
                    <th>50m degree</th>
                    <th>Entropy</th>
                    <th>EVSI (spatial)</th>
                    <th>Action</th>
                  </tr>
                </thead>
                <tbody>
                  {items.map((r, idx) => (
                    <tr key={String(r.building_id)} className={idx === replayIdx ? "is-selected" : ""}>
                      <td className="sx-mono">{r.rank ?? idx + 1}</td>
                      <td><code>{String(r.building_id)}</code></td>
                      <td>{formatRegionName(String(r.region ?? ""))}</td>
                      <td>
                        <span className={`sx-sev sx-sev-${String(r.damage_lev)}`}>
                          <span className="sx-sev-dot" />
                          Class {String(r.damage_lev ?? "—")}
                        </span>
                      </td>
                      <td className="sx-mono">{r.spatial_degree ?? "—"}</td>
                      <td className="sx-mono">{formatDecimal(r.normalized_entropy, 3)}</td>
                      <td className="sx-mono">{formatDecimal(r.evsi_spatial_weighted, 4)}</td>
                      <td>
                        <button type="button" className="sx-link-btn" onClick={() => onAssessBuilding(String(r.building_id), null)}>
                          Assess →
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </div>
      )}
        </>
      )}

      {activeTab === "compare" && (
        <div className="sx-stack">
          <section className="sx-card sx-stack" style={{ gap: 14 }}>
            <div>
              <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                <GitCompareArrows size={16} style={{ color: "var(--st-accent-primary)" }} aria-hidden="true" />
                <h2 className="sx-card-title">Identical-constraint strategy comparison</h2>
                <MethodTooltip
                  term="Why identical constraints matter"
                  plain="Comparing strategies only makes sense when every strategy gets the exact same region, building pool, budget, and reliability assumption."
                  technical="Server evaluates voi_rank_* columns under identical population, budget_fraction, allocation, and reliability q."
                />
              </div>
              <p className="sx-card-desc">Pick 2 to 6 strategies to compare overlap, unique picks, uncertainty captured, and spatial connectivity.</p>
            </div>

            <div className="sx-pill-group" role="group" aria-label="Select strategies to compare">
              {STRATEGIES.map((s) => {
                const picked = compareIds.includes(s.id);
                return (
                  <button
                    key={s.id}
                    type="button"
                    className={`sx-pill-choice ${picked ? "is-active" : ""}`}
                    aria-pressed={picked}
                    onClick={() => toggleCompareId(s.id)}
                  >
                    {picked ? "✓ " : "+ "}
                    {s.label}
                  </button>
                );
              })}
            </div>

            <div className="sx-filter-bar" style={{ padding: 0, border: "none", background: "transparent" }}>
              <label className="sx-field">
                Region
                <select className="sx-select" value={selectedRegion} onChange={(e) => onChangeRegion(e.target.value as StudyRegionFilter)}>
                  <option value="all">All regions (30,122)</option>
                  <option value="antakya">Antakya (23,167)</option>
                  <option value="jindires">Jindires (6,081)</option>
                  <option value="nurdagi">Nurdagi (874)</option>
                </select>
              </label>
              <label className="sx-field">
                Allocation
                <select className="sx-select" value={allocation} onChange={(e) => setAllocation(e.target.value as "global" | "region_stratified")}>
                  <option value="global">Global</option>
                  <option value="region_stratified">Region-stratified</option>
                </select>
              </label>
              <label className="sx-field">
                Reliability (q)
                <select className="sx-select" value={reliability} onChange={(e) => setReliability(Number(e.target.value) as 60 | 75 | 90)}>
                  <option value={60}>60%</option>
                  <option value={75}>75%</option>
                  <option value={90}>90%</option>
                </select>
              </label>
              <label className="sx-field">
                Budget: {(budgetFraction * 100).toFixed(0)}%
                <input type="range" min={0.01} max={0.1} step={0.01} value={budgetFraction} onChange={(e) => setBudgetFraction(Number(e.target.value))} />
              </label>
              <button type="button" className="sx-btn sx-btn-primary" style={{ marginLeft: "auto" }} disabled={compareLoading} onClick={() => void handleRunCompare()}>
                <RefreshCw size={14} className={compareLoading ? "spin" : ""} />
                <span>{compareLoading ? "Comparing…" : "Compare strategies"}</span>
              </button>
            </div>
          </section>

          {compareErr && <ErrorBanner statusCode={compareErr.code} message={compareErr.message} onRetry={() => void handleRunCompare()} />}

          {!compareResp ? (
            <EmptyState title="No comparison loaded yet" description="Choose at least 2 strategies and click Compare strategies." />
          ) : (
            <>
              <ChartCard
                title="How do strategies trade off uncertainty, EVSI, and spatial density?"
                interpretation={`Evaluated on ${formatCount(compareResp.constraints.population_count)} buildings with budget = ${formatCount(compareResp.constraints.requested_budget)} (${compareResp.constraints.allocation}, q=${compareResp.constraints.reliability}%).`}
                limitation={compareResp.qualification}
              >
                <EChartSurface option={compareChartOption} height={260} theme={theme} ariaLabel="Grouped comparison of uncertainty, EVSI, and degree across strategies" />
              </ChartCard>

              <div className="sx-grid-2">
                <section className="sx-card sx-stack" style={{ gap: 10 }}>
                  <h2 className="sx-card-title">Pairwise Jaccard overlap matrix</h2>
                  <p className="sx-card-desc">Values range from 0 (disjoint sets) to 1 (identical selections).</p>
                  <div className="sx-matrix-wrap">
                    <table className="sx-matrix-table">
                      <thead>
                        <tr>
                          <th />
                          {compareResp.strategies.map((s) => (
                            <th key={s}>{stratLabel(s).split(" ")[0]}</th>
                          ))}
                        </tr>
                      </thead>
                      <tbody>
                        {compareResp.strategies.map((sa, ri) => (
                          <tr key={sa}>
                            <th style={{ textAlign: "right" }}>{stratLabel(sa).split(" ").slice(0, 2).join(" ")}</th>
                            {compareResp.jaccard_matrix[ri].map((val, ci) => {
                              const bg =
                                theme === "dark"
                                  ? `rgba(45, 212, 191, ${0.08 + val * 0.65})`
                                  : `rgba(15, 118, 110, ${0.06 + val * 0.58})`;
                              return (
                                <td
                                  key={`${ri}-${ci}`}
                                  title={`${stratLabel(sa)} ∩ ${stratLabel(compareResp.strategies[ci])}: ${compareResp.overlap_matrix[ri][ci]} buildings`}
                                  style={{
                                    background: bg,
                                    color: val > 0.55 && theme === "light" ? "#ffffff" : "var(--st-text-primary)",
                                  }}
                                >
                                  {val.toFixed(2)}
                                </td>
                              );
                            })}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </section>

                <section className="sx-card sx-stack" style={{ gap: 10 }}>
                  <h2 className="sx-card-title">Coverage &amp; unique selections</h2>
                  <div className="sx-table-wrap">
                    <table className="sx-table">
                      <thead>
                        <tr><th>Strategy</th><th>Selected</th><th>Unique</th><th>Disagree</th><th>EVSI</th></tr>
                      </thead>
                      <tbody>
                        {compareResp.summaries.map((s) => (
                          <tr key={s.strategy}>
                            <td><strong>{stratLabel(s.strategy)}</strong></td>
                            <td className="sx-mono">{s.selected_count}</td>
                            <td className="sx-mono">{s.unique_count}</td>
                            <td className="sx-mono">{s.disagreement_count}</td>
                            <td className="sx-mono">{formatDecimal(s.mean_evsi_spatial_weighted, 4)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </section>
              </div>

              {compareResp.consensus_buildings.length > 0 && (
                <section className="sx-card sx-stack" style={{ gap: 10 }}>
                  <div>
                    <h2 className="sx-card-title">Consensus priority buildings (chosen by ≥2 strategies)</h2>
                    <p className="sx-card-desc">Buildings prioritized by multiple strategies simultaneously are strong candidates for human review.</p>
                  </div>
                  <div className="sx-table-wrap">
                    <table className="sx-table">
                      <thead>
                        <tr><th>Building ID</th><th>Region</th><th>Chosen by</th><th>Entropy</th><th>50m Degree</th><th>EVSI</th><th>Action</th></tr>
                      </thead>
                      <tbody>
                        {compareResp.consensus_buildings.slice(0, 15).map((b) => (
                          <tr key={b.building_id}>
                            <td><code>{b.building_id}</code></td>
                            <td>{formatRegionName(b.region)}</td>
                            <td className="sx-mono">{b.selected_by_count} / {compareResp.strategies.length}</td>
                            <td className="sx-mono">{formatDecimal(b.normalized_entropy, 3)}</td>
                            <td className="sx-mono">{b.spatial_degree ?? "—"}</td>
                            <td className="sx-mono">{formatDecimal(b.evsi_spatial_weighted, 4)}</td>
                            <td>
                              <button type="button" className="sx-link-btn" onClick={() => onAssessBuilding(b.building_id, null)}>
                                Assess →
                              </button>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </section>
              )}
            </>
          )}
        </div>
      )}
    </div>
  );
}
