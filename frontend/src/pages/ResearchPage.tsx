import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { EChartsOption } from "echarts";
import { BookOpen, BrainCircuit, Download, FileText, RefreshCw } from "lucide-react";
import type { ResearchTab } from "../config/navigation";
import { VERIFIED_REGIONS } from "../config/regions";
import { getChartThemeTokens } from "../config/themeTokens";
import {
  DashboardApiError,
  fetchEvidenceSummary,
  fetchModelRegistry,
  fetchRobustnessExperiments,
  fetchStatisticalComparisons,
  formatCount,
  formatDecimal,
  formatPercent,
  predictWithModel,
} from "../services/dashboardApi";
import type {
  DashboardData,
  EvidenceSummaryResponse,
  ModelRegistryResponse,
  PredictResponse,
  RobustnessExperimentsResponse,
  StatisticalComparisonRecord,
  ThemeMode,
} from "../types/dashboard";
import { ChartCard } from "../components/ui/ChartCard";
import { DisclosurePanel } from "../components/ui/DisclosurePanel";
import { EChartSurface } from "../components/ui/EChartSurface";
import { EmptyState } from "../components/ui/EmptyState";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { EvidenceBadge } from "../components/ui/EvidenceBadge";
import { PageHeader } from "../components/ui/PageHeader";
import { exportMarkdownReport } from "../utils/exports";
import { openPrintableReport } from "../utils/reportGenerator";

interface ResearchPageProps {
  theme: ThemeMode;
  activeTab: ResearchTab;
  onChangeTab: (tab: ResearchTab) => void;
  data: DashboardData | null;
  apiOnline: boolean;
}

function ConfusionMatrix({
  matrix,
  title,
  theme,
}: {
  matrix: number[][];
  title: string;
  theme: ThemeMode;
}) {
  const maxVal = Math.max(1, ...matrix.flat());
  return (
    <div className="sx-stack" style={{ gap: 8 }}>
      <h3 style={{ margin: 0, fontSize: "0.9rem", fontWeight: 600 }}>{title}</h3>
      <div className="sx-cm-grid" role="table" aria-label={title}>
        <div className="sx-cm-head" role="columnheader">Act \ Pred</div>
        {[1, 2, 3, 4].map((c) => (
          <div key={`h-${c}`} className="sx-cm-head" role="columnheader">C{c}</div>
        ))}
        {matrix.map((row, ri) => (
          <>
            <div key={`r-${ri}`} className="sx-cm-head" role="rowheader">C{ri + 1}</div>
            {row.map((val, ci) => {
              const intensity = val / maxVal;
              const bg =
                theme === "dark"
                  ? `rgba(45, 212, 191, ${0.06 + intensity * 0.52})`
                  : `rgba(15, 118, 110, ${0.05 + intensity * 0.45})`;
              return (
                <div
                  key={`c-${ri}-${ci}`}
                  className="sx-cm-cell"
                  role="cell"
                  style={{
                    background: bg,
                    color: intensity > 0.55 && theme === "light" ? "#ffffff" : "var(--st-text-primary)",
                  }}
                >
                  {formatCount(val)}
                </div>
              );
            })}
          </>
        ))}
      </div>
    </div>
  );
}

export function ResearchPage({
  theme,
  activeTab,
  onChangeTab,
  data,
  apiOnline,
}: ResearchPageProps) {
  const ct = useMemo(() => getChartThemeTokens(theme), [theme]);
  const mlp = data?.overview?.model_metrics?.mlp;
  const gcn = data?.overview?.model_metrics?.gcn;
  const regions = Object.values(VERIFIED_REGIONS);

  const [registry, setRegistry] = useState<ModelRegistryResponse | null>(null);
  const [predModel, setPredModel] = useState<"mlp" | "gcn">("mlp");
  const [predRegion, setPredRegion] = useState<"antakya" | "jindires" | "nurdagi">("nurdagi");
  const [predFold, setPredFold] = useState(1);
  const [predBid, setPredBid] = useState("");
  const [predResult, setPredResult] = useState<PredictResponse | null>(null);
  const [predLoading, setPredLoading] = useState(false);
  const [predErr, setPredErr] = useState<{ code: number | null; message: string } | null>(null);

  const [comparisons, setComparisons] = useState<StatisticalComparisonRecord[]>([]);
  const [evidence, setEvidence] = useState<EvidenceSummaryResponse | null>(null);
  const [statLoading, setStatLoading] = useState(false);
  const [statErr, setStatErr] = useState<{ code: number | null; message: string } | null>(null);

  // Enhancement 4: Robustness & Sensitivity Laboratory
  const [robustness, setRobustness] = useState<RobustnessExperimentsResponse | null>(null);
  const [robLoading, setRobLoading] = useState(false);
  const [robErr, setRobErr] = useState<{ code: number | null; message: string } | null>(null);

  const handleLoadRegistry = useCallback(async () => {
    try {
      setRegistry(await fetchModelRegistry());
    } catch (e) {
      if (e instanceof DashboardApiError) setPredErr({ code: e.status, message: e.detail });
    }
  }, []);

  const handlePredict = useCallback(async () => {
    if (!predBid.trim()) {
      setPredErr({ code: 400, message: "Enter an existing building_id (e.g. NURDAGI_000026)." });
      return;
    }
    setPredLoading(true);
    setPredErr(null);
    try {
      setPredResult(
        await predictWithModel({
          model_type: predModel,
          region: predRegion,
          fold: predFold,
          building_id: predBid.trim(),
        }),
      );
    } catch (e) {
      if (e instanceof DashboardApiError) setPredErr({ code: e.status, message: e.detail });
      else setPredErr({ code: null, message: e instanceof Error ? e.message : "Prediction failed." });
    } finally {
      setPredLoading(false);
    }
  }, [predModel, predRegion, predFold, predBid]);

  const handleLoadStats = useCallback(async () => {
    setStatLoading(true);
    setStatErr(null);
    try {
      const [c, ev] = await Promise.all([
        fetchStatisticalComparisons(),
        fetchEvidenceSummary().catch(() => null),
      ]);
      setComparisons(c.items);
      if (ev) setEvidence(ev);
    } catch (e) {
      if (e instanceof DashboardApiError) setStatErr({ code: e.status, message: e.detail });
      else setStatErr({ code: null, message: e instanceof Error ? e.message : "Failed to load statistics." });
    } finally {
      setStatLoading(false);
    }
  }, []);

  const handleLoadRobustness = useCallback(async () => {
    setRobLoading(true);
    setRobErr(null);
    try {
      setRobustness(await fetchRobustnessExperiments());
    } catch (e) {
      if (e instanceof DashboardApiError) setRobErr({ code: e.status, message: e.detail });
      else setRobErr({ code: null, message: e instanceof Error ? e.message : "Failed to load robustness experiments." });
    } finally {
      setRobLoading(false);
    }
  }, []);

  const autoRegRef = useRef(false);
  const autoStatRef = useRef(false);
  const autoRobRef = useRef(false);
  useEffect(() => {
    if (!apiOnline) return;
    if (activeTab === "models" && !autoRegRef.current) {
      autoRegRef.current = true;
      void fetchModelRegistry().then(setRegistry).catch(() => {});
    }
    if (activeTab === "statistics" && !autoStatRef.current) {
      autoStatRef.current = true;
      void handleLoadStats();
    }
    if (activeTab === "robustness" && !autoRobRef.current) {
      autoRobRef.current = true;
      void handleLoadRobustness();
    }
  }, [activeTab, apiOnline, handleLoadStats, handleLoadRobustness]);

  const featAblationOption = useMemo<EChartsOption>(() => {
    const rows = (robustness?.feature_ablation.rows ?? []).filter(
      (r) => String(r.region) === "all_regions" && String(r.model_scope) === "pooled",
    );
    return {
      tooltip: { trigger: "axis", axisPointer: { type: "shadow" }, backgroundColor: ct.tooltipBg, borderColor: ct.tooltipBorder, textStyle: { color: ct.tooltipText } },
      legend: { top: 0, textStyle: { color: ct.axisText } },
      grid: { left: 52, right: 16, top: 34, bottom: 52 },
      xAxis: { type: "category", data: rows.map((r) => String(r.feature_set)), axisLabel: { color: ct.axisText, rotate: 20, fontSize: 10 } },
      yAxis: { type: "value", max: 0.6, axisLabel: { color: ct.axisText, fontFamily: ct.fontMono }, splitLine: { lineStyle: { color: ct.splitLine, type: "dashed" } } },
      series: [
        { name: "Macro-F1", type: "bar", itemStyle: { color: ct.modelGcn, borderRadius: [4, 4, 0, 0] }, data: rows.map((r) => Number(Number(r.macro_f1 ?? 0).toFixed(4))) },
        { name: "Balanced Acc.", type: "bar", itemStyle: { color: ct.modelMlp, borderRadius: [4, 4, 0, 0] }, data: rows.map((r) => Number(Number(r.balanced_accuracy ?? 0).toFixed(4))) },
      ],
    };
  }, [robustness, ct]);

  const lossAblationOption = useMemo<EChartsOption>(() => {
    const rows = (robustness?.gcn_loss_ablation.rows ?? []).filter(
      (r) => String(r.region ?? "").toUpperCase() === "ALL_REGIONS",
    );
    return {
      tooltip: { trigger: "axis", axisPointer: { type: "shadow" }, backgroundColor: ct.tooltipBg, borderColor: ct.tooltipBorder, textStyle: { color: ct.tooltipText } },
      legend: { top: 0, textStyle: { color: ct.axisText } },
      grid: { left: 52, right: 16, top: 34, bottom: 32 },
      xAxis: { type: "category", data: rows.map((r) => String(r.loss_method ?? r.method ?? "—")), axisLabel: { color: ct.axisText } },
      yAxis: { type: "value", max: 0.7, axisLabel: { color: ct.axisText, fontFamily: ct.fontMono }, splitLine: { lineStyle: { color: ct.splitLine, type: "dashed" } } },
      series: [
        { name: "Macro-F1", type: "bar", itemStyle: { color: "#0f766e", borderRadius: [4, 4, 0, 0] }, data: rows.map((r) => Number(Number(r.macro_f1 ?? 0).toFixed(4))) },
        { name: "Balanced Acc.", type: "bar", itemStyle: { color: "#0ea5e9", borderRadius: [4, 4, 0, 0] }, data: rows.map((r) => Number(Number(r.balanced_accuracy ?? 0).toFixed(4))) },
        { name: "Accuracy", type: "bar", itemStyle: { color: "#64748b", borderRadius: [4, 4, 0, 0] }, data: rows.map((r) => Number(Number(r.accuracy ?? 0).toFixed(4))) },
      ],
    };
  }, [robustness, ct]);

  const foldVarOption = useMemo<EChartsOption>(() => {
    const rows = (robustness?.gcn_fold_variation.rows ?? []).filter((r) => r.fold !== undefined && r.region !== undefined);
    return {
      tooltip: { trigger: "axis", backgroundColor: ct.tooltipBg, borderColor: ct.tooltipBorder, textStyle: { color: ct.tooltipText } },
      grid: { left: 52, right: 16, top: 20, bottom: 52 },
      xAxis: { type: "category", data: rows.map((r) => `${String(r.region).slice(0, 3).toUpperCase()} F${String(r.fold)}`), axisLabel: { color: ct.axisText, rotate: 30, fontSize: 10 } },
      yAxis: { type: "value", max: 0.7, axisLabel: { color: ct.axisText, fontFamily: ct.fontMono }, splitLine: { lineStyle: { color: ct.splitLine, type: "dashed" } } },
      series: [
        { name: "Macro-F1", type: "line", smooth: true, itemStyle: { color: "#0f766e" }, data: rows.map((r) => Number(Number(r.macro_f1 ?? 0).toFixed(4))) },
        { name: "Accuracy", type: "line", smooth: true, itemStyle: { color: "#d97706" }, data: rows.map((r) => Number(Number(r.accuracy ?? 0).toFixed(4))) },
      ],
    };
  }, [robustness, ct]);

  const compareOption = useMemo<EChartsOption>(
    () => ({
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
        data: ["Accuracy", "Balanced accuracy", "Macro-F1"],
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
          name: "MLP baseline",
          type: "bar",
          barMaxWidth: 34,
          itemStyle: { color: ct.modelMlp, borderRadius: [5, 5, 0, 0] },
          data: [
            Number(((mlp?.accuracy ?? 0) * 100).toFixed(2)),
            Number(((mlp?.balanced_accuracy ?? 0) * 100).toFixed(2)),
            Number(((mlp?.macro_f1 ?? 0) * 100).toFixed(2)),
          ],
        },
        {
          name: "Spatial GCN",
          type: "bar",
          barMaxWidth: 34,
          itemStyle: { color: ct.modelGcn, borderRadius: [5, 5, 0, 0] },
          data: [
            Number(((gcn?.accuracy ?? 0) * 100).toFixed(2)),
            Number(((gcn?.balanced_accuracy ?? 0) * 100).toFixed(2)),
            Number(((gcn?.macro_f1 ?? 0) * 100).toFixed(2)),
          ],
        },
      ],
    }),
    [mlp, gcn, ct],
  );

  const exportSummary = () => {
    const lines = [
      "# SeismoTwin — Research & Evidence Summary",
      "",
      `Generated: ${new Date().toISOString()}`,
      `Backend connected: ${apiOnline ? "Yes" : "No"}`,
      "",
      "## Study Regions (EPSG:4326)",
      ...regions.map((r) => `- ${r.label}: ${formatCount(r.geojsonFeatureCount)} buildings (${r.centroidLat.toFixed(6)}°N, ${r.centroidLon.toFixed(6)}°E)`),
      "",
      "## Out-of-Fold Validation",
      `- MLP Macro-F1: ${formatPercent(mlp?.macro_f1)} | Balanced Acc: ${formatPercent(mlp?.balanced_accuracy)} | Accuracy: ${formatPercent(mlp?.accuracy)}`,
      `- GCN Macro-F1: ${formatPercent(gcn?.macro_f1)} | Balanced Acc: ${formatPercent(gcn?.balanced_accuracy)} | Accuracy: ${formatPercent(gcn?.accuracy)}`,
      "",
      "## Qualification",
      data?.overview?.research_qualification ?? "Not loaded.",
    ];
    exportMarkdownReport("seismotwin_research_summary.md", lines.join("\n"));
  };

  const handleExportEvidencePdf = () => {
    const ext = robustness?.external_validation.rows[0] as Record<string, unknown> | undefined;
    openPrintableReport({
      reportType: "Research Evidence Summary",
      title: "SeismoTwin Scientific Evidence & Robustness",
      subtitle: "Out-of-fold spatial validation across 30,122 buildings in Antakya, Jindires, and Nurdagi",
      subjectId: "EVIDENCE_SUMMARY_V3",
      provenance:
        "Aggregated live from dashboard_api.py, observatory_service.py, experiments/spatial_feature_ablation, experiments/gcn_loss_ablation_50m, experiments/inspection_voi_robustness, and experiments/external_validation_confidence.",
      methodology:
        "5-fold spatially blocked cross-validation using 5 raw features (dem_raw, epicenter_raw, fault_raw, lithology_raw, pgv_raw) and a 50m Euclidean proximity graph (EPSG:32637).",
      assumptions: [
        "Spatial graph connects building centroids within 50m inside each region — not physical lifelines.",
        "Paired max-T bootstrap intervals apply within each duration and metric family.",
      ],
      limitations: [
        data?.overview?.research_qualification ?? "Damage labels (damage_lev) have unresolved independent ground-truth provenance.",
        "External matching against Microsoft Nurdagi and UNOSAT Jindires is comparison evidence, not full independent field validation.",
        "GCN does not clearly outperform MLP on aggregate Macro-F1 (~0.312 vs ~0.313); reported transparently.",
      ],
      sections: [
        {
          heading: "Out-of-Fold Model Performance",
          table: {
            headers: ["Model", "Samples", "Accuracy", "Balanced Acc.", "Macro-F1"],
            rows: [
              ["SpatialMLP", formatCount(mlp?.sample_count), formatPercent(mlp?.accuracy), formatPercent(mlp?.balanced_accuracy), formatPercent(mlp?.macro_f1)],
              ["SeismoGCN (50m)", formatCount(gcn?.sample_count), formatPercent(gcn?.accuracy), formatPercent(gcn?.balanced_accuracy), formatPercent(gcn?.macro_f1)],
            ],
          },
        },
        ...(ext
          ? [
              {
                heading: "External Comparison Confidence",
                kv: [
                  { label: "Microsoft Nurdagi total", value: String(ext.microsoft_total ?? "—") },
                  { label: "Microsoft ≥90% overlap", value: String(ext.microsoft_overlap_90_percent ?? "—") },
                  { label: "UNOSAT Jindires exact", value: `${String(ext.unosat_exact_point_matches ?? "—")} / ${String(ext.unosat_total ?? "—")}` },
                ],
              },
            ]
          : []),
        ...(robustness?.gcn_loss_ablation.rows.length
          ? [
              {
                heading: "GCN Loss-Weighting Ablation (ALL_REGIONS)",
                table: {
                  headers: ["Loss method", "Accuracy", "Balanced Acc.", "Macro-F1", "Weighted F1"],
                  rows: robustness.gcn_loss_ablation.rows
                    .filter((r) => String(r.region ?? "").toUpperCase() === "ALL_REGIONS")
                    .map((r) => [
                      String(r.loss_method ?? r.method ?? "—"),
                      formatPercent(Number(r.accuracy ?? 0)),
                      formatPercent(Number(r.balanced_accuracy ?? 0)),
                      formatPercent(Number(r.macro_f1 ?? 0)),
                      formatPercent(Number(r.weighted_f1 ?? 0)),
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
        breadcrumb="Workspace / Research"
        title="Research & evidence"
        description="Structured scientific documentation combining plain-language takeaways with out-of-fold validation metrics, confusion matrices, robustness ablations, live PyTorch inference, and paired statistical tests."
        actions={
          <>
            <EvidenceBadge status="verified" />
            <button type="button" className="sx-btn" onClick={exportSummary}>
              <Download size={14} />
              <span>Export (.md)</span>
            </button>
            <button type="button" className="sx-btn" onClick={handleExportEvidencePdf}>
              <FileText size={14} />
              <span>Report (PDF)</span>
            </button>
          </>
        }
      />

      <div className="sx-tabs" role="tablist" aria-label="Research sections">
        {(
          [
            { id: "methodology", label: "Methodology & data" },
            { id: "models", label: "Model comparison" },
            { id: "robustness", label: "Robustness & ablations" },
            { id: "statistics", label: "Statistical evidence" },
            { id: "limitations", label: "Limitations" },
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

      {activeTab === "methodology" && (
        <div className="sx-card sx-prose" style={{ maxWidth: "none" }}>
          <h2 style={{ marginTop: 0 }}>How SeismoTwin evaluates building damage</h2>
          <p>
            Every model uses five site and hazard features (<code>dem_raw</code>,{" "}
            <code>epicenter_raw</code>, <code>fault_raw</code>, <code>lithology_raw</code>,
            and <code>pgv_raw</code>) evaluated using 5-fold spatially blocked cross-validation
            within Antakya, Jindires, and Nurdagi.
          </p>
          <h2>Geographic accuracy</h2>
          <p>
            All public outputs and GeoJSON footprints use <strong>EPSG:4326</strong>.
            Metric 50m spatial proximity graphs are computed in <strong>EPSG:32637</strong>,
            producing 30,122 nodes, 351,434 undirected edges, 702,868 directed edges, and
            87 isolated buildings.
          </p>
          <div className="sx-table-wrap" style={{ marginTop: 14 }}>
            <table className="sx-table">
              <thead>
                <tr><th>Region</th><th>Centroid (EPSG:4326)</th><th>Configured features</th><th>Live API count</th></tr>
              </thead>
              <tbody>
                {regions.map((r) => {
                  const live = data?.regions.regions.find((x) => x.region.toLowerCase() === r.region);
                  return (
                    <tr key={r.region}>
                      <td><strong>{r.label}</strong></td>
                      <td className="sx-mono">{r.centroidLat.toFixed(6)}°N, {r.centroidLon.toFixed(6)}°E</td>
                      <td className="sx-mono">{formatCount(r.geojsonFeatureCount)}</td>
                      <td className="sx-mono">{formatCount(live?.building_count)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {activeTab === "models" && (
        <div className="sx-stack">
          <ChartCard
            title="How closely do the tabular (MLP) and spatial-graph (GCN) models perform?"
            interpretation="Both models exhibit similar out-of-fold macro-F1 (~31%). Reporting modest scores honestly avoids overclaiming predictive power under severe class imbalance."
            unit="% score"
            limitation={data?.overview?.research_qualification}
          >
            {mlp && gcn ? (
              <EChartSurface option={compareOption} height={240} theme={theme} ariaLabel="MLP vs GCN validation comparison bar chart" />
            ) : (
              <EmptyState title="Model metrics not loaded" description="Connect the FastAPI backend to load live MLP and GCN scores." />
            )}
          </ChartCard>

          {mlp?.confusion_matrix && gcn?.confusion_matrix && (
            <section className="sx-card sx-grid-2">
              <ConfusionMatrix matrix={gcn.confusion_matrix} title="Spatial GCN confusion matrix" theme={theme} />
              <ConfusionMatrix matrix={mlp.confusion_matrix} title="MLP baseline confusion matrix" theme={theme} />
            </section>
          )}

          {mlp?.class_metrics && gcn?.class_metrics && (
            <DisclosurePanel title="Per-class precision, recall, F1, and support" summary="Classes 1–4" defaultOpen>
              <div className="sx-table-wrap">
                <table className="sx-table">
                  <thead>
                    <tr>
                      <th>Damage class</th>
                      <th>Support</th>
                      <th>MLP Prec.</th>
                      <th>MLP Recall</th>
                      <th>MLP F1</th>
                      <th>GCN Prec.</th>
                      <th>GCN Recall</th>
                      <th>GCN F1</th>
                    </tr>
                  </thead>
                  <tbody>
                    {gcn.class_metrics.map((gm) => {
                      const mm = mlp.class_metrics.find((x) => x.damage_class === gm.damage_class);
                      return (
                        <tr key={gm.damage_class}>
                          <td>
                            <span className={`sx-sev sx-sev-${gm.damage_class}`}>
                              <span className="sx-sev-dot" />
                              Class {gm.damage_class}
                            </span>
                          </td>
                          <td className="sx-mono">{formatCount(gm.support)}</td>
                          <td className="sx-mono">{formatPercent(mm?.precision)}</td>
                          <td className="sx-mono">{formatPercent(mm?.recall)}</td>
                          <td className="sx-mono">{formatPercent(mm?.f1)}</td>
                          <td className="sx-mono">{formatPercent(gm.precision)}</td>
                          <td className="sx-mono">{formatPercent(gm.recall)}</td>
                          <td className="sx-mono">{formatPercent(gm.f1)}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </DisclosurePanel>
          )}

          <section className="sx-card sx-stack" style={{ gap: 14 }}>
            <div className="sx-card-head" style={{ marginBottom: 0 }}>
              <div>
                <h2 className="sx-card-title">Live PyTorch checkpoint inference</h2>
                <p className="sx-card-desc">Run a real forward pass using the saved spatial-validation `.pt` weights on the backend.</p>
              </div>
              <button type="button" className="sx-btn" onClick={() => void handleLoadRegistry()}>
                <RefreshCw size={14} />
                <span>Load registry</span>
              </button>
            </div>
            {registry && (
              <p style={{ margin: 0, fontSize: "0.84rem", color: "var(--st-text-secondary)" }}>
                {registry.models.map((m) => `${m.name}: ${m.checkpoints_count} checkpoints`).join(" · ")}
              </p>
            )}
            <div className="sx-filter-bar" style={{ padding: 0, border: "none", background: "transparent" }}>
              <label className="sx-field">
                Model
                <select className="sx-select" value={predModel} onChange={(e) => setPredModel(e.target.value as "mlp" | "gcn")}>
                  <option value="mlp">SpatialMLP</option>
                  <option value="gcn">SeismoGCN (2-hop ego-graph)</option>
                </select>
              </label>
              <label className="sx-field">
                Checkpoint region
                <select className="sx-select" value={predRegion} onChange={(e) => setPredRegion(e.target.value as "antakya" | "jindires" | "nurdagi")}>
                  <option value="antakya">Antakya</option>
                  <option value="jindires">Jindires</option>
                  <option value="nurdagi">Nurdagi</option>
                </select>
              </label>
              <label className="sx-field">
                Fold
                <select className="sx-select" value={predFold} onChange={(e) => setPredFold(Number(e.target.value))}>
                  {[1, 2, 3, 4, 5].map((f) => <option key={f} value={f}>Fold {f}</option>)}
                </select>
              </label>
              <label className="sx-field" style={{ flex: 1, minWidth: 180 }}>
                Building ID
                <input type="text" className="sx-input" placeholder="e.g. NURDAGI_000026" value={predBid} onChange={(e) => setPredBid(e.target.value)} />
              </label>
              <button type="button" className="sx-btn sx-btn-primary" disabled={predLoading || !apiOnline} onClick={() => void handlePredict()}>
                <BrainCircuit size={14} />
                <span>{predLoading ? "Running…" : "Predict"}</span>
              </button>
            </div>
            {predErr && <ErrorBanner statusCode={predErr.code} message={predErr.message} />}
            {predResult && (
              <div className="sx-kv-grid">
                <div className="sx-kv-item"><span>Checkpoint</span><strong>{predResult.checkpoint}</strong></div>
                <div className="sx-kv-item"><span>Predicted class</span><strong>Class {predResult.predicted_class} (obs: {predResult.observed_damage_lev ?? "—"})</strong></div>
                <div className="sx-kv-item"><span>Confidence</span><strong>{formatPercent(predResult.confidence)}</strong></div>
                <div className="sx-kv-item"><span>Norm. entropy</span><strong>{formatDecimal(predResult.normalized_entropy, 3)}</strong></div>
                <div className="sx-kv-item"><span>Subgraph nodes</span><strong>{predResult.subgraph_nodes}</strong></div>
              </div>
            )}
          </section>
        </div>
      )}

      {activeTab === "robustness" && (
        <div className="sx-stack">
          <div className="sx-card">
            <div className="sx-card-head" style={{ marginBottom: 0 }}>
              <div>
                <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
                  <h2 className="sx-card-title">Robustness &amp; sensitivity laboratory</h2>
                  <EvidenceBadge status="verified" labelOverride="Completed experiments" />
                </div>
                <p className="sx-card-desc">
                  Inspect completed feature ablations, GCN loss-weighting experiments, spatial fold variance, VOI selection stability, and external comparison confidence.
                </p>
              </div>
              <button type="button" className="sx-btn sx-btn-primary" disabled={robLoading} onClick={() => void handleLoadRobustness()}>
                <RefreshCw size={14} className={robLoading ? "spin" : ""} />
                <span>{robLoading ? "Loading…" : "Reload experiments"}</span>
              </button>
            </div>
          </div>

          {robErr && <ErrorBanner statusCode={robErr.code} message={robErr.message} onRetry={() => void handleLoadRobustness()} />}

          {!robustness ? (
            <EmptyState title="Robustness artifacts not loaded" description="Connect the backend or click Reload experiments to query /api/v1/experiments/robustness." />
          ) : (
            <>
              <div className="sx-grid-2">
                <ChartCard
                  title="Which feature subsets carry predictive signal?"
                  interpretation={robustness.feature_ablation.note}
                  limitation={`Source: ${robustness.feature_ablation.source_file} (${robustness.feature_ablation.row_count} rows)`}
                >
                  <EChartSurface option={featAblationOption} height={240} theme={theme} ariaLabel="Feature ablation Macro-F1 and balanced accuracy chart" />
                </ChartCard>

                <ChartCard
                  title="How does class-weighting change GCN performance?"
                  interpretation={robustness.gcn_loss_ablation.note}
                  limitation={`Source: ${robustness.gcn_loss_ablation.source_file} (${robustness.gcn_loss_ablation.row_count} rows)`}
                >
                  <EChartSurface option={lossAblationOption} height={240} theme={theme} ariaLabel="GCN loss weighting ablation bar chart" />
                </ChartCard>
              </div>

              <ChartCard
                title="How much does SeismoGCN vary across spatial validation folds?"
                interpretation={robustness.gcn_fold_variation.note}
                limitation={`Source: ${robustness.gcn_fold_variation.source_file} (${robustness.gcn_fold_variation.row_count} rows)`}
              >
                <EChartSurface option={foldVarOption} height={230} theme={theme} ariaLabel="Fold-by-fold spatial validation variation chart" />
              </ChartCard>

              {robustness.external_validation.rows[0] && (
                <section className="sx-card sx-stack" style={{ gap: 10 }}>
                  <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
                    <h2 className="sx-card-title">External comparison matching confidence</h2>
                    <EvidenceBadge status="unvalidated" labelOverride="Comparison only" />
                  </div>
                  <p className="sx-card-desc">{robustness.external_validation.note}</p>
                  <div className="sx-kv-grid">
                    {Object.entries(robustness.external_validation.rows[0]).map(([k, v]) => (
                      <div key={k} className="sx-kv-item">
                        <span>{k.replace(/_/g, " ")}</span>
                        <strong>{typeof v === "number" ? (Number.isInteger(v) ? formatCount(v) : formatDecimal(v, 3)) : String(v ?? "—")}</strong>
                      </div>
                    ))}
                  </div>
                </section>
              )}

              <DisclosurePanel title="VOI selection stability across reliability (60% / 75% / 90%)" summary={`${robustness.voi_reliability_stability.row_count} rows`}>
                <div className="sx-table-wrap">
                  <table className="sx-table">
                    <thead>
                      <tr><th>Allocation</th><th>Budget</th><th>Family</th><th>qA → qB</th><th>Intersection</th><th>Jaccard</th></tr>
                    </thead>
                    <tbody>
                      {robustness.voi_reliability_stability.rows.slice(0, 36).map((r, i) => (
                        <tr key={i}>
                          <td>{String(r.allocation ?? "—")}</td>
                          <td className="sx-mono">{String(r.budget_fraction ?? "—")}</td>
                          <td>{String(r.strategy_family ?? "—")}</td>
                          <td className="sx-mono">{String(r.reliability_a)} → {String(r.reliability_b)}</td>
                          <td className="sx-mono">{String(r.intersection_count ?? "—")}</td>
                          <td className="sx-mono">{formatDecimal(Number(r.jaccard_similarity ?? 0), 4)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </DisclosurePanel>
            </>
          )}
        </div>
      )}

      {activeTab === "statistics" && (
        <div className="sx-stack">
          <div className="sx-card">
            <div className="sx-card-head" style={{ marginBottom: 0 }}>
              <div>
                <h2 className="sx-card-title">Paired max-T bootstrap comparisons</h2>
                <p className="sx-card-desc">Simultaneous bootstrap intervals comparing inspection strategies across duration and metric families.</p>
              </div>
              <button type="button" className="sx-btn sx-btn-primary" disabled={statLoading} onClick={() => void handleLoadStats()}>
                <RefreshCw size={14} className={statLoading ? "spin" : ""} />
                <span>{statLoading ? "Loading…" : "Load evidence"}</span>
              </button>
            </div>
          </div>

          {statErr && <ErrorBanner statusCode={statErr.code} message={statErr.message} />}

          {evidence && (
            <div className="sx-kv-grid">
              <div className="sx-kv-item"><span>Audit checks passed</span><strong>{evidence.audit_verification.checks_passed} / {evidence.audit_verification.checks_passed + evidence.audit_verification.checks_failed}</strong></div>
              <div className="sx-kv-item"><span>Corrected simulation runs</span><strong>{formatCount(evidence.audit_verification.total_corrected_runs)}</strong></div>
              <div className="sx-kv-item"><span>Truncated runs</span><strong>{evidence.audit_verification.horizon_truncated_runs}</strong></div>
              <div className="sx-kv-item"><span>GCN loss ablation rows</span><strong>{evidence.gcn_loss_ablation.length}</strong></div>
            </div>
          )}

          {comparisons.length === 0 ? (
            <EmptyState title="Statistical comparisons not loaded" description="Click Load evidence to query /api/v1/statistics/comparisons and /api/v1/evidence/summary." />
          ) : (
            <DisclosurePanel title={`Statistical comparison table (${comparisons.length} rows — showing first 50)`} defaultOpen>
              <div className="sx-table-wrap">
                <table className="sx-table">
                  <thead>
                    <tr>
                      <th>Comparison</th>
                      <th>Metric</th>
                      <th>Competitor</th>
                      <th>Mean diff.</th>
                      <th>95% max-T CI</th>
                      <th>Includes 0?</th>
                    </tr>
                  </thead>
                  <tbody>
                    {comparisons.slice(0, 50).map((r, i) => (
                      <tr key={r.comparison_id ?? i}>
                        <td><code>{String(r.comparison_id ?? r.comparison ?? "—")}</code></td>
                        <td>{String(r.metric ?? "—")}</td>
                        <td>{String(r.competitor_strategy ?? "—")}</td>
                        <td className="sx-mono">{formatDecimal(r.mean_paired_difference ?? r.statistic, 4)}</td>
                        <td className="sx-mono">
                          {typeof r.simultaneous_ci95_lower === "number" && typeof r.simultaneous_ci95_upper === "number"
                            ? `[${r.simultaneous_ci95_lower.toFixed(4)}, ${r.simultaneous_ci95_upper.toFixed(4)}]`
                            : "—"}
                        </td>
                        <td>
                          {typeof r.simultaneous_interval_includes_zero === "boolean"
                            ? r.simultaneous_interval_includes_zero
                              ? "Yes (inconclusive)"
                              : "No (separated)"
                            : "—"}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </DisclosurePanel>
          )}
        </div>
      )}

      {activeTab === "limitations" && (
        <div className="sx-card sx-prose" style={{ maxWidth: "none" }}>
          <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <BookOpen size={18} />
            <h2 style={{ margin: 0 }}>Responsible use &amp; known limitations</h2>
          </div>
          <ul style={{ marginTop: 14 }}>
            <li><strong>Not an emergency tool:</strong> SeismoTwin is a research platform, not a certified structural engineering inspection or emergency response system.</li>
            <li><strong>Label provenance:</strong> The supplied <code>damage_lev</code> categories have unresolved independent ground-truth provenance.</li>
            <li><strong>Spatial graph assumption:</strong> 50m edges reflect Euclidean centroid proximity—not verified roads, utilities, or physical lifelines.</li>
            <li><strong>Conditional simulations:</strong> Propagation and containment outcomes depend entirely on assumed simulation parameters and are not measured real-world collapse reductions.</li>
            <li><strong>Model disagreement signals caution:</strong> Where MLP and GCN disagree or entropy is high, buildings should be treated as review candidates rather than confirmed failures.</li>
          </ul>
        </div>
      )}
    </div>
  );
}
