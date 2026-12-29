import { useMemo } from "react";
import type { EChartsOption } from "echarts";
import {
  ArrowRight,
  BookOpen,
  Compass,
  FlaskConical,
  Info,
  Layers,
  ListChecks,
} from "lucide-react";
import type { PrimaryNavId } from "../config/navigation";
import { getChartThemeTokens } from "../config/themeTokens";
import {
  formatCount,
  formatDecimal,
  formatPercent,
  formatRegionName,
} from "../services/dashboardApi";
import type { DashboardData, ThemeMode } from "../types/dashboard";
import { ChartCard } from "../components/ui/ChartCard";
import { EChartSurface } from "../components/ui/EChartSurface";
import { EmptyState } from "../components/ui/EmptyState";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { EvidenceBadge } from "../components/ui/EvidenceBadge";
import { MethodTooltip } from "../components/ui/MethodTooltip";
import { PageHeader } from "../components/ui/PageHeader";
import { StatusPill } from "../components/ui/StatusPill";

interface OverviewPageProps {
  data: DashboardData | null;
  loading: boolean;
  apiOnline: boolean;
  apiStatusCode: number | null;
  apiError: string;
  onRetry: () => void;
  theme: ThemeMode;
  onNavigate: (navId: PrimaryNavId) => void;
  onExploreRegion: (region: "antakya" | "jindires" | "nurdagi") => void;
}

const DAMAGE_LABELS: Record<string, string> = {
  "1": "Class 1 · Minor / Intact",
  "2": "Class 2 · Moderate",
  "3": "Class 3 · Severe",
  "4": "Class 4 · Collapse Risk",
};

export function OverviewPage({
  data,
  loading,
  apiOnline,
  apiStatusCode,
  apiError,
  onRetry,
  theme,
  onNavigate,
  onExploreRegion,
}: OverviewPageProps) {
  const ct = useMemo(() => getChartThemeTokens(theme), [theme]);
  const overview = data?.overview;
  const regions = useMemo(() => data?.regions.regions ?? [], [data]);
  const health = data?.health;
  const mlp = overview?.model_metrics?.mlp;
  const gcn = overview?.model_metrics?.gcn;

  const damageEntries = useMemo(() => {
    const dist = overview?.damage_class_distribution;
    if (!dist) return [];
    return Object.entries(dist)
      .map(([cls, count]) => ({ cls, count, label: DAMAGE_LABELS[cls] ?? `Class ${cls}` }))
      .sort((a, b) => Number(a.cls) - Number(b.cls));
  }, [overview]);

  const damageTotal = useMemo(
    () => damageEntries.reduce((s, d) => s + d.count, 0),
    [damageEntries],
  );

  const damageOption = useMemo<EChartsOption>(
    () => ({
      tooltip: {
        trigger: "axis",
        axisPointer: { type: "shadow" },
        backgroundColor: ct.tooltipBg,
        borderColor: ct.tooltipBorder,
        textStyle: { color: ct.tooltipText, fontFamily: ct.fontBody },
      },
      grid: { left: 56, right: 16, top: 18, bottom: 38 },
      xAxis: {
        type: "category",
        data: damageEntries.map((d) => `Class ${d.cls}`),
        axisLabel: { color: ct.axisText, fontFamily: ct.fontBody },
        axisLine: { lineStyle: { color: ct.splitLine } },
      },
      yAxis: {
        type: "value",
        axisLabel: { color: ct.axisText, fontFamily: ct.fontMono },
        splitLine: { lineStyle: { color: ct.splitLine, type: "dashed" } },
      },
      series: [
        {
          name: "Buildings",
          type: "bar",
          barMaxWidth: 52,
          data: damageEntries.map((d) => ({
            value: d.count,
            itemStyle: {
              color: ct.severity[d.cls as "1" | "2" | "3" | "4"] ?? ct.severity.unknown,
              borderRadius: [6, 6, 0, 0],
            },
          })),
        },
      ],
    }),
    [damageEntries, ct],
  );

  const regionOption = useMemo<EChartsOption>(
    () => ({
      tooltip: {
        trigger: "axis",
        axisPointer: { type: "shadow" },
        backgroundColor: ct.tooltipBg,
        borderColor: ct.tooltipBorder,
        textStyle: { color: ct.tooltipText, fontFamily: ct.fontBody },
      },
      grid: { left: 78, right: 20, top: 14, bottom: 26 },
      xAxis: {
        type: "value",
        axisLabel: { color: ct.axisText, fontFamily: ct.fontMono },
        splitLine: { lineStyle: { color: ct.splitLine, type: "dashed" } },
      },
      yAxis: {
        type: "category",
        data: regions.map((r) => formatRegionName(r.region)),
        axisLabel: { color: ct.axisText, fontFamily: ct.fontBody },
        axisLine: { lineStyle: { color: ct.splitLine } },
      },
      series: [
        {
          name: "Buildings",
          type: "bar",
          barMaxWidth: 28,
          itemStyle: { color: ct.modelGcn, borderRadius: [0, 6, 6, 0] },
          data: regions.map((r) => r.building_count),
        },
      ],
    }),
    [regions, ct],
  );

  return (
    <div className="sx-stack" style={{ gap: 24 }}>
      <PageHeader
        breadcrumb="Workspace / Overview"
        title="SeismoTwin overview"
        description="Start here to see what data is loaded, the key findings across Antakya, Jindires, and Nurdagi, and which workflow to open next."
        status={
          <StatusPill
            tone={apiOnline ? "ok" : apiStatusCode === 503 ? "warn" : "neutral"}
            label={apiOnline ? "Live backend connected" : loading ? "Connecting…" : "Awaiting backend"}
          />
        }
        actions={
          <>
            <button type="button" className="sx-btn" onClick={() => onNavigate("research")}>
              <BookOpen size={15} />
              <span>Read evidence</span>
            </button>
            <button type="button" className="sx-btn sx-btn-primary" onClick={() => onNavigate("explore")}>
              <Compass size={15} />
              <span>Open map</span>
            </button>
          </>
        }
      />

      {apiError && (
        <ErrorBanner statusCode={apiStatusCode} message={apiError} loading={loading} onRetry={onRetry} />
      )}

      {/* Key Context Strip (4 plain-language indicators, not a wall of KPIs) */}
      <section className="sx-grid-4" aria-label="Dataset summary">
        <div className="sx-kpi">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 6 }}>
            <span className="sx-kpi-label">Buildings in study</span>
            <EvidenceBadge status="verified" labelOverride="Source" />
          </div>
          <strong className="sx-kpi-value">{formatCount(overview?.building_count)}</strong>
          <span className="sx-kpi-note">
            Across {overview?.region_count ?? "—"} regions with integrated damage and hazard features.
          </span>
        </div>
        <div className="sx-kpi">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 6 }}>
            <span className="sx-kpi-label">
              Model disagreement
              <MethodTooltip
                term="Model disagreement"
                plain="Buildings where the tabular model (MLP) and spatial-graph model (GCN) predict different damage classes — useful review candidates, not calibrated uncertainty."
              />
            </span>
            <EvidenceBadge status="model" labelOverride="Model" />
          </div>
          <strong className="sx-kpi-value">{formatCount(overview?.uncertainty?.model_disagreement_count)}</strong>
          <span className="sx-kpi-note">
            Buildings where the tabular (MLP) and spatial-graph (GCN) models predict different classes.
          </span>
        </div>
        <div className="sx-kpi">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 6 }}>
            <span className="sx-kpi-label">
              Macro-F1 (MLP / GCN)
              <MethodTooltip
                term="Macro-F1"
                plain="Average prediction score giving all 4 damage classes equal weight, even rare ones. Higher is better (100% = perfect)."
                technical="Computed out-of-fold across 5 spatially blocked folds per region."
              />
            </span>
            <EvidenceBadge status="model" labelOverride="Spatial CV" />
          </div>
          <strong className="sx-kpi-value" style={{ fontSize: "1.32rem" }}>
            {mlp && gcn ? `${formatPercent(mlp.macro_f1)} / ${formatPercent(gcn.macro_f1)}` : "—"}
          </strong>
          <span className="sx-kpi-note">
            Out-of-fold spatial validation. Low scores reflect class imbalance and limited site features.
          </span>
        </div>
        <div className="sx-kpi">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 6 }}>
            <span className="sx-kpi-label">Simulation &amp; test records</span>
            <EvidenceBadge status="simulated" labelOverride="Archive" />
          </div>
          <strong className="sx-kpi-value">
            {health?.simulation_datasets?.run_metrics
              ? formatCount(health.simulation_datasets.run_metrics)
              : "—"}
          </strong>
          <span className="sx-kpi-note">
            Archived runs paired with {formatCount(health?.statistical_comparisons)} max-T statistical comparisons.
          </span>
        </div>
      </section>

      {/* Visual Findings (Question-based titles + interpretation + accessible table alternative) */}
      <section className="sx-grid-2">
        <ChartCard
          title="How are damage levels distributed?"
          interpretation="Most buildings are concentrated in a subset of damage classes, which makes balanced classification challenging across all four levels."
          unit="buildings"
          limitation="Labels reflect the supplied damage_lev categories; independent ground-truth provenance remains unresolved."
          tableAlternative={
            <div className="sx-table-wrap">
              <table className="sx-table">
                <thead>
                  <tr>
                    <th>Damage Class</th>
                    <th>Buildings</th>
                    <th>Share</th>
                  </tr>
                </thead>
                <tbody>
                  {damageEntries.map((d) => (
                    <tr key={d.cls}>
                      <td>
                        <span className={`sx-sev sx-sev-${d.cls}`}>
                          <span className="sx-sev-dot" aria-hidden="true" />
                          {d.label}
                        </span>
                      </td>
                      <td className="sx-mono">{formatCount(d.count)}</td>
                      <td className="sx-mono">{damageTotal ? `${((d.count / damageTotal) * 100).toFixed(1)}%` : "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          }
        >
          {damageEntries.length > 0 ? (
            <EChartSurface
              option={damageOption}
              height={240}
              theme={theme}
              ariaLabel="Bar chart of building counts across damage classes 1 to 4"
            />
          ) : (
            <EmptyState
              title="Damage distribution unavailable"
              description="Connect the FastAPI backend to load live counts from /api/v1/overview."
            />
          )}
        </ChartCard>

        <ChartCard
          title="Which study region holds the most buildings?"
          interpretation="Antakya represents the vast majority of the inventory, so global rankings behave differently from region-stratified allocations."
          unit="buildings"
          tableAlternative={
            <div className="sx-table-wrap">
              <table className="sx-table">
                <thead>
                  <tr>
                    <th>Region</th>
                    <th>Buildings</th>
                    <th>Action</th>
                  </tr>
                </thead>
                <tbody>
                  {regions.map((r) => (
                    <tr key={r.region}>
                      <td><strong>{formatRegionName(r.region)}</strong></td>
                      <td className="sx-mono">{formatCount(r.building_count)}</td>
                      <td>
                        <button
                          type="button"
                          className="sx-link-btn"
                          onClick={() => onExploreRegion(r.region as "antakya" | "jindires" | "nurdagi")}
                        >
                          Open in Explore →
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          }
        >
          {regions.length > 0 ? (
            <EChartSurface
              option={regionOption}
              height={240}
              theme={theme}
              ariaLabel="Horizontal bar chart comparing building counts across Antakya, Jindires, and Nurdagi"
            />
          ) : (
            <EmptyState
              title="Regional inventory unavailable"
              description="Connect the FastAPI backend to load regional counts from /api/v1/regions."
            />
          )}
        </ChartCard>
      </section>

      {/* What can I do next? */}
      <section className="sx-stack" style={{ gap: 12 }}>
        <div>
          <h2 className="sx-section-title">What would you like to do next?</h2>
          <p className="sx-section-sub">Choose a workflow below—building selection carries across pages automatically.</p>
        </div>
        <div className="sx-grid-3">
          {[
            {
              nav: "explore" as PrimaryNavId,
              icon: Compass,
              title: "Explore footprints on the map",
              desc: "Select Antakya, Jindires, or Nurdagi, filter by damage class, and click a building to inspect its record.",
            },
            {
              nav: "assess" as PrimaryNavId,
              icon: Layers,
              title: "Assess a building & uncertainty",
              desc: "Compare MLP and GCN class probabilities, view disagreement flags, and inspect its 50m spatial neighbors.",
            },
            {
              nav: "prioritise" as PrimaryNavId,
              icon: ListChecks,
              title: "Prioritise inspection teams",
              desc: "Run one of six ranking strategies under a budget and export the prioritised building queue.",
            },
            {
              nav: "simulate" as PrimaryNavId,
              icon: FlaskConical,
              title: "Run a conditional simulation",
              desc: "Test how an inspection strategy affects hypothetical propagation over the 50m spatial graph.",
            },
            {
              nav: "research" as PrimaryNavId,
              icon: BookOpen,
              title: "Review model & statistical evidence",
              desc: "Examine confusion matrices, loss ablations, live PyTorch inference, and 720 max-T bootstrap tests.",
            },
          ].map(({ nav, icon: Icon, title, desc }) => (
            <button
              key={nav}
              type="button"
              className="sx-action-card"
              onClick={() => onNavigate(nav)}
            >
              <div className="sx-action-card-top">
                <Icon size={18} aria-hidden="true" />
                <ArrowRight size={14} aria-hidden="true" />
              </div>
              <h3>{title}</h3>
              <p>{desc}</p>
            </button>
          ))}
        </div>
      </section>

      {/* Honest research scope note */}
      <div className="sx-notice">
        <Info size={16} aria-hidden="true" />
        <div>
          <strong>Scope &amp; interpretation:</strong>{" "}
          {overview?.research_qualification ??
            "Model metrics represent out-of-fold spatial validation results on supplied building records. Outputs are for research evaluation, not certified structural engineering inspections."}
          {overview?.uncertainty?.mean_normalized_entropy !== undefined && (
            <span>
              {" "}Mean normalized predictive entropy across the dataset is{" "}
              <span className="sx-mono">{formatDecimal(overview.uncertainty.mean_normalized_entropy, 3)}</span>.
            </span>
          )}
        </div>
      </div>
    </div>
  );
}
