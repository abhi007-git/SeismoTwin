import { useCallback, useMemo, useState } from "react";
import type { EChartsOption } from "echarts";
import { Download, Play, RefreshCw, SkipBack, SkipForward, Target } from "lucide-react";
import {
  DashboardApiError,
  fetchInspectionRankings,
  formatDecimal,
  formatRegionName,
} from "../services/dashboardApi";
import type {
  BuildingRecord,
  InspectionRankingRecord,
  PageId,
  StudyRegionFilter,
  ThemeMode,
} from "../types/dashboard";
import { EChartSurface } from "../components/ui/EChartSurface";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { EmptyState } from "../components/ui/EmptyState";
import { exportCsvRows, exportJsonFile } from "../utils/exports";

export interface InspectionIntelligenceProps {
  theme?: ThemeMode;
  selectedRegion?: StudyRegionFilter;
  onChangeRegion?: (region: StudyRegionFilter) => void;
  onSelectBuilding?: (id: string, record: BuildingRecord | null) => void;
  onNavigatePage?: (page: PageId) => void;
  apiOnline?: boolean;
  apiStatusCode?: number | null;
  apiError?: string;
  onRetry?: () => void;
}

const STRATEGIES = [
  { id: "random", label: "Random Baseline" },
  { id: "highest_uncertainty", label: "Highest Uncertainty (Entropy)" },
  { id: "highest_spatial_degree", label: "Highest Spatial Degree" },
  { id: "uncertainty_x_connectivity", label: "Uncertainty × Connectivity" },
  { id: "voi_unweighted", label: "Unweighted VOI" },
  { id: "voi_spatial_weighted", label: "Spatially Weighted VOI" },
] as const;

export function InspectionIntelligence({
  theme = "dark",
  selectedRegion = "all",
  onChangeRegion,
  onSelectBuilding,
  onNavigatePage,
  apiOnline = false,
  apiStatusCode = null,
  apiError = "",
  onRetry,
}: InspectionIntelligenceProps) {
  const isDark = theme === "dark";
  const [strategy, setStrategy] = useState<string>("voi_spatial_weighted");
  const [allocation, setAllocation] = useState<"global" | "region_stratified">("global");
  const [reliability, setReliability] = useState<60 | 75 | 90>(75);
  const [localRegion, setLocalRegion] = useState<StudyRegionFilter>(selectedRegion);
  const effectiveRegion = onChangeRegion ? selectedRegion : localRegion;
  const setEffectiveRegion = onChangeRegion ?? setLocalRegion;

  const [budget, setBudget] = useState<number>(50);
  const [budgetFraction, setBudgetFraction] = useState<number>(0.05);
  const [entropyThreshold, setEntropyThreshold] = useState<number>(0);
  const [items, setItems] = useState<InspectionRankingRecord[]>([]);
  const [loading, setLoading] = useState(false);
  const [queueError, setQueueError] = useState<{ code: number | null; message: string } | null>(null);
  const [replayIndex, setReplayIndex] = useState<number>(0);

  const handleLoadRankings = useCallback(async () => {
    setLoading(true);
    setQueueError(null);
    setReplayIndex(0);
    try {
      const res = await fetchInspectionRankings({
        strategy,
        allocation,
        reliability,
        budget_fraction: budgetFraction,
        region: effectiveRegion === "all" ? undefined : effectiveRegion,
        limit: budget,
      });
      setItems(res.items);
    } catch (err) {
      if (err instanceof DashboardApiError) {
        setQueueError({ code: err.status, message: err.detail || err.message });
      } else {
        setQueueError({
          code: null,
          message: err instanceof Error ? err.message : "Unable to load inspection rankings.",
        });
      }
    } finally {
      setLoading(false);
    }
  }, [strategy, allocation, reliability, budgetFraction, effectiveRegion, budget]);

  const filteredItems = useMemo(() => {
    if (entropyThreshold <= 0) return items;
    return items.filter(
      (item) => (item.normalized_entropy ?? 0) >= entropyThreshold,
    );
  }, [items, entropyThreshold]);

  const activeReplayItem = filteredItems[replayIndex] ?? null;

  const chartOption = useMemo<EChartsOption>(() => {
    const top = filteredItems.slice(0, 20);
    return {
      tooltip: { trigger: "axis" },
      grid: { left: 56, right: 20, top: 24, bottom: 54 },
      xAxis: {
        type: "category",
        data: top.map((r, idx) => String(r.building_id ?? `#${idx + 1}`)),
        axisLabel: { color: isDark ? "#9bb0ca" : "#475569", rotate: 35, fontSize: 10 },
      },
      yAxis: {
        type: "value",
        axisLabel: { color: isDark ? "#9bb0ca" : "#475569" },
        splitLine: { lineStyle: { color: isDark ? "rgba(148,163,184,0.12)" : "#e2e8f0" } },
      },
      series: [
        {
          name: "Priority Score",
          type: "bar",
          data: top.map((r) => Number((r.priority_score ?? r.score ?? 0).toFixed(4))),
          itemStyle: { color: "#f59e0b", borderRadius: [4, 4, 0, 0] },
        },
      ],
    };
  }, [filteredItems, isDark]);

  return (
    <div className="st-module">
      <header className="st-module-header">
        <div>
          <div className="st-meta-line">
            <span>WORKSPACE 05</span>
            <span className="st-meta-sep">·</span>
            <span>DECISION SUPPORT</span>
            <span className="st-meta-sep">·</span>
            <span>/API/V1/INSPECTION/RANKINGS</span>
          </div>
          <h1 className="st-module-title">Inspection Intelligence</h1>
          <p className="st-module-desc">
            Compare six inspection prioritization strategies under configurable
            budgets and entropy thresholds. Deterministic replay steps strictly
            through the ranked order returned by the FastAPI backend.
          </p>
        </div>

        <div className="st-module-actions">
          <span className={`st-inline-status ${apiOnline ? "is-online" : "is-warn"}`}>
            {apiOnline ? "● Queue Service Online" : "▲ Requires Backend"}
          </span>
          <button
            type="button"
            className="st-btn-ghost"
            disabled={filteredItems.length === 0}
            onClick={() =>
              exportCsvRows(
                `inspection_rankings_${strategy}_${effectiveRegion}.csv`,
                filteredItems as Array<Record<string, unknown>>,
              )
            }
          >
            <Download size={14} aria-hidden="true" />
            <span>CSV</span>
          </button>
          <button
            type="button"
            className="st-btn-ghost"
            disabled={filteredItems.length === 0}
            onClick={() =>
              exportJsonFile(
                `inspection_rankings_${strategy}_${effectiveRegion}.json`,
                { strategy, region: effectiveRegion, budget, entropyThreshold, items: filteredItems },
              )
            }
          >
            <Download size={14} aria-hidden="true" />
            <span>JSON</span>
          </button>
        </div>
      </header>

      {apiError && (
        <ErrorBanner statusCode={apiStatusCode} message={apiError} onRetry={onRetry} />
      )}

      <div className="st-control-bar">
        <label className="st-field">
          Strategy
          <select className="st-select" value={strategy} onChange={(e) => setStrategy(e.target.value)}>
            {STRATEGIES.map((s) => (
              <option key={s.id} value={s.id}>
                {s.label}
              </option>
            ))}
          </select>
        </label>

        <label className="st-field">
          Region Scope
          <select
            className="st-select"
            value={effectiveRegion}
            onChange={(e) => setEffectiveRegion(e.target.value as StudyRegionFilter)}
          >
            <option value="all">All regions</option>
            <option value="antakya">Antakya</option>
            <option value="jindires">Jindires</option>
            <option value="nurdagi">Nurdagi</option>
          </select>
        </label>

        <label className="st-field">
          Allocation
          <select
            className="st-select"
            value={allocation}
            onChange={(e) => setAllocation(e.target.value as "global" | "region_stratified")}
          >
            <option value="global">Global</option>
            <option value="region_stratified">Region-Stratified</option>
          </select>
        </label>

        <label className="st-field">
          Reliability (q)
          <select
            className="st-select"
            value={reliability}
            onChange={(e) => setReliability(Number(e.target.value) as 60 | 75 | 90)}
          >
            <option value={60}>60%</option>
            <option value={75}>75%</option>
            <option value={90}>90%</option>
          </select>
        </label>

        <label className="st-field" style={{ minWidth: 140 }}>
          Budget Fraction: {(budgetFraction * 100).toFixed(0)}%
          <input
            type="range"
            min={0.01}
            max={0.10}
            step={0.01}
            value={budgetFraction}
            onChange={(e) => setBudgetFraction(Number(e.target.value))}
          />
        </label>

        <label className="st-field" style={{ minWidth: 140 }}>
          Rows: {budget}
          <input
            type="range"
            min={10}
            max={200}
            step={10}
            value={budget}
            onChange={(e) => setBudget(Number(e.target.value))}
          />
        </label>

        <label className="st-field" style={{ minWidth: 160 }}>
          Min Entropy: {entropyThreshold.toFixed(2)}
          <input
            type="range"
            min={0}
            max={1}
            step={0.05}
            value={entropyThreshold}
            onChange={(e) => {
              setEntropyThreshold(Number(e.target.value));
              setReplayIndex(0);
            }}
          />
        </label>

        <button
          type="button"
          className="st-btn-primary"
          style={{ marginLeft: "auto" }}
          disabled={loading}
          onClick={() => void handleLoadRankings()}
        >
          <RefreshCw size={14} className={loading ? "spin" : ""} aria-hidden="true" />
          <span>{loading ? "Loading…" : "Load Ranked Queue"}</span>
        </button>
      </div>

      {queueError && (
        <ErrorBanner
          statusCode={queueError.code}
          message={queueError.message}
          loading={loading}
          onRetry={() => void handleLoadRankings()}
        />
      )}

      {filteredItems.length > 0 && (
        <div className="st-card">
          <div className="st-card-head">
            <div>
              <h2 className="st-card-title">Deterministic Queue Replay</h2>
              <p className="st-card-sub">
                Step {replayIndex + 1} of {filteredItems.length} strictly following returned ranking order
              </p>
            </div>
            <div style={{ display: "flex", gap: 6, alignItems: "center" }}>
              <button
                type="button"
                className="st-btn-ghost"
                disabled={replayIndex <= 0}
                onClick={() => setReplayIndex((i) => Math.max(0, i - 1))}
                aria-label="Previous ranked building"
              >
                <SkipBack size={14} />
              </button>
              <button
                type="button"
                className="st-btn-ghost"
                disabled={replayIndex >= filteredItems.length - 1}
                onClick={() => setReplayIndex((i) => Math.min(filteredItems.length - 1, i + 1))}
                aria-label="Next ranked building"
              >
                <SkipForward size={14} />
              </button>
              {activeReplayItem && onSelectBuilding && onNavigatePage && (
                <button
                  type="button"
                  className="st-btn-primary"
                  onClick={() => {
                    onSelectBuilding(String(activeReplayItem.building_id), activeReplayItem as BuildingRecord);
                    onNavigatePage("buildings");
                  }}
                >
                  <Play size={13} aria-hidden="true" />
                  <span>Open in 3D Twin</span>
                </button>
              )}
            </div>
          </div>

          {activeReplayItem && (
            <div className="st-kv-grid">
              <div className="st-kv-item">
                <span>Rank</span>
                <strong>#{activeReplayItem.rank ?? replayIndex + 1}</strong>
              </div>
              <div className="st-kv-item">
                <span>Building ID</span>
                <strong>{String(activeReplayItem.building_id)}</strong>
              </div>
              <div className="st-kv-item">
                <span>Priority Score</span>
                <strong>{formatDecimal(activeReplayItem.priority_score ?? activeReplayItem.score, 4)}</strong>
              </div>
              <div className="st-kv-item">
                <span>Normalized Entropy</span>
                <strong>{formatDecimal(activeReplayItem.normalized_entropy, 3)}</strong>
              </div>
            </div>
          )}
        </div>
      )}

      <div className="st-card">
        <div className="st-card-head">
          <div>
            <h2 className="st-card-title">Top-20 Priority Score Profile</h2>
            <p className="st-card-sub">
              Strategy: <code>{strategy}</code> · Budget: {budget}
            </p>
          </div>
          <Target size={16} aria-hidden="true" />
        </div>
        {filteredItems.length > 0 ? (
          <EChartSurface
            option={chartOption}
            height={270}
            theme={theme}
            ariaLabel={`Top 20 inspection priority scores for ${strategy} strategy`}
          />
        ) : (
          <EmptyState
            title="Inspection rankings not loaded"
            description="Select one of the six prioritization strategies, region scope, and budget, then click Load Ranked Queue."
          />
        )}
      </div>

      {filteredItems.length > 0 && (
        <div className="st-card">
          <h2 className="st-card-title">Prioritized Queue ({filteredItems.length} records)</h2>
          <div className="st-table-wrap">
            <table className="st-table">
              <thead>
                <tr>
                  <th>Rank</th>
                  <th>building_id</th>
                  <th>Region</th>
                  <th>Score</th>
                  <th>Entropy</th>
                  <th>Spatial Degree</th>
                  <th>Inspect</th>
                </tr>
              </thead>
              <tbody>
                {filteredItems.map((row, idx) => (
                  <tr
                    key={String(row.building_id ?? idx)}
                    className={idx === replayIndex ? "is-selected" : undefined}
                  >
                    <td>{row.rank ?? idx + 1}</td>
                    <td><code>{String(row.building_id ?? "—")}</code></td>
                    <td>{formatRegionName(String(row.region ?? ""))}</td>
                    <td>{formatDecimal(row.priority_score ?? row.score, 4)}</td>
                    <td>{formatDecimal(row.normalized_entropy, 3)}</td>
                    <td>{row.spatial_degree ?? "—"}</td>
                    <td>
                      {onSelectBuilding && onNavigatePage ? (
                        <button
                          type="button"
                          className="st-link-btn"
                          onClick={() => {
                            onSelectBuilding(String(row.building_id), row as BuildingRecord);
                            onNavigatePage("buildings");
                          }}
                        >
                          3D Twin
                        </button>
                      ) : (
                        "—"
                      )}
                    </td>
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
export default InspectionIntelligence;
