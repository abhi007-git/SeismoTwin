import { lazy, Suspense, useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { EChartsOption } from "echarts";
import { Box, Download, FileText, RefreshCw, Search, ShieldAlert, Sparkles } from "lucide-react";
import type { AssessTab } from "../config/navigation";
import { getChartThemeTokens } from "../config/themeTokens";
import {
  DashboardApiError,
  explainBuildingPrediction,
  fetchBuildingDetail,
  fetchBuildingNeighbors,
  fetchBuildings,
  fetchGraphSummary,
  formatCount,
  formatDecimal,
  formatRegionName,
} from "../services/dashboardApi";
import type {
  BuildingExplanationResponse,
  BuildingRecord,
  GraphNeighborsResponse,
  GraphSummaryResponse,
  StudyRegionFilter,
  ThemeMode,
} from "../types/dashboard";
import type { DamageClassLevel } from "../components/three/BuildingTwin3D";
import { ChartCard } from "../components/ui/ChartCard";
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

const BuildingTwin3D = lazy(() => import("../components/three/BuildingTwin3D"));

interface AssessPageProps {
  theme: ThemeMode;
  activeTab: AssessTab;
  onChangeTab: (tab: AssessTab) => void;
  selectedRegion: StudyRegionFilter;
  onChangeRegion: (r: StudyRegionFilter) => void;
  selectedBuildingId: string;
  selectedBuildingRecord: BuildingRecord | null;
  onSelectBuilding: (id: string, record: BuildingRecord | null) => void;
  apiOnline: boolean;
}

function toDamageLevel(raw: unknown): DamageClassLevel {
  const n = Number(raw);
  return n === 1 || n === 2 || n === 3 || n === 4 ? n : 2;
}

export function AssessPage({
  theme,
  activeTab,
  onChangeTab,
  selectedRegion,
  onChangeRegion,
  selectedBuildingId,
  selectedBuildingRecord,
  onSelectBuilding,
  apiOnline,
}: AssessPageProps) {
  const ct = useMemo(() => getChartThemeTokens(theme), [theme]);

  // Building record tab state
  const [lookupInput, setLookupInput] = useState(selectedBuildingId);
  const [lookupLoading, setLookupLoading] = useState(false);
  const [lookupError, setLookupError] = useState<string>("");
  const [show3D, setShow3D] = useState(false);

  // Building-level explainability state (Enhancement 1)
  const [explainFold, setExplainFold] = useState<number>(1);
  const [explanation, setExplanation] = useState<BuildingExplanationResponse | null>(null);
  const [explainLoading, setExplainLoading] = useState(false);
  const [explainError, setExplainError] = useState("");

  // Predictions table tab state
  const [predRows, setPredRows] = useState<BuildingRecord[]>([]);
  const [predTotal, setPredTotal] = useState<number | null>(null);
  const [damageFilter, setDamageFilter] = useState<string>("");
  const [onlyDisagreement, setOnlyDisagreement] = useState(false);
  const [predLoading, setPredLoading] = useState(false);
  const [predError, setPredError] = useState<{ code: number | null; message: string } | null>(null);

  // Spatial context tab state
  const [graphSummary, setGraphSummary] = useState<GraphSummaryResponse | null>(null);
  const [ego, setEgo] = useState<GraphNeighborsResponse | null>(null);
  const [netLoading, setNetLoading] = useState(false);
  const [netError, setNetError] = useState<{ code: number | null; message: string } | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  // Track lookup input derived from selection when user isn't typing a different ID
  const [prevSelId, setPrevSelId] = useState(selectedBuildingId);
  if (selectedBuildingId !== prevSelId) {
    setPrevSelId(selectedBuildingId);
    setLookupInput(selectedBuildingId);
  }

  // Auto-load record when navigated with a building ID (e.g. from Prioritise or ?buildingId=...)
  const autoLoadedRef = useRef("");
  useEffect(() => {
    if (
      selectedBuildingId &&
      !selectedBuildingRecord &&
      apiOnline &&
      autoLoadedRef.current !== selectedBuildingId
    ) {
      autoLoadedRef.current = selectedBuildingId;
      void fetchBuildingDetail(selectedBuildingId)
        .then((rec) => onSelectBuilding(String(rec.building_id), rec))
        .catch(() => {});
    }
  }, [selectedBuildingId, selectedBuildingRecord, apiOnline, onSelectBuilding]);

  const handleLookup = useCallback(
    async (id: string) => {
      const trimmed = id.trim();
      if (!trimmed) return;
      setLookupLoading(true);
      setLookupError("");
      try {
        const rec = await fetchBuildingDetail(trimmed);
        onSelectBuilding(String(rec.building_id), rec);
      } catch (err) {
        setLookupError(err instanceof Error ? err.message : "Building not found.");
      } finally {
        setLookupLoading(false);
      }
    },
    [onSelectBuilding],
  );

  const handleLoadPredictions = useCallback(async () => {
    setPredLoading(true);
    setPredError(null);
    try {
      const res = await fetchBuildings({
        region: selectedRegion === "all" ? undefined : selectedRegion,
        damage_class: damageFilter || undefined,
        disagreement: onlyDisagreement ? true : undefined,
        limit: 40,
        offset: 0,
      });
      setPredRows(res.items);
      setPredTotal(res.total ?? res.items.length);
    } catch (err) {
      if (err instanceof DashboardApiError) setPredError({ code: err.status, message: err.detail });
      else setPredError({ code: null, message: err instanceof Error ? err.message : "Failed to load buildings." });
    } finally {
      setPredLoading(false);
    }
  }, [selectedRegion, damageFilter, onlyDisagreement]);

  const handleLoadNetwork = useCallback(async () => {
    setNetLoading(true);
    setNetError(null);
    try {
      const summary = await fetchGraphSummary();
      setGraphSummary(summary);
      if (selectedBuildingId) {
        const neighbors = await fetchBuildingNeighbors(selectedBuildingId, { hops: 1, limit: 80 }).catch(() => null);
        setEgo(neighbors);
      }
    } catch (err) {
      if (err instanceof DashboardApiError) setNetError({ code: err.status, message: err.detail });
      else setNetError({ code: null, message: err instanceof Error ? err.message : "Failed to load graph." });
    } finally {
      setNetLoading(false);
    }
  }, [selectedBuildingId]);

  const autoPredRef = useRef(false);
  const autoNetRef = useRef(false);
  useEffect(() => {
    if (!apiOnline) return;
    if (activeTab === "predictions" && !autoPredRef.current) {
      autoPredRef.current = true;
      void handleLoadPredictions();
    }
    if (activeTab === "network" && !autoNetRef.current) {
      autoNetRef.current = true;
      void handleLoadNetwork();
    }
  }, [activeTab, apiOnline, handleLoadPredictions, handleLoadNetwork]);

  // Draw ego-network canvas cleanly when ego data updates
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || !ego) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    const dpr = window.devicePixelRatio || 1;
    const w = canvas.clientWidth || 480;
    const h = canvas.clientHeight || 320;
    canvas.width = w * dpr;
    canvas.height = h * dpr;
    ctx.scale(dpr, dpr);
    ctx.clearRect(0, 0, w, h);

    const cx = w / 2;
    const cy = h / 2;
    const radius = Math.min(w, h) * 0.36;
    const others = ego.nodes.filter((n) => n.building_id !== ego.center_building_id);
    const posMap = new Map<string, { x: number; y: number }>();
    posMap.set(ego.center_building_id, { x: cx, y: cy });
    others.forEach((n, idx) => {
      const angle = (idx / Math.max(others.length, 1)) * Math.PI * 2 - Math.PI / 2;
      posMap.set(n.building_id, { x: cx + Math.cos(angle) * radius, y: cy + Math.sin(angle) * radius });
    });

    ctx.strokeStyle = theme === "dark" ? "rgba(148,163,184,0.32)" : "rgba(71,85,105,0.28)";
    ctx.lineWidth = 1.2;
    ego.edges.forEach((e) => {
      const a = posMap.get(e.source);
      const b = posMap.get(e.target);
      if (a && b) {
        ctx.beginPath();
        ctx.moveTo(a.x, a.y);
        ctx.lineTo(b.x, b.y);
        ctx.stroke();
      }
    });

    ego.nodes.forEach((n) => {
      const p = posMap.get(n.building_id);
      if (!p) return;
      const isCenter = n.building_id === ego.center_building_id;
      const sevKey = String(n.damage_lev ?? "") as "1" | "2" | "3" | "4";
      ctx.beginPath();
      ctx.arc(p.x, p.y, isCenter ? 9 : 5.5, 0, Math.PI * 2);
      ctx.fillStyle = ct.severity[sevKey] ?? ct.severity.unknown;
      ctx.fill();
      if (isCenter) {
        ctx.lineWidth = 2.5;
        ctx.strokeStyle = ct.tooltipText;
        ctx.stroke();
      }
    });
  }, [ego, theme, ct]);

  const probChartOption = useMemo<EChartsOption | null>(() => {
    const probs = selectedBuildingRecord?.class_probabilities;
    if (!probs?.mlp || !probs?.gcn) return null;
    const classes = ["class_1", "class_2", "class_3", "class_4"];
    return {
      tooltip: {
        trigger: "axis",
        axisPointer: { type: "shadow" },
        backgroundColor: ct.tooltipBg,
        borderColor: ct.tooltipBorder,
        textStyle: { color: ct.tooltipText },
        valueFormatter: (v) => `${v}%`,
      },
      legend: { top: 0, textStyle: { color: ct.axisText } },
      grid: { left: 48, right: 16, top: 34, bottom: 28 },
      xAxis: {
        type: "category",
        data: ["Class 1", "Class 2", "Class 3", "Class 4"],
        axisLabel: { color: ct.axisText },
      },
      yAxis: {
        type: "value",
        max: 100,
        axisLabel: { color: ct.axisText, formatter: "{value}%" },
        splitLine: { lineStyle: { color: ct.splitLine, type: "dashed" } },
      },
      series: [
        {
          name: "MLP",
          type: "bar",
          data: classes.map((k) => Number(((Number(probs.mlp?.[k] ?? 0)) * 100).toFixed(1))),
          itemStyle: { color: ct.modelMlp, borderRadius: [4, 4, 0, 0] },
        },
        {
          name: "GCN",
          type: "bar",
          data: classes.map((k) => Number(((Number(probs.gcn?.[k] ?? 0)) * 100).toFixed(1))),
          itemStyle: { color: ct.modelGcn, borderRadius: [4, 4, 0, 0] },
        },
      ],
    };
  }, [selectedBuildingRecord, ct]);

  const loadExplanation = useCallback(async (bid: string, foldNum: number, reg?: string) => {
    setExplainLoading(true);
    setExplainError("");
    try {
      const res = await explainBuildingPrediction({ building_id: bid, fold: foldNum, region: reg });
      setExplanation(res);
    } catch (err) {
      setExplainError(err instanceof Error ? err.message : "Could not compute feature sensitivity explanation.");
      setExplanation(null);
    } finally {
      setExplainLoading(false);
    }
  }, []);

  const explainedKeyRef = useRef("");
  useEffect(() => {
    if (!selectedBuildingRecord?.building_id || !apiOnline) return;
    const bid = String(selectedBuildingRecord.building_id);
    const key = `${bid}:${explainFold}`;
    if (explainedKeyRef.current === key) return;
    explainedKeyRef.current = key;
    void loadExplanation(bid, explainFold, String(selectedBuildingRecord.region ?? "").toLowerCase() || undefined);
  }, [selectedBuildingRecord, explainFold, apiOnline, loadExplanation]);

  const explainChartOption = useMemo<EChartsOption | null>(() => {
    if (!explanation?.contributions?.length) return null;
    const rows = [...explanation.contributions].reverse();
    return {
      tooltip: {
        trigger: "axis",
        axisPointer: { type: "shadow" },
        backgroundColor: ct.tooltipBg,
        borderColor: ct.tooltipBorder,
        textStyle: { color: ct.tooltipText },
        valueFormatter: (v) => `${Number(v) >= 0 ? "+" : ""}${v} pp`,
      },
      grid: { left: 155, right: 24, top: 14, bottom: 28 },
      xAxis: {
        type: "value",
        name: "ΔP (pp)",
        nameTextStyle: { color: ct.axisText, fontSize: 11 },
        axisLabel: { color: ct.axisText, formatter: "{value}" },
        splitLine: { lineStyle: { color: ct.splitLine, type: "dashed" } },
      },
      yAxis: {
        type: "category",
        data: rows.map((r) => r.label),
        axisLabel: { color: ct.axisText, fontSize: 11 },
      },
      series: [
        {
          name: "Effect on predicted class",
          type: "bar",
          data: rows.map((r) => {
            const pp = Number((r.delta_prob_vs_mean * 100).toFixed(2));
            return {
              value: pp,
              itemStyle: {
                color: pp >= 0 ? "#0f766e" : "#d97706",
                borderRadius: pp >= 0 ? [0, 4, 4, 0] : [4, 0, 0, 4],
              },
            };
          }),
        },
      ],
    };
  }, [explanation, ct]);

  const handleExportBuildingPdf = useCallback(() => {
    if (!selectedBuildingRecord) return;
    const rec = selectedBuildingRecord;
    const bid = String(rec.building_id);
    openPrintableReport({
      reportType: "Individual Building Assessment",
      title: `Building ${bid}`,
      subtitle: `${formatRegionName(String(rec.region ?? ""))} · Damage intelligence, model uncertainty, and local feature sensitivity`,
      subjectId: bid,
      provenance:
        `Source: data/processed/dashboard/experiment_data/buildings_experiment_integrated.parquet` +
        (explanation ? ` & live SpatialMLP checkpoint ${explanation.checkpoint}` : ""),
      methodology:
        "Predictions reflect 5-fold spatial-block out-of-fold evaluation for SpatialMLP (tabular) and SeismoGCN (50m proximity graph). Feature sensitivity masks each input to its training-fold mean and computes exact Input × Gradient on the predicted logit.",
      assumptions: [
        "Spatial graph connects building centroids within a 50m Euclidean radius (EPSG:32637) inside each region.",
        "Feature sensitivity measures model response — not physical causation of structural collapse.",
      ],
      limitations: [
        "Displayed damage_lev labels have unresolved independent ground-truth provenance.",
        "Out-of-fold aggregate Macro-F1 is ~0.313 (MLP) / ~0.312 (GCN); treat outputs as research decision support only.",
        "Not a certified structural engineering inspection or life-safety determination.",
      ],
      sections: [
        {
          heading: "Assessment Summary",
          kv: [
            { label: "Building ID", value: bid },
            { label: "Region", value: formatRegionName(String(rec.region ?? "")) },
            { label: "Recorded Label", value: `Class ${String(rec.damage_lev ?? "—")}` },
            { label: "MLP Prediction", value: `Class ${String(rec.mlp_predicted ?? "—")}` },
            { label: "GCN Prediction", value: `Class ${String(rec.gcn_predicted ?? "—")}` },
            { label: "Models Disagree?", value: rec.disagreement ? "Yes — review candidate" : "No" },
            { label: "Normalized Entropy", value: formatDecimal(rec.normalized_entropy, 3) },
            { label: "50m Neighbor Count", value: String(rec.spatial_degree ?? "—") },
            { label: "EVSI Spatial (q=75)", value: formatDecimal(rec.voi_evsi_spatial_weighted_q75, 4) },
          ],
        },
        ...(explanation
          ? [
              {
                heading: "Plain-Language Rationale",
                paragraphs: explanation.plain_language_rationale,
              },
              {
                heading: `Local Feature Sensitivity (${explanation.checkpoint})`,
                bars: explanation.contributions.map((c) => ({
                  label: c.label,
                  value: c.delta_prob_vs_mean * 100,
                  display: `${c.delta_prob_vs_mean >= 0 ? "+" : ""}${(c.delta_prob_vs_mean * 100).toFixed(2)} pp`,
                  tone: c.delta_prob_vs_mean >= 0 ? ("teal" as const) : ("amber" as const),
                })),
                table: {
                  headers: ["Feature", "Value", "Train Mean ± SD", "z-score", "ΔP vs Mean", "Input×Grad"],
                  rows: explanation.contributions.map((c) => [
                    c.label,
                    `${c.raw_value.toFixed(2)} ${c.unit}`,
                    `${c.training_mean.toFixed(1)} ± ${c.training_std.toFixed(1)}`,
                    c.z_score.toFixed(2),
                    `${c.delta_prob_vs_mean >= 0 ? "+" : ""}${(c.delta_prob_vs_mean * 100).toFixed(2)} pp`,
                    c.input_x_gradient.toFixed(3),
                  ]),
                },
              },
            ]
          : []),
      ],
    });
  }, [selectedBuildingRecord, explanation]);

  const degHistOption = useMemo<EChartsOption>(
    () => ({
      tooltip: {
        trigger: "axis",
        backgroundColor: ct.tooltipBg,
        borderColor: ct.tooltipBorder,
        textStyle: { color: ct.tooltipText },
      },
      grid: { left: 56, right: 16, top: 18, bottom: 38 },
      xAxis: {
        type: "category",
        data: (graphSummary?.degree_histogram ?? []).map((b) => b.bucket),
        axisLabel: { color: ct.axisText },
      },
      yAxis: {
        type: "value",
        axisLabel: { color: ct.axisText },
        splitLine: { lineStyle: { color: ct.splitLine, type: "dashed" } },
      },
      series: [
        {
          name: "Buildings",
          type: "bar",
          itemStyle: { color: ct.modelGcn, borderRadius: [5, 5, 0, 0] },
          data: (graphSummary?.degree_histogram ?? []).map((b) => b.count),
        },
      ],
    }),
    [graphSummary, ct],
  );

  return (
    <div className="sx-stack">
      <PageHeader
        breadcrumb="Workspace / Assess"
        title="Assess buildings & uncertainty"
        description="Look up a building record, compare MLP and GCN predictions, filter model disagreements, and explore its 50m spatial neighborhood."
        status={<StatusPill tone={apiOnline ? "ok" : "warn"} label={selectedBuildingId ? `Selected: ${selectedBuildingId}` : apiOnline ? "Live backend" : "Offline"} />}
      />

      <div className="sx-tabs" role="tablist" aria-label="Assessment views">
        {(
          [
            { id: "record", label: "Building record" },
            { id: "predictions", label: "Predictions & disagreements" },
            { id: "network", label: "Spatial context (50m graph)" },
          ] as const
        ).map((t) => (
          <button
            key={t.id}
            type="button"
            role="tab"
            aria-selected={activeTab === t.id}
            className={`sx-tab ${activeTab === t.id ? "is-active" : ""}`}
            onClick={() => onChangeTab(t.id)}
          >
            {t.label}
          </button>
        ))}
      </div>

      {activeTab === "record" && (
        <div className="sx-stack">
          <form
            className="sx-filter-bar"
            onSubmit={(e) => {
              e.preventDefault();
              void handleLookup(lookupInput);
            }}
          >
            <label className="sx-field" style={{ flex: 1, minWidth: 220 }}>
              Building ID lookup
              <input
                type="text"
                className="sx-input"
                placeholder="Enter ID (e.g. NURDAGI_000026) or pick from Predictions tab"
                value={lookupInput}
                onChange={(e) => setLookupInput(e.target.value)}
              />
            </label>
            <button type="submit" className="sx-btn sx-btn-primary" disabled={lookupLoading}>
              <Search size={14} />
              <span>{lookupLoading ? "Loading…" : "Load record"}</span>
            </button>
            <button
              type="button"
              className="sx-btn"
              disabled={!selectedBuildingRecord}
              onClick={() => selectedBuildingRecord && exportJsonFile(`building_${selectedBuildingId}.json`, { record: selectedBuildingRecord, explanation })}
            >
              <Download size={14} />
              <span>Export JSON</span>
            </button>
            <button
              type="button"
              className="sx-btn"
              disabled={!selectedBuildingRecord}
              onClick={handleExportBuildingPdf}
            >
              <FileText size={14} />
              <span>Export Report (PDF)</span>
            </button>
          </form>

          {lookupError && <ErrorBanner message={lookupError} />}

          {!selectedBuildingRecord ? (
            <EmptyState
              title="No building selected yet"
              description="Enter a canonical building ID above, pick one from the Predictions & disagreements tab, or click a building in Explore."
            />
          ) : (
            <div className="sx-stack">
              <div className="sx-card">
                <div className="sx-card-head">
                  <div>
                    <h2 className="sx-card-title">
                      <code>{String(selectedBuildingRecord.building_id)}</code>{" "}
                      · {formatRegionName(String(selectedBuildingRecord.region ?? ""))}
                    </h2>
                    <p className="sx-card-desc">
                      Recorded label compared with out-of-fold tabular (MLP) and spatial-graph (GCN) predictions.
                    </p>
                  </div>
                  {selectedBuildingRecord.damage_lev !== undefined && (
                    <span className={`sx-sev sx-sev-${String(selectedBuildingRecord.damage_lev)}`}>
                      <span className="sx-sev-dot" />
                      Recorded Class {String(selectedBuildingRecord.damage_lev)}
                    </span>
                  )}
                </div>

                <div className="sx-kv-grid">
                  <div className="sx-kv-item">
                    <span>MLP prediction</span>
                    <strong>Class {String(selectedBuildingRecord.mlp_predicted ?? "—")}</strong>
                  </div>
                  <div className="sx-kv-item">
                    <span>GCN prediction</span>
                    <strong>Class {String(selectedBuildingRecord.gcn_predicted ?? "—")}</strong>
                  </div>
                  <div className="sx-kv-item">
                    <span>
                      Normalized entropy
                      <MethodTooltip
                        term="Uncertainty (normalized entropy)"
                        plain="How unsure the model is about its prediction: 0 means confident, 1 means evenly split across all 4 classes."
                        technical="H_norm = -Σ p_k ln(p_k) / ln(4), averaged over MLP and GCN class probabilities."
                      />
                    </span>
                    <strong>{formatDecimal(selectedBuildingRecord.normalized_entropy, 3)}</strong>
                  </div>
                  <div className="sx-kv-item">
                    <span>Models disagree?</span>
                    <strong>{selectedBuildingRecord.disagreement ? "Yes — review candidate" : "No"}</strong>
                  </div>
                  <div className="sx-kv-item">
                    <span>
                      50m neighbor count
                      <MethodTooltip
                        term="Nearby connections"
                        plain="Number of neighboring building centroids within a 50m radius inside the same region."
                        technical="Degree in the undirected EPSG:32637 proximity graph (not a road or structural network)."
                      />
                    </span>
                    <strong>{selectedBuildingRecord.spatial_degree ?? "—"}</strong>
                  </div>
                </div>
              </div>

              {probChartOption && (
                <ChartCard
                  title="How confident are MLP and GCN across each damage class?"
                  interpretation="Wider disagreement or flatter bars indicate higher prediction uncertainty, making this building a stronger candidate for human review."
                  unit="% probability"
                >
                  <EChartSurface option={probChartOption} height={240} theme={theme} ariaLabel="MLP vs GCN class probability comparison chart" />
                </ChartCard>
              )}

              {/* Enhancement 1: Live Building-Level Explainability */}
              <section className="sx-card sx-stack" style={{ gap: 14 }}>
                <div className="sx-card-head" style={{ marginBottom: 0 }}>
                  <div>
                    <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
                      <Sparkles size={16} aria-hidden="true" style={{ color: "var(--st-accent-primary)" }} />
                      <h2 className="sx-card-title">Why did the model predict this class?</h2>
                      <EvidenceBadge status="model" labelOverride="Local sensitivity" />
                    </div>
                    <p className="sx-card-desc">
                      Computed live on saved SpatialMLP checkpoint weights using controlled mean-masking perturbation and Input × Gradient (non-causal).
                    </p>
                  </div>
                  <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                    <select
                      className="sx-select"
                      style={{ minHeight: 32, fontSize: "0.8rem" }}
                      value={explainFold}
                      onChange={(e) => setExplainFold(Number(e.target.value))}
                      aria-label="Validation fold checkpoint"
                    >
                      {[1, 2, 3, 4, 5].map((f) => (
                        <option key={f} value={f}>Fold {f}</option>
                      ))}
                    </select>
                    <button
                      type="button"
                      className="sx-btn"
                      style={{ minHeight: 32 }}
                      disabled={explainLoading}
                      onClick={() => {
                        explainedKeyRef.current = `${String(selectedBuildingRecord.building_id)}:${explainFold}`;
                        void loadExplanation(String(selectedBuildingRecord.building_id), explainFold, String(selectedBuildingRecord.region ?? "").toLowerCase() || undefined);
                      }}
                    >
                      <RefreshCw size={13} className={explainLoading ? "spin" : ""} />
                      <span>{explainLoading ? "Computing…" : "Recompute"}</span>
                    </button>
                  </div>
                </div>

                {explainError && <ErrorBanner message={explainError} />}

                {explanation && (
                  <>
                    <ul className="sx-rationale-list">
                      {explanation.plain_language_rationale.map((line, i) => (
                        <li key={i}>{line}</li>
                      ))}
                    </ul>

                    {explainChartOption && (
                      <EChartSurface
                        option={explainChartOption}
                        height={215}
                        theme={theme}
                        ariaLabel="Horizontal diverging bar chart of feature sensitivity in percentage points"
                      />
                    )}

                    <DisclosurePanel title="Exact sensitivity & Input × Gradient table" summary={explanation.checkpoint}>
                      <div className="sx-table-wrap">
                        <table className="sx-table">
                          <thead>
                            <tr>
                              <th>Feature</th>
                              <th>Building value</th>
                              <th>Train Mean ± SD</th>
                              <th>z-score</th>
                              <th>ΔP vs Mean</th>
                              <th>Input × Grad</th>
                              <th>±1 SD shift</th>
                            </tr>
                          </thead>
                          <tbody>
                            {explanation.contributions.map((c) => (
                              <tr key={c.feature}>
                                <td><strong>{c.label}</strong></td>
                                <td className="sx-mono">{c.raw_value.toFixed(2)} {c.unit}</td>
                                <td className="sx-mono">{c.training_mean.toFixed(1)} ± {c.training_std.toFixed(1)}</td>
                                <td className="sx-mono">{c.z_score.toFixed(2)}</td>
                                <td className="sx-mono" style={{ color: c.delta_prob_vs_mean >= 0 ? "var(--st-status-ok)" : "var(--st-status-warn)" }}>
                                  {c.delta_prob_vs_mean >= 0 ? "+" : ""}{(c.delta_prob_vs_mean * 100).toFixed(2)} pp
                                </td>
                                <td className="sx-mono">{c.input_x_gradient.toFixed(3)}</td>
                                <td className="sx-mono">
                                  {(c.sensitivity_plus_1sd * 100).toFixed(1)} / {(c.sensitivity_minus_1sd * 100).toFixed(1)} pp
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                      <p style={{ fontSize: "0.78rem", color: "var(--st-text-muted)", margin: "10px 0 0" }}>
                        {explanation.warnings.join(" ")}
                      </p>
                    </DisclosurePanel>
                  </>
                )}
              </section>

              <DisclosurePanel title="Technical site & hazard features" summary="dem_raw, epicenter_raw, fault_raw, lithology_raw, pgv_raw, VOI">
                <div className="sx-kv-grid">
                  {[
                    ["Latitude", formatDecimal(selectedBuildingRecord.latitude, 6)],
                    ["Longitude", formatDecimal(selectedBuildingRecord.longitude, 6)],
                    ["DEM elevation (dem_raw)", formatDecimal(selectedBuildingRecord.dem_raw, 2)],
                    ["Epicenter dist. (epicenter_raw)", formatDecimal(selectedBuildingRecord.epicenter_raw, 2)],
                    ["Fault dist. (fault_raw)", formatDecimal(selectedBuildingRecord.fault_raw, 2)],
                    ["Lithology (lithology_raw)", String(selectedBuildingRecord.lithology_raw ?? "—")],
                    ["PGV (pgv_raw)", formatDecimal(selectedBuildingRecord.pgv_raw, 3)],
                    ["EVSI unweighted (q=75)", formatDecimal(selectedBuildingRecord.voi_evsi_unweighted_q75, 4)],
                    ["EVSI spatial (q=75)", formatDecimal(selectedBuildingRecord.voi_evsi_spatial_weighted_q75, 4)],
                  ].map(([k, v]) => (
                    <div key={k} className="sx-kv-item">
                      <span>{k}</span>
                      <strong>{v}</strong>
                    </div>
                  ))}
                </div>
              </DisclosurePanel>

              <div className="sx-card">
                <div className="sx-card-head">
                  <div>
                    <h2 className="sx-card-title">Illustrative 3D structural preview (optional)</h2>
                    <p className="sx-card-desc">
                      Lazy-loaded on demand so Three.js never slows down ordinary pages. Geometry is illustrative, not a measured structural CAD model.
                    </p>
                  </div>
                  <button type="button" className="sx-btn" onClick={() => setShow3D((v) => !v)}>
                    <Box size={14} />
                    <span>{show3D ? "Hide 3D preview" : "Load 3D preview"}</span>
                  </button>
                </div>
                {show3D && (
                  <Suspense fallback={<p style={{ color: "var(--st-text-muted)" }}>Loading 3D viewer…</p>}>
                    <div style={{ height: 420, borderRadius: 10, overflow: "hidden", border: "1px solid var(--st-border-subtle)" }}>
                      <BuildingTwin3D
                        buildingLabel={`Building ${String(selectedBuildingRecord.building_id)}`}
                        floors={5}
                        widthM={14}
                        depthM={11}
                        damageLevel={toDamageLevel(selectedBuildingRecord.damage_lev)}
                        theme={theme}
                        isEstimatedGeometry
                      />
                    </div>
                  </Suspense>
                )}
              </div>

              <div className="sx-notice">
                <ShieldAlert size={16} />
                <span>
                  {selectedBuildingRecord.qualification ??
                    "Displayed damage labels are the supplied damage_lev categories; independent ground-truth provenance has not been established."}
                </span>
              </div>
            </div>
          )}
        </div>
      )}

      {activeTab === "predictions" && (
        <div className="sx-stack">
          <div className="sx-filter-bar">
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
              Damage class
              <select className="sx-select" value={damageFilter} onChange={(e) => setDamageFilter(e.target.value)}>
                <option value="">All classes</option>
                <option value="1">Class 1</option>
                <option value="2">Class 2</option>
                <option value="3">Class 3</option>
                <option value="4">Class 4</option>
              </select>
            </label>
            <label className="sx-checkbox">
              <input type="checkbox" checked={onlyDisagreement} onChange={(e) => setOnlyDisagreement(e.target.checked)} />
              <span>MLP/GCN disagreement only</span>
            </label>
            <div style={{ display: "flex", gap: 8, marginLeft: "auto" }}>
              <button type="button" className="sx-btn" disabled={predRows.length === 0} onClick={() => exportCsvRows("seismotwin_predictions.csv", predRows as Array<Record<string, unknown>>)}>
                <Download size={14} />
                <span>CSV</span>
              </button>
              <button type="button" className="sx-btn sx-btn-primary" disabled={predLoading} onClick={() => void handleLoadPredictions()}>
                <RefreshCw size={14} className={predLoading ? "spin" : ""} />
                <span>{predLoading ? "Loading…" : "Query buildings"}</span>
              </button>
            </div>
          </div>

          {predError && <ErrorBanner statusCode={predError.code} message={predError.message} onRetry={() => void handleLoadPredictions()} />}

          {predRows.length === 0 ? (
            <EmptyState
              title="No building rows loaded"
              description="Click Query buildings to fetch real records and disagreement flags from the FastAPI backend."
            />
          ) : (
            <div className="sx-card">
              <div className="sx-card-head">
                <h2 className="sx-card-title">
                  Showing {predRows.length} of {formatCount(predTotal)} matching buildings
                </h2>
              </div>
              <div className="sx-table-wrap">
                <table className="sx-table">
                  <thead>
                    <tr>
                      <th>Building ID</th>
                      <th>Region</th>
                      <th>Recorded</th>
                      <th>MLP</th>
                      <th>GCN</th>
                      <th>Entropy</th>
                      <th>Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {predRows.map((r) => (
                      <tr key={String(r.building_id)} className={String(r.building_id) === selectedBuildingId ? "is-selected" : ""}>
                        <td><code>{String(r.building_id)}</code></td>
                        <td>{formatRegionName(String(r.region ?? ""))}</td>
                        <td>
                          <span className={`sx-sev sx-sev-${String(r.damage_lev)}`}>
                            <span className="sx-sev-dot" />
                            Class {String(r.damage_lev ?? "—")}
                          </span>
                        </td>
                        <td className="sx-mono">Class {String(r.mlp_predicted ?? "—")}</td>
                        <td className="sx-mono">Class {String(r.gcn_predicted ?? "—")}</td>
                        <td className="sx-mono">{formatDecimal(r.normalized_entropy, 3)}</td>
                        <td>
                          <button
                            type="button"
                            className="sx-link-btn"
                            onClick={() => {
                              void handleLookup(String(r.building_id));
                              onChangeTab("record");
                            }}
                          >
                            Assess →
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}

      {activeTab === "network" && (
        <div className="sx-stack">
          <div className="sx-card">
            <div className="sx-card-head">
              <div>
                <h2 className="sx-card-title">50m spatial proximity graph</h2>
                <p className="sx-card-desc">
                  Connects building centroids within 50m Euclidean distance (EPSG:32637) inside each region—used by SeismoGCN and disruption simulations.
                </p>
              </div>
              <button type="button" className="sx-btn sx-btn-primary" disabled={netLoading} onClick={() => void handleLoadNetwork()}>
                <RefreshCw size={14} className={netLoading ? "spin" : ""} />
                <span>{netLoading ? "Loading…" : "Load graph & ego-network"}</span>
              </button>
            </div>
            {netError && <ErrorBanner statusCode={netError.code} message={netError.message} />}
            {graphSummary && (
              <div className="sx-kv-grid">
                <div className="sx-kv-item"><span>Nodes</span><strong>{formatCount(graphSummary.node_count)}</strong></div>
                <div className="sx-kv-item"><span>Undirected edges</span><strong>{formatCount(graphSummary.undirected_edges)}</strong></div>
                <div className="sx-kv-item"><span>Directed edges</span><strong>{formatCount(graphSummary.directed_edges)}</strong></div>
                <div className="sx-kv-item"><span>Isolated buildings</span><strong>{formatCount(graphSummary.isolated_nodes)}</strong></div>
                <div className="sx-kv-item"><span>Mean / max degree</span><strong>{formatDecimal(graphSummary.mean_degree, 1)} / {graphSummary.max_degree}</strong></div>
              </div>
            )}
          </div>

          <div className="sx-grid-2">
            <section className="sx-card">
              <div className="sx-card-head">
                <div>
                  <h2 className="sx-card-title">1-hop neighborhood around selected building</h2>
                  <p className="sx-card-desc">
                    {ego ? `${ego.center_building_id} has ${ego.center_degree} neighbors within 50m.` : "Select a building in Record or Explore, then click Load graph."}
                  </p>
                </div>
              </div>
              <canvas ref={canvasRef} className="sx-network-canvas" aria-label="1-hop building proximity graph canvas" />
            </section>

            <ChartCard
              title="How tightly clustered are buildings?"
              interpretation="Degree counts how many neighboring buildings lie within 50m. Higher-degree buildings sit inside dense urban blocks."
              unit="buildings"
              limitation="Proximity edges do not represent verified roads, utilities, or structural load-bearing links."
            >
              {graphSummary?.degree_histogram?.length ? (
                <EChartSurface option={degHistOption} height={320} theme={theme} ariaLabel="Degree distribution histogram of the 50m proximity graph" />
              ) : (
                <EmptyState title="Histogram not loaded" description="Click Load graph & ego-network above to query /api/v1/graph/summary." />
              )}
            </ChartCard>
          </div>
        </div>
      )}
    </div>
  );
}
