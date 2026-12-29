import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { EChartsOption } from "echarts";
import { Download, Play, RefreshCw, SkipBack, SkipForward } from "lucide-react";
import { getChartThemeTokens } from "../config/themeTokens";
import {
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
  StudyRegionFilter,
  ThemeMode,
} from "../types/dashboard";
import { ChartCard } from "../components/ui/ChartCard";
import { EChartSurface } from "../components/ui/EChartSurface";
import { EmptyState } from "../components/ui/EmptyState";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { PageHeader } from "../components/ui/PageHeader";
import { exportCsvRows, exportJsonFile } from "../utils/exports";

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
        title="Prioritise inspections"
        description="When engineering teams can only inspect a small fraction of buildings, ranking strategies help decide which buildings to check first. Follow the three steps below to generate a real ranked queue."
        actions={
          <>
            <button
              type="button"
              className="sx-btn"
              disabled={items.length === 0}
              onClick={() => exportCsvRows(`seismotwin_rankings_${strategy}.csv`, items as Array<Record<string, unknown>>)}
            >
              <Download size={14} />
              <span>CSV</span>
            </button>
            <button
              type="button"
              className="sx-btn"
              disabled={!resp}
              onClick={() => resp && exportJsonFile(`seismotwin_rankings_${strategy}.json`, resp)}
            >
              <Download size={14} />
              <span>JSON</span>
            </button>
          </>
        }
      />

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
    </div>
  );
}
