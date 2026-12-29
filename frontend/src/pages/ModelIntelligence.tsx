import { useCallback, useMemo, useState } from "react";
import type { EChartsOption } from "echarts";
import { BrainCircuit, Download, RefreshCw, ShieldAlert } from "lucide-react";
import {
  DashboardApiError,
  fetchBuildings,
  fetchModelRegistry,
  formatCount,
  formatDecimal,
  formatPercent,
  formatRegionName,
  predictWithModel,
} from "../services/dashboardApi";
import type {
  BuildingRecord,
  DashboardData,
  ModelRegistryResponse,
  PageId,
  PredictResponse,
  StudyRegionFilter,
  ThemeMode,
} from "../types/dashboard";
import { EChartSurface } from "../components/ui/EChartSurface";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { EmptyState } from "../components/ui/EmptyState";
import { exportCsvRows, exportJsonFile } from "../utils/exports";

export interface ModelIntelligenceProps {
  theme: ThemeMode;
  data: DashboardData | null;
  selectedRegion: StudyRegionFilter;
  onSelectBuilding: (id: string, record: BuildingRecord | null) => void;
  onNavigatePage: (page: PageId) => void;
  apiOnline: boolean;
  apiStatusCode?: number | null;
  apiError?: string;
  onRetry?: () => void;
}

export function ModelIntelligence({
  theme,
  data,
  selectedRegion,
  onSelectBuilding,
  onNavigatePage,
  apiOnline,
  apiStatusCode = null,
  apiError = "",
  onRetry,
}: ModelIntelligenceProps) {
  const isDark = theme === "dark";
  const mlp = data?.overview?.model_metrics?.mlp;
  const gcn = data?.overview?.model_metrics?.gcn;
  const uncertainty = data?.overview?.uncertainty;

  const [matrixModel, setMatrixModel] = useState<"gcn" | "mlp">("gcn");
  const [onlyDisagreement, setOnlyDisagreement] = useState(false);
  const [records, setRecords] = useState<BuildingRecord[]>([]);
  const [recordsLoading, setRecordsLoading] = useState(false);
  const [recordsError, setRecordsError] = useState<{ code: number | null; message: string } | null>(null);
  const [registry, setRegistry] = useState<ModelRegistryResponse | null>(null);
  const [registryLoading, setRegistryLoading] = useState(false);
  const [predModelType, setPredModelType] = useState<"mlp" | "gcn">("mlp");
  const [predRegion, setPredRegion] = useState<"antakya" | "jindires" | "nurdagi">("nurdagi");
  const [predFold, setPredFold] = useState<number>(1);
  const [predBuildingId, setPredBuildingId] = useState<string>("");
  const [predResult, setPredResult] = useState<PredictResponse | null>(null);
  const [predLoading, setPredLoading] = useState(false);
  const [predError, setPredError] = useState<{ code: number | null; message: string } | null>(null);

  const handleLoadRegistry = useCallback(async () => {
    setRegistryLoading(true);
    try {
      const res = await fetchModelRegistry();
      setRegistry(res);
    } catch (err) {
      if (err instanceof DashboardApiError) {
        setPredError({ code: err.status, message: err.detail || err.message });
      }
    } finally {
      setRegistryLoading(false);
    }
  }, []);

  const handleRunInference = useCallback(async () => {
    const trimmed = predBuildingId.trim();
    if (!trimmed) {
      setPredError({ code: 400, message: "Enter an existing building_id to run live PyTorch inference." });
      return;
    }
    setPredLoading(true);
    setPredError(null);
    setPredResult(null);
    try {
      const res = await predictWithModel({
        model_type: predModelType,
        region: predRegion,
        fold: predFold,
        building_id: trimmed,
      });
      setPredResult(res);
    } catch (err) {
      if (err instanceof DashboardApiError) {
        setPredError({ code: err.status, message: err.detail || err.message });
      } else {
        setPredError({
          code: null,
          message: err instanceof Error ? err.message : "Inference failed.",
        });
      }
    } finally {
      setPredLoading(false);
    }
  }, [predBuildingId, predModelType, predRegion, predFold]);

  const handleLoadPredictions = useCallback(async () => {
    setRecordsLoading(true);
    setRecordsError(null);
    try {
      const res = await fetchBuildings({
        region: selectedRegion === "all" ? undefined : selectedRegion,
        disagreement: onlyDisagreement ? true : undefined,
        limit: 25,
      });
      setRecords(res.items);
    } catch (err) {
      if (err instanceof DashboardApiError) {
        setRecordsError({ code: err.status, message: err.detail || err.message });
      } else {
        setRecordsError({
          code: null,
          message: err instanceof Error ? err.message : "Failed to load model predictions.",
        });
      }
    } finally {
      setRecordsLoading(false);
    }
  }, [selectedRegion, onlyDisagreement]);

  const metricBarOption = useMemo<EChartsOption>(() => ({
    tooltip: { trigger: "axis" },
    legend: { top: 0, textStyle: { color: isDark ? "#cbd5e1" : "#334155" } },
    grid: { left: 48, right: 20, top: 38, bottom: 28 },
    xAxis: {
      type: "category",
      data: ["Macro-F1", "Balanced Acc.", "Accuracy"],
      axisLabel: { color: isDark ? "#9bb0ca" : "#475569" },
    },
    yAxis: {
      type: "value",
      max: 100,
      axisLabel: { color: isDark ? "#9bb0ca" : "#475569", formatter: "{value}%" },
      splitLine: { lineStyle: { color: isDark ? "rgba(148,163,184,0.12)" : "#e2e8f0" } },
    },
    series: [
      {
        name: "MLP Baseline",
        type: "bar",
        data: [
          Number(((mlp?.macro_f1 ?? 0) * 100).toFixed(2)),
          Number(((mlp?.balanced_accuracy ?? 0) * 100).toFixed(2)),
          Number(((mlp?.accuracy ?? 0) * 100).toFixed(2)),
        ],
        itemStyle: { color: isDark ? "#818cf8" : "#4f46e5" },
      },
      {
        name: "Spatial GCN",
        type: "bar",
        data: [
          Number(((gcn?.macro_f1 ?? 0) * 100).toFixed(2)),
          Number(((gcn?.balanced_accuracy ?? 0) * 100).toFixed(2)),
          Number(((gcn?.accuracy ?? 0) * 100).toFixed(2)),
        ],
        itemStyle: { color: isDark ? "#22d3ee" : "#0891b2" },
      },
    ],
  }), [mlp, gcn, isDark]);

  const activeMetrics = matrixModel === "gcn" ? gcn : mlp;
  const confusionOption = useMemo<EChartsOption | null>(() => {
    const cm = activeMetrics?.confusion_matrix;
    if (!cm || cm.length === 0) return null;
    const labels = (activeMetrics?.confusion_matrix_labels ?? [1, 2, 3, 4]).map((l) => `C${l}`);
    const pts: [number, number, number][] = [];
    let maxVal = 1;
    cm.forEach((row, r) => {
      row.forEach((val, c) => {
        pts.push([c, r, val]);
        if (val > maxVal) maxVal = val;
      });
    });
    return {
      tooltip: { position: "top" },
      grid: { left: 48, right: 20, top: 18, bottom: 44 },
      xAxis: { type: "category", name: "Predicted", data: labels },
      yAxis: { type: "category", name: "Observed", data: labels },
      visualMap: {
        min: 0,
        max: maxVal,
        orient: "horizontal",
        left: "center",
        bottom: 0,
        inRange: { color: isDark ? ["#0f172a", "#0891b2", "#22d3ee"] : ["#e0f2fe", "#0284c7", "#0f4c81"] },
      },
      series: [{ type: "heatmap", data: pts, label: { show: true } }],
    };
  }, [activeMetrics, isDark]);

  return (
    <div className="st-module">
      <header className="st-module-header">
        <div>
          <div className="st-meta-line">
            <span>WORKSPACE 07</span>
            <span className="st-meta-sep">·</span>
            <span>OUT-OF-FOLD SPATIAL CV</span>
            <span className="st-meta-sep">·</span>
            <span>MLP VS. GCN</span>
          </div>
          <h1 className="st-module-title">Model Intelligence</h1>
          <p className="st-module-desc">
            Compare model architectures, class-wise precision/recall/F1,
            confusion matrices, and prediction uncertainty. Reported metrics
            reflect out-of-fold spatial cross-validation returned verbatim by
            the backend—never fabricated.
          </p>
        </div>

        <div className="st-module-actions">
          <span className={`st-inline-status ${apiOnline ? "is-online" : "is-warn"}`}>
            {apiOnline ? "● Live Metrics" : "▲ Awaiting Backend"}
          </span>
          <button
            type="button"
            className="st-btn-ghost"
            disabled={!mlp && !gcn}
            onClick={() =>
              exportJsonFile("seismotwin_model_metrics.json", {
                source: "/api/v1/overview",
                validation_protocol: "out-of-fold spatial cross-validation",
                mlp,
                gcn,
                uncertainty,
              })
            }
          >
            <Download size={14} aria-hidden="true" />
            <span>Export Metrics</span>
          </button>
        </div>
      </header>

      {apiError && (
        <ErrorBanner statusCode={apiStatusCode} message={apiError} onRetry={onRetry} />
      )}

      <div className="st-grid-4">
        <div className="st-card">
          <span className="st-kpi-label">MLP MACRO-F1</span>
          <strong className="st-kpi-value">{formatPercent(mlp?.macro_f1, 2)}</strong>
          <small className="st-card-sub">Bal. Acc {formatPercent(mlp?.balanced_accuracy, 1)}</small>
        </div>
        <div className="st-card">
          <span className="st-kpi-label">GCN MACRO-F1</span>
          <strong className="st-kpi-value">{formatPercent(gcn?.macro_f1, 2)}</strong>
          <small className="st-card-sub">Bal. Acc {formatPercent(gcn?.balanced_accuracy, 1)}</small>
        </div>
        <div className="st-card">
          <span className="st-kpi-label">MEAN ENTROPY</span>
          <strong className="st-kpi-value">{formatDecimal(uncertainty?.mean_normalized_entropy, 3)}</strong>
          <small className="st-card-sub">Normalized [0, 1] uncertainty</small>
        </div>
        <div className="st-card">
          <span className="st-kpi-label">DISAGREEMENT COUNT</span>
          <strong className="st-kpi-value">{formatCount(uncertainty?.model_disagreement_count)}</strong>
          <small className="st-card-sub">MLP ≠ GCN predicted class</small>
        </div>
      </div>

      <div className="st-grid-2">
        <div className="st-card">
          <div className="st-card-head">
            <div>
              <h2 className="st-card-title">Aggregate Model Comparison</h2>
              <p className="st-card-sub">Out-of-fold spatial cross-validation scores</p>
            </div>
            <BrainCircuit size={16} aria-hidden="true" />
          </div>
          {mlp || gcn ? (
            <EChartSurface
              option={metricBarOption}
              height={265}
              theme={theme}
              ariaLabel="MLP versus GCN aggregate validation metrics chart"
            />
          ) : (
            <EmptyState
              title="Model comparison unavailable"
              description="Connect the FastAPI backend to load live MLP and GCN scores from /api/v1/overview."
            />
          )}
        </div>

        <div className="st-card">
          <div className="st-card-head">
            <div>
              <h2 className="st-card-title">Confusion Matrix</h2>
              <p className="st-card-sub">Observed vs. predicted damage_lev</p>
            </div>
            <div className="st-segmented">
              <button
                type="button"
                className={matrixModel === "gcn" ? "active" : ""}
                onClick={() => setMatrixModel("gcn")}
              >
                GCN
              </button>
              <button
                type="button"
                className={matrixModel === "mlp" ? "active" : ""}
                onClick={() => setMatrixModel("mlp")}
              >
                MLP
              </button>
            </div>
          </div>
          {confusionOption ? (
            <EChartSurface
              option={confusionOption}
              height={265}
              theme={theme}
              ariaLabel={`${matrixModel.toUpperCase()} confusion matrix heatmap`}
            />
          ) : (
            <EmptyState
              title="Confusion matrix not returned"
              description="No confusion matrix payload is currently supplied by /api/v1/overview."
            />
          )}
        </div>
      </div>

      <div className="st-card">
        <div className="st-card-head">
          <div>
            <h2 className="st-card-title">Class-Wise Performance Breakdown</h2>
            <p className="st-card-sub">Distinguishes precision, recall, F1, and class support</p>
          </div>
        </div>
        {(gcn?.class_metrics?.length ?? 0) > 0 ? (
          <div className="st-table-wrap">
            <table className="st-table">
              <thead>
                <tr>
                  <th>Class</th>
                  <th>Support</th>
                  <th>MLP Prec</th>
                  <th>MLP Rec</th>
                  <th>MLP F1</th>
                  <th>GCN Prec</th>
                  <th>GCN Rec</th>
                  <th>GCN F1</th>
                </tr>
              </thead>
              <tbody>
                {(gcn?.class_metrics ?? []).map((gc) => {
                  const mc = mlp?.class_metrics.find((m) => m.damage_class === gc.damage_class);
                  return (
                    <tr key={gc.damage_class}>
                      <td>Class {gc.damage_class}</td>
                      <td>{formatCount(gc.support)}</td>
                      <td>{formatPercent(mc?.precision)}</td>
                      <td>{formatPercent(mc?.recall)}</td>
                      <td>{formatPercent(mc?.f1)}</td>
                      <td>{formatPercent(gc.precision)}</td>
                      <td>{formatPercent(gc.recall)}</td>
                      <td>{formatPercent(gc.f1)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ) : (
          <EmptyState
            title="Per-class metrics awaiting API"
            description="Class-level metrics render automatically once /api/v1/overview responds."
          />
        )}
      </div>

      <div className="st-card">
        <div className="st-card-head">
          <div>
            <h2 className="st-card-title">Prediction &amp; Disagreement Sample</h2>
            <p className="st-card-sub">Click any building to open it inside Building Intelligence 3D Twin</p>
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap" }}>
            <label style={{ display: "inline-flex", alignItems: "center", gap: 6, fontSize: "0.8rem" }}>
              <input
                type="checkbox"
                checked={onlyDisagreement}
                onChange={(e) => setOnlyDisagreement(e.target.checked)}
              />
              <span>Disagreement only</span>
            </label>
            <button
              type="button"
              className="st-btn-ghost"
              disabled={records.length === 0}
              onClick={() => exportCsvRows("model_predictions_sample.csv", records as Array<Record<string, unknown>>)}
            >
              <Download size={14} aria-hidden="true" />
              <span>CSV</span>
            </button>
            <button
              type="button"
              className="st-btn-primary"
              disabled={recordsLoading}
              onClick={() => void handleLoadPredictions()}
            >
              <RefreshCw size={14} className={recordsLoading ? "spin" : ""} aria-hidden="true" />
              <span>{recordsLoading ? "Loading…" : "Load Sample"}</span>
            </button>
          </div>
        </div>

        {recordsError && (
          <ErrorBanner statusCode={recordsError.code} message={recordsError.message} onRetry={() => void handleLoadPredictions()} />
        )}

        {records.length === 0 ? (
          <EmptyState
            title="Prediction rows not loaded"
            description="Query /api/v1/buildings to inspect per-building MLP vs. GCN predictions and normalized entropy."
          />
        ) : (
          <div className="st-table-wrap">
            <table className="st-table">
              <thead>
                <tr>
                  <th>building_id</th>
                  <th>Region</th>
                  <th>Observed</th>
                  <th>MLP</th>
                  <th>GCN</th>
                  <th>Entropy</th>
                  <th>Twin</th>
                </tr>
              </thead>
              <tbody>
                {records.map((r, idx) => (
                  <tr key={String(r.building_id ?? idx)}>
                    <td><code>{String(r.building_id ?? "—")}</code></td>
                    <td>{formatRegionName(String(r.region ?? ""))}</td>
                    <td>{String(r.damage_lev ?? r.damage_class ?? "—")}</td>
                    <td>{String(r.mlp_prediction ?? "—")}</td>
                    <td>{String(r.gcn_prediction ?? "—")}</td>
                    <td>{formatDecimal(r.normalized_entropy ?? r.entropy, 3)}</td>
                    <td>
                      <button
                        type="button"
                        className="st-link-btn"
                        onClick={() => {
                          onSelectBuilding(String(r.building_id), r);
                          onNavigatePage("buildings");
                        }}
                      >
                        Inspect 3D
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <div className="st-card">
        <div className="st-card-head">
          <div>
            <h2 className="st-card-title">Model Registry &amp; Live PyTorch Inference</h2>
            <p className="st-card-sub">
              Load saved checkpoints from <code>/api/v1/models/registry</code> and run live forward passes via <code>POST /api/v1/models/predict</code>
            </p>
          </div>
          <button
            type="button"
            className="st-btn-ghost"
            disabled={registryLoading}
            onClick={() => void handleLoadRegistry()}
          >
            <RefreshCw size={14} className={registryLoading ? "spin" : ""} aria-hidden="true" />
            <span>{registryLoading ? "Loading…" : "Load Registry"}</span>
          </button>
        </div>

        {registry && (
          <div className="st-meta-line" style={{ marginBottom: 12 }}>
            {registry.models.map((m) => (
              <span key={m.id}>
                <strong>{m.name}:</strong> {m.checkpoints_count} checkpoints
                <span className="st-meta-sep" style={{ margin: "0 8px" }}>·</span>
              </span>
            ))}
            <span>Features: {registry.feature_order.join(", ")}</span>
          </div>
        )}

        <div className="st-control-bar" style={{ marginBottom: 12 }}>
          <label className="st-field">
            Model
            <select
              className="st-select"
              value={predModelType}
              onChange={(e) => setPredModelType(e.target.value as "mlp" | "gcn")}
            >
              <option value="mlp">SpatialMLP</option>
              <option value="gcn">SeismoGCN (2-hop 50m graph)</option>
            </select>
          </label>
          <label className="st-field">
            Checkpoint Region
            <select
              className="st-select"
              value={predRegion}
              onChange={(e) => setPredRegion(e.target.value as "antakya" | "jindires" | "nurdagi")}
            >
              <option value="antakya">Antakya</option>
              <option value="jindires">Jindires</option>
              <option value="nurdagi">Nurdagi</option>
            </select>
          </label>
          <label className="st-field">
            Fold
            <select
              className="st-select"
              value={predFold}
              onChange={(e) => setPredFold(Number(e.target.value))}
            >
              {[1, 2, 3, 4, 5].map((f) => (
                <option key={f} value={f}>Fold {f}</option>
              ))}
            </select>
          </label>
          <label className="st-field" style={{ minWidth: 180 }}>
            building_id
            <input
              type="text"
              className="st-input"
              placeholder="e.g. from table below"
              value={predBuildingId}
              onChange={(e) => setPredBuildingId(e.target.value)}
            />
          </label>
          <button
            type="button"
            className="st-btn-primary"
            disabled={predLoading || !apiOnline}
            onClick={() => void handleRunInference()}
          >
            <BrainCircuit size={14} aria-hidden="true" />
            <span>{predLoading ? "Running…" : "Predict"}</span>
          </button>
        </div>

        {predError && (
          <ErrorBanner statusCode={predError.code} message={predError.message} />
        )}

        {predResult && (
          <div style={{ fontSize: "0.85rem", lineHeight: 1.6 }}>
            <div className="st-meta-line">
              <strong>Checkpoint:</strong> <code>{predResult.checkpoint}</code>
              <span className="st-meta-sep">·</span>
              <strong>Predicted Class:</strong> {predResult.predicted_class}
              <span className="st-meta-sep">·</span>
              <strong>Observed:</strong> {predResult.observed_damage_lev ?? "—"}
              <span className="st-meta-sep">·</span>
              <strong>Confidence:</strong> {formatPercent(predResult.confidence)}
              <span className="st-meta-sep">·</span>
              <strong>Norm. Entropy:</strong> {formatDecimal(predResult.normalized_entropy, 3)}
              <span className="st-meta-sep">·</span>
              <strong>Subgraph Nodes:</strong> {predResult.subgraph_nodes}
            </div>
            <div className="st-meta-line" style={{ marginTop: 4 }}>
              {Object.entries(predResult.probabilities).map(([k, v]) => (
                <span key={k}>
                  <strong>{k}:</strong> {formatPercent(v)}
                  <span className="st-meta-sep" style={{ margin: "0 6px" }}>·</span>
                </span>
              ))}
            </div>
          </div>
        )}
      </div>

      <div className="st-disclaimer">
        <ShieldAlert size={16} aria-hidden="true" />
        <span>
          Always distinguish out-of-fold validation scores from final held-out
          field audits. High-disagreement predictions represent priority human
          review candidates, not confirmed structural failures.
        </span>
      </div>
    </div>
  );
}

export default ModelIntelligence;
