import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { EChartsOption } from "echarts";
import { Download, RefreshCw, ShieldAlert, Waypoints } from "lucide-react";
import {
  DashboardApiError,
  fetchBuildingNeighbors,
  fetchBuildings,
  fetchGraphSummary,
  formatCount,
  formatDecimal,
  formatRegionName,
} from "../services/dashboardApi";
import type {
  BuildingRecord,
  GraphNeighborsResponse,
  GraphSummaryResponse,
  PageId,
  StudyRegionFilter,
  ThemeMode,
} from "../types/dashboard";
import { EChartSurface } from "../components/ui/EChartSurface";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { EmptyState } from "../components/ui/EmptyState";
import { exportCsvRows } from "../utils/exports";

export interface SpatialNetworkProps {
  theme: ThemeMode;
  selectedRegion: StudyRegionFilter;
  onChangeRegion: (region: StudyRegionFilter) => void;
  selectedBuildingId: string;
  onSelectBuilding: (id: string, record: BuildingRecord | null) => void;
  onNavigatePage: (page: PageId) => void;
  apiOnline: boolean;
  apiStatusCode?: number | null;
  apiError?: string;
  onRetry?: () => void;
}

export function SpatialNetwork({
  theme,
  selectedRegion,
  onChangeRegion,
  selectedBuildingId,
  onSelectBuilding,
  onNavigatePage,
  apiOnline,
  apiStatusCode = null,
  apiError = "",
  onRetry,
}: SpatialNetworkProps) {
  const isDark = theme === "dark";
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  const [nodes, setNodes] = useState<BuildingRecord[]>([]);
  const [loading, setLoading] = useState(false);
  const [loadError, setLoadError] = useState<{ code: number | null; message: string } | null>(null);
  const [sampleLimit, setSampleLimit] = useState<number>(100);
  const [graphSummary, setGraphSummary] = useState<GraphSummaryResponse | null>(null);
  const [egoData, setEgoData] = useState<GraphNeighborsResponse | null>(null);

  const handleLoadGraphSample = useCallback(async () => {
    setLoading(true);
    setLoadError(null);
    try {
      const [res, summary] = await Promise.all([
        fetchBuildings({
          region: selectedRegion === "all" ? undefined : selectedRegion,
          limit: sampleLimit,
          offset: 0,
        }),
        fetchGraphSummary().catch(() => null),
      ]);
      setNodes(res.items);
      if (summary) setGraphSummary(summary);
      if (selectedBuildingId) {
        const ego = await fetchBuildingNeighbors(selectedBuildingId, { hops: 1, limit: 80 }).catch(() => null);
        setEgoData(ego);
      }
    } catch (err) {
      if (err instanceof DashboardApiError) {
        setLoadError({ code: err.status, message: err.detail || err.message });
      } else {
        setLoadError({
          code: null,
          message: err instanceof Error ? err.message : "Unable to load spatial graph sample.",
        });
      }
    } finally {
      setLoading(false);
    }
  }, [selectedRegion, sampleLimit, selectedBuildingId]);

  const degreeStats = useMemo(() => {
    const withDegree = nodes.filter(
      (n) => typeof n.spatial_degree === "number" && Number.isFinite(n.spatial_degree),
    );
    if (withDegree.length === 0) {
      return {
        sampled: nodes.length,
        withDegreeCount: 0,
        meanDegree: null as number | null,
        maxDegree: null as number | null,
        isolatedCount: null as number | null,
        buckets: [] as { label: string; count: number }[],
      };
    }

    const degrees = withDegree.map((n) => Number(n.spatial_degree));
    const sum = degrees.reduce((a, b) => a + b, 0);
    const maxD = Math.max(...degrees);
    const isolated = degrees.filter((d) => d === 0).length;

    const bucketMap = new Map<string, number>();
    degrees.forEach((d) => {
      const key = d === 0 ? "0" : d <= 5 ? "1–5" : d <= 10 ? "6–10" : d <= 20 ? "11–20" : "21+";
      bucketMap.set(key, (bucketMap.get(key) ?? 0) + 1);
    });
    const order = ["0", "1–5", "6–10", "11–20", "21+"];
    const buckets = order
      .filter((k) => bucketMap.has(k))
      .map((label) => ({ label, count: bucketMap.get(label) ?? 0 }));

    return {
      sampled: nodes.length,
      withDegreeCount: withDegree.length,
      meanDegree: sum / degrees.length,
      maxDegree: maxD,
      isolatedCount: isolated,
      buckets,
    };
  }, [nodes]);

  const histogramOption = useMemo<EChartsOption>(() => ({
    tooltip: { trigger: "axis" },
    grid: { left: 48, right: 16, top: 20, bottom: 34 },
    xAxis: {
      type: "category",
      name: "Degree",
      data: degreeStats.buckets.map((b) => b.label),
      axisLabel: { color: isDark ? "#9bb0ca" : "#475569" },
    },
    yAxis: {
      type: "value",
      axisLabel: { color: isDark ? "#9bb0ca" : "#475569" },
      splitLine: { lineStyle: { color: isDark ? "rgba(148,163,184,0.12)" : "#e2e8f0" } },
    },
    series: [
      {
        name: "Buildings",
        type: "bar",
        data: degreeStats.buckets.map((b) => b.count),
        itemStyle: { color: isDark ? "#22d3ee" : "#0891b2", borderRadius: [4, 4, 0, 0] },
      },
    ],
  }), [degreeStats.buckets, isDark]);

  // Draw crisp Canvas ego-network view strictly from loaded API records (no fake edges)
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const width = canvas.clientWidth || 600;
    const height = canvas.clientHeight || 360;
    canvas.width = width * dpr;
    canvas.height = height * dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

    ctx.fillStyle = isDark ? "#07101f" : "#f7f9fc";
    ctx.fillRect(0, 0, width, height);

    // Subtle polar grid
    const cx = width / 2;
    const cy = height / 2;
    ctx.strokeStyle = isDark ? "rgba(148,163,184,0.09)" : "rgba(15,23,42,0.08)";
    ctx.lineWidth = 1;
    [60, 115, 165].forEach((r) => {
      ctx.beginPath();
      ctx.arc(cx, cy, r, 0, Math.PI * 2);
      ctx.stroke();
    });

    const activeNode =
      nodes.find((n) => String(n.building_id) === selectedBuildingId) ?? nodes[0] ?? null;

    if (!activeNode) {
      ctx.fillStyle = isDark ? "#839bb8" : "#52647a";
      ctx.font = '500 13px "DM Sans", sans-serif';
      ctx.textAlign = "center";
      ctx.fillText("Load a live building sample to plot graph nodes and ego connections.", cx, cy);
      return;
    }

    const neighborIds = Array.isArray(activeNode.neighbors) ? activeNode.neighbors : [];
    const ringItems =
      neighborIds.length > 0
        ? neighborIds.slice(0, 16).map((id) => ({ id: String(id), connected: true }))
        : nodes
            .filter((n) => String(n.building_id) !== String(activeNode.building_id))
            .slice(0, 16)
            .map((n) => ({
              id: String(n.building_id),
              connected: false,
            }));

    const radius = Math.min(width, height) * 0.34;
    ringItems.forEach((item, idx) => {
      const ang = (idx / Math.max(ringItems.length, 1)) * Math.PI * 2 - Math.PI / 2;
      const nx = cx + Math.cos(ang) * radius;
      const ny = cy + Math.sin(ang) * radius;

      if (item.connected) {
        ctx.strokeStyle = isDark ? "rgba(34,211,238,0.45)" : "rgba(8,145,178,0.45)";
        ctx.lineWidth = 1.4;
        ctx.beginPath();
        ctx.moveTo(cx, cy);
        ctx.lineTo(nx, ny);
        ctx.stroke();
      }

      ctx.fillStyle = item.connected
        ? isDark ? "#2dd4bf" : "#0d9488"
        : isDark ? "#475569" : "#94a3b8";
      ctx.beginPath();
      ctx.arc(nx, ny, item.connected ? 6 : 4, 0, Math.PI * 2);
      ctx.fill();

      ctx.fillStyle = isDark ? "#9bb0ca" : "#475569";
      ctx.font = '400 10px "DM Mono", monospace';
      ctx.textAlign = "center";
      ctx.fillText(item.id.slice(0, 8), nx, ny + 15);
    });

    // Center focal building node
    ctx.fillStyle = isDark ? "#22d3ee" : "#0891b2";
    ctx.beginPath();
    ctx.arc(cx, cy, 11, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = isDark ? "#eef4fb" : "#0f172a";
    ctx.font = '600 11px "DM Mono", monospace';
    ctx.textAlign = "center";
    ctx.fillText(`ID ${String(activeNode.building_id)}`, cx, cy + 26);

    if (neighborIds.length === 0) {
      ctx.fillStyle = isDark ? "#839bb8" : "#52647a";
      ctx.font = '400 11px "DM Sans", sans-serif';
      ctx.fillText("No explicit neighbor edge list returned — showing unconnected sample nodes.", cx, height - 16);
    }
  }, [nodes, selectedBuildingId, isDark]);

  return (
    <div className="st-module">
      <header className="st-module-header">
        <div>
          <div className="st-meta-line">
            <span>WORKSPACE 04</span>
            <span className="st-meta-sep">·</span>
            <span>PROXIMITY GRAPH TOPOLOGY</span>
            <span className="st-meta-sep">·</span>
            <span>/API/V1/BUILDINGS</span>
          </div>
          <h1 className="st-module-title">Spatial Network</h1>
          <p className="st-module-desc">
            Inspect building spatial-degree distributions, isolated structures,
            and ego-network neighbourhoods sourced from the FastAPI backend. No
            synthetic graph edges are drawn when edge payloads are absent.
          </p>
        </div>

        <div className="st-module-actions">
          <span className={`st-inline-status ${apiOnline ? "is-online" : "is-warn"}`}>
            {apiOnline ? "● Graph Service Online" : "▲ Requires Backend"}
          </span>
          <button
            type="button"
            className="st-btn-ghost"
            disabled={nodes.length === 0}
            onClick={() =>
              exportCsvRows(
                `spatial_network_sample_${selectedRegion}.csv`,
                nodes as Array<Record<string, unknown>>,
              )
            }
          >
            <Download size={14} aria-hidden="true" />
            <span>Export CSV</span>
          </button>
          <button
            type="button"
            className="st-btn-primary"
            disabled={loading}
            onClick={() => void handleLoadGraphSample()}
          >
            <RefreshCw size={14} className={loading ? "spin" : ""} aria-hidden="true" />
            <span>{loading ? "Loading…" : "Load Graph Sample"}</span>
          </button>
        </div>
      </header>

      <div className="st-context-strip">
        <div className="st-context-group">
          <span className="st-context-label">Region Scope</span>
          <div className="st-segmented" role="group" aria-label="Filter graph region">
            {(["all", "antakya", "jindires", "nurdagi"] as StudyRegionFilter[]).map((r) => (
              <button
                key={r}
                type="button"
                className={selectedRegion === r ? "active" : ""}
                onClick={() => onChangeRegion(r)}
              >
                {r === "all" ? "All Regions" : formatRegionName(r)}
              </button>
            ))}
          </div>
        </div>
        <label className="st-range-field">
          <span>Sample Size: {sampleLimit}</span>
          <input
            type="range"
            min={25}
            max={250}
            step={25}
            value={sampleLimit}
            onChange={(e) => setSampleLimit(Number(e.target.value))}
          />
        </label>
      </div>

      {apiError && (
        <ErrorBanner statusCode={apiStatusCode} message={apiError} onRetry={onRetry} />
      )}
      {loadError && (
        <ErrorBanner
          statusCode={loadError.code}
          message={loadError.message}
          loading={loading}
          onRetry={() => void handleLoadGraphSample()}
        />
      )}

      <div className="st-grid-4">
        <div className="st-card">
          <span className="st-kpi-label">SAMPLED NODES</span>
          <strong className="st-kpi-value">{formatCount(degreeStats.sampled || null)}</strong>
          <small className="st-card-sub">Returned by /api/v1/buildings</small>
        </div>
        <div className="st-card">
          <span className="st-kpi-label">MEAN SPATIAL DEGREE</span>
          <strong className="st-kpi-value">{formatDecimal(degreeStats.meanDegree, 2)}</strong>
          <small className="st-card-sub">{degreeStats.withDegreeCount} nodes with degree</small>
        </div>
        <div className="st-card">
          <span className="st-kpi-label">MAX DEGREE</span>
          <strong className="st-kpi-value">{formatCount(degreeStats.maxDegree)}</strong>
          <small className="st-card-sub">Within loaded sample</small>
        </div>
        <div className="st-card">
          <span className="st-kpi-label">ISOLATED BUILDINGS</span>
          <strong className="st-kpi-value">{formatCount(degreeStats.isolatedCount)}</strong>
          <small className="st-card-sub">spatial_degree = 0</small>
        </div>
      </div>

      <div className="st-network-layout">
        <div className="st-card">
          <div className="st-card-head">
            <div>
              <h2 className="st-card-title">Focal Building Ego-Network</h2>
              <p className="st-card-sub">
                {graphSummary
                  ? `50m Graph: ${formatCount(graphSummary.node_count)} nodes · ${formatCount(graphSummary.undirected_edges)} undirected edges · ${formatCount(graphSummary.isolated_nodes)} isolated`
                  : "Draws verified neighbor edges from /api/v1/graph/building/{id}/neighbors"}
              </p>
            </div>
            <Waypoints size={16} aria-hidden="true" />
          </div>
          {egoData && (
            <div className="st-meta-line" style={{ marginBottom: 8 }}>
              <strong>Center:</strong> <code>{egoData.center_building_id}</code>
              <span className="st-meta-sep">·</span>
              <strong>Degree:</strong> {egoData.center_degree}
              <span className="st-meta-sep">·</span>
              <strong>Loaded Nodes:</strong> {egoData.nodes.length}
              <span className="st-meta-sep">·</span>
              <strong>Edges:</strong> {egoData.edges.length}
            </div>
          )}
          <canvas
            ref={canvasRef}
            className="st-network-canvas"
            aria-label="Spatial proximity ego-network canvas"
          />
        </div>

        <div className="st-card">
          <h2 className="st-card-title">Degree Distribution</h2>
          {degreeStats.buckets.length > 0 ? (
            <EChartSurface
              option={histogramOption}
              height={320}
              theme={theme}
              ariaLabel="Spatial graph degree distribution histogram"
            />
          ) : (
            <EmptyState
              title="Degree histogram unavailable"
              description="Load a live building sample containing spatial_degree fields from the FastAPI backend."
            />
          )}
        </div>
      </div>

      {nodes.length > 0 && (
        <div className="st-card">
          <h2 className="st-card-title">Sampled Graph Nodes ({nodes.length})</h2>
          <div className="st-table-wrap">
            <table className="st-table">
              <thead>
                <tr>
                  <th>building_id</th>
                  <th>Region</th>
                  <th>Degree</th>
                  <th>damage_lev</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {nodes.slice(0, 25).map((n, idx) => {
                  const id = String(n.building_id ?? idx);
                  return (
                    <tr
                      key={id}
                      className={`is-clickable ${id === selectedBuildingId ? "is-selected" : ""}`}
                      onClick={() => onSelectBuilding(id, n)}
                    >
                      <td><code>{id}</code></td>
                      <td>{formatRegionName(String(n.region ?? ""))}</td>
                      <td>{typeof n.spatial_degree === "number" ? n.spatial_degree : "—"}</td>
                      <td>{String(n.damage_lev ?? n.damage_class ?? "—")}</td>
                      <td>
                        <button
                          type="button"
                          className="st-link-btn"
                          onClick={(e) => {
                            e.stopPropagation();
                            onSelectBuilding(id, n);
                            onNavigatePage("buildings");
                          }}
                        >
                          Open 3D Twin
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <div className="st-disclaimer">
        <ShieldAlert size={16} aria-hidden="true" />
        <span>
          Proximity graphs reflect geographic distance relationships between
          building footprints—not verified physical utility, road, or structural
          load-bearing connections.
        </span>
      </div>
    </div>
  );
}

export default SpatialNetwork;
