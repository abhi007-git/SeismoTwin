import { useCallback, useMemo, useState } from "react";
import type { EChartsOption } from "echarts";
import { BrainCircuit, RefreshCw, Table } from "lucide-react";
import {
  DashboardApiError,
  fetchBuildings,
  formatCount,
  formatDecimal,
  formatPercent,
  formatRegionName,
} from "../services/dashboardApi";
import type {
  BuildingRecord,
  DashboardData,
  ThemeMode,
} from "../types/dashboard";
import { EChartSurface } from "../components/ui/EChartSurface";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { EmptyState } from "../components/ui/EmptyState";

export interface DamageIntelligenceProps {
  theme?: ThemeMode;
  data?: DashboardData | null;
  apiOnline?: boolean;
  apiStatusCode?: number | null;
  apiError?: string;
  onRetry?: () => void;
}

export function DamageIntelligence({
  theme = "dark",
  data = null,
  apiOnline = false,
  apiStatusCode = null,
  apiError = "",
  onRetry,
}: DamageIntelligenceProps) {
  const isDark = theme === "dark";
  const mlp = data?.overview?.model_metrics?.mlp;
  const gcn = data?.overview?.model_metrics?.gcn;
  const uncertainty = data?.overview?.uncertainty;

  const [regionFilter, setRegionFilter] = useState<string>("");
  const [classFilter, setClassFilter] = useState<string>("");
  const [onlyDisagreement, setOnlyDisagreement] = useState(false);
  const [records, setRecords] = useState<BuildingRecord[]>([]);
  const [recordsTotal, setRecordsTotal] = useState<number | null>(null);
  const [recordsLoading, setRecordsLoading] = useState(false);
  const [recordsError, setRecordsError] = useState<{ code: number | null; message: string } | null>(null);
  const [matrixModel, setMatrixModel] = useState<"gcn" | "mlp">("gcn");

  const handleLoadBuildings = useCallback(async () => {
    setRecordsLoading(true);
    setRecordsError(null);
    try {
      const res = await fetchBuildings({
        region: regionFilter || undefined,
        damage_class: classFilter || undefined,
        disagreement: onlyDisagreement ? true : undefined,
        limit: 25,
        offset: 0,
      });
      setRecords(res.items);
      setRecordsTotal(res.total ?? res.items.length);
    } catch (err) {
      if (err instanceof DashboardApiError) {
        setRecordsError({ code: err.status, message: err.detail || err.message });
      } else {
        setRecordsError({
          code: null,
          message: err instanceof Error ? err.message : "Unable to load building predictions.",
        });
      }
    } finally {
      setRecordsLoading(false);
    }
  }, [regionFilter, classFilter, onlyDisagreement]);

  const recallChartOption = useMemo<EChartsOption>(() => {
    const classes = ["1", "2", "3", "4"];
    const mlpMap = new Map(
      (mlp?.class_metrics ?? []).map((m) => [String(m.damage_class), m.recall * 100]),
    );
    const gcnMap = new Map(
      (gcn?.class_metrics ?? []).map((m) => [String(m.damage_class), m.recall * 100]),
    );
    return {
      tooltip: { trigger: "axis" },
      legend: { top: 0, textStyle: { color: isDark ? "#cbd5e1" : "#334155" } },
      grid: { left: 48, right: 20, top: 38, bottom: 28 },
      xAxis: {
        type: "category",
        data: classes.map((c) => `Class ${c}`),
        axisLabel: { color: isDark ? "#94a3b8" : "#475569" },
      },
      yAxis: {
        type: "value",
        max: 100,
        axisLabel: {
          color: isDark ? "#94a3b8" : "#475569",
          formatter: "{value}%",
        },
        splitLine: { lineStyle: { color: isDark ? "rgba(148,163,184,0.12)" : "#e2e8f0" } },
      },
      series: [
        {
          name: "MLP Recall",
          type: "bar",
          data: classes.map((c) => Number((mlpMap.get(c) ?? 0).toFixed(2))),
          itemStyle: { color: "#818cf8" },
        },
        {
          name: "GCN Recall",
          type: "bar",
          data: classes.map((c) => Number((gcnMap.get(c) ?? 0).toFixed(2))),
          itemStyle: { color: "#22d3ee" },
        },
      ],
    };
  }, [mlp, gcn, isDark]);

  const activeModelMetrics = matrixModel === "gcn" ? gcn : mlp;
  const confusionOption = useMemo<EChartsOption | null>(() => {
    const cm = activeModelMetrics?.confusion_matrix;
    if (!cm || cm.length === 0) return null;
    const labels = (activeModelMetrics?.confusion_matrix_labels ?? [1, 2, 3, 4]).map(
      (l) => `C${l}`,
    );
    const points: [number, number, number][] = [];
    let maxVal = 1;
    cm.forEach((row, rIdx) => {
      row.forEach((val, cIdx) => {
        points.push([cIdx, rIdx, val]);
        if (val > maxVal) maxVal = val;
      });
    });
    return {
      tooltip: { position: "top" },
      grid: { left: 48, right: 20, top: 20, bottom: 44 },
      xAxis: {
        type: "category",
        name: "Predicted",
        data: labels,
        axisLabel: { color: isDark ? "#cbd5e1" : "#334155" },
      },
      yAxis: {
        type: "category",
        name: "Observed",
        data: labels,
        axisLabel: { color: isDark ? "#cbd5e1" : "#334155" },
      },
      visualMap: {
        min: 0,
        max: maxVal,
        calculable: false,
        orient: "horizontal",
        left: "center",
        bottom: 0,
        inRange: { color: isDark ? ["#0f172a", "#0891b2", "#22d3ee"] : ["#e0f2fe", "#0284c7", "#0f4c81"] },
      },
      series: [
        {
          name: "Count",
          type: "heatmap",
          data: points,
          label: { show: true, color: isDark ? "#f8fafc" : "#0f172a" },
        },
      ],
    };
  }, [activeModelMetrics, isDark]);

  return (
    <div className="st-module">
      <header className="st-module-header">
        <div>
          <div className="st-module-kicker">03A · MODEL DIAGNOSTICS · MLP VS. GCN</div>
          <h1 className="st-module-title">Damage Intelligence</h1>
          <p className="st-module-desc">
            Inspect out-of-fold damage classification metrics, class-wise recall,
            optional confusion matrices, and individual building predictions
            queried from <code>/api/v1/buildings</code>.
          </p>
        </div>
        <span className={`st-tag ${apiOnline ? "st-tag-ok" : "st-tag-warn"}`}>
          {apiOnline ? "Live Metrics Loaded" : "Awaiting Backend Connection"}
        </span>
      </header>

      {apiError && (
        <ErrorBanner statusCode={apiStatusCode} message={apiError} onRetry={onRetry} />
      )}

      <div className="st-grid-4">
        <div className="st-card">
          <span className="st-kpi-label">MLP MACRO-F1</span>
          <strong className="st-kpi-value">{formatPercent(mlp?.macro_f1)}</strong>
          <small className="st-card-sub">Acc: {formatPercent(mlp?.accuracy)}</small>
        </div>
        <div className="st-card">
          <span className="st-kpi-label">GCN MACRO-F1</span>
          <strong className="st-kpi-value">{formatPercent(gcn?.macro_f1)}</strong>
          <small className="st-card-sub">Acc: {formatPercent(gcn?.accuracy)}</small>
        </div>
        <div className="st-card">
          <span className="st-kpi-label">MEAN ENTROPY</span>
          <strong className="st-kpi-value">{formatDecimal(uncertainty?.mean_normalized_entropy, 3)}</strong>
          <small className="st-card-sub">Normalized predictive entropy</small>
        </div>
        <div className="st-card">
          <span className="st-kpi-label">DISAGREEMENT COUNT</span>
          <strong className="st-kpi-value">{formatCount(uncertainty?.model_disagreement_count)}</strong>
          <small className="st-card-sub">MLP ≠ GCN predictions</small>
        </div>
      </div>

      <div className="st-grid-2">
        <div className="st-card">
          <div className="st-card-head">
            <div>
              <h2 className="st-card-title">Class-Wise Recall Comparison</h2>
              <p className="st-card-sub">Observed damage_lev classes 1–4</p>
            </div>
            <BrainCircuit size={16} aria-hidden="true" />
          </div>
          {mlp || gcn ? (
            <EChartSurface
              option={recallChartOption}
              height={270}
              theme={theme}
              ariaLabel="MLP versus GCN class-wise recall comparison chart"
            />
          ) : (
            <EmptyState
              title="Class-wise recall unavailable"
              description="Connect the FastAPI backend to load verified MLP and GCN class metrics from /api/v1/overview."
            />
          )}
        </div>

        <div className="st-card">
          <div className="st-card-head">
            <div>
              <h2 className="st-card-title">Confusion Matrix</h2>
              <p className="st-card-sub">Rendered when provided by /api/v1/overview</p>
            </div>
            <div style={{ display: "flex", gap: 6 }}>
              <button
                type="button"
                className={matrixModel === "gcn" ? "st-btn-primary" : "st-btn-ghost"}
                style={{ minHeight: 28, padding: "0 10px", fontSize: "0.75rem" }}
                onClick={() => setMatrixModel("gcn")}
              >
                GCN
              </button>
              <button
                type="button"
                className={matrixModel === "mlp" ? "st-btn-primary" : "st-btn-ghost"}
                style={{ minHeight: 28, padding: "0 10px", fontSize: "0.75rem" }}
                onClick={() => setMatrixModel("mlp")}
              >
                MLP
              </button>
            </div>
          </div>
          {confusionOption ? (
            <EChartSurface
              option={confusionOption}
              height={270}
              theme={theme}
              ariaLabel={`${matrixModel.toUpperCase()} confusion matrix heatmap`}
            />
          ) : (
            <EmptyState
              title="Confusion matrix unavailable"
              description="No confusion matrix payload is currently available from the backend API."
            />
          )}
        </div>
      </div>

      <section className="st-card" aria-label="Building predictions explorer">
        <div className="st-card-head">
          <div>
            <h2 className="st-card-title">Building-Level Predictions (/api/v1/buildings)</h2>
            <p className="st-card-sub">
              On-demand query for paginated building records and disagreement flags
            </p>
          </div>
          <Table size={16} aria-hidden="true" />
        </div>

        <div className="st-control-bar">
          <label className="st-field">
            Region
            <select className="st-select" value={regionFilter} onChange={(e) => setRegionFilter(e.target.value)}>
              <option value="">All regions</option>
              <option value="antakya">Antakya</option>
              <option value="jindires">Jindires</option>
              <option value="nurdagi">Nurdagi</option>
            </select>
          </label>
          <label className="st-field">
            damage_lev
            <select className="st-select" value={classFilter} onChange={(e) => setClassFilter(e.target.value)}>
              <option value="">All classes</option>
              <option value="1">Class 1</option>
              <option value="2">Class 2</option>
              <option value="3">Class 3</option>
              <option value="4">Class 4</option>
            </select>
          </label>
          <label style={{ display: "inline-flex", alignItems: "center", gap: 6, fontSize: "0.82rem", marginTop: 14 }}>
            <input
              type="checkbox"
              checked={onlyDisagreement}
              onChange={(e) => setOnlyDisagreement(e.target.checked)}
            />
            <span>Disagreement only</span>
          </label>
          <button
            type="button"
            className="st-btn-primary"
            style={{ marginLeft: "auto", marginTop: 12 }}
            disabled={recordsLoading}
            onClick={() => void handleLoadBuildings()}
          >
            <RefreshCw size={14} className={recordsLoading ? "spin" : ""} aria-hidden="true" />
            <span>{recordsLoading ? "Querying…" : "Query Buildings"}</span>
          </button>
        </div>

        {recordsError && (
          <ErrorBanner
            statusCode={recordsError.code}
            message={recordsError.message}
            loading={recordsLoading}
            onRetry={() => void handleLoadBuildings()}
          />
        )}

        {records.length === 0 ? (
          <EmptyState
            title="No building rows loaded"
            description="Click Query Buildings to fetch live building-level predictions from /api/v1/buildings."
          />
        ) : (
          <div className="st-table-wrap">
            <table className="st-table">
              <thead>
                <tr>
                  <th>building_id</th>
                  <th>Region</th>
                  <th>damage_lev</th>
                  <th>MLP</th>
                  <th>GCN</th>
                  <th>Entropy</th>
                </tr>
              </thead>
              <tbody>
                {records.map((row, idx) => (
                  <tr key={String(row.building_id ?? idx)}>
                    <td><code>{String(row.building_id ?? "—")}</code></td>
                    <td>{formatRegionName(String(row.region ?? ""))}</td>
                    <td>{String(row.damage_lev ?? row.damage_class ?? "—")}</td>
                    <td>{String(row.mlp_prediction ?? "—")}</td>
                    <td>{String(row.gcn_prediction ?? "—")}</td>
                    <td>{formatDecimal(row.normalized_entropy ?? row.entropy, 3)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            {recordsTotal !== null && (
              <div style={{ padding: "8px 12px", fontSize: "0.76rem", color: "var(--st-text-muted)" }}>
                Showing {records.length} of {formatCount(recordsTotal)} records
              </div>
            )}
          </div>
        )}
      </section>
    </div>
  );
}
export default DamageIntelligence;
