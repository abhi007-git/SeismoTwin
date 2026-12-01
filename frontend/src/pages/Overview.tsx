import {
  Activity,
  AlertTriangle,
  BrainCircuit,
  Building2,
  Compass,
  RefreshCw,
} from "lucide-react";
import type { RefObject } from "react";
import type {
  DashboardData,
  InspectorTarget,
  OverviewPanelId,
  PanelLayoutMap,
  PanelSnapSlot,
  ThemeMode,
} from "../types/dashboard";
import {
  formatCount,
  formatPercent,
  formatRegionName,
} from "../services/dashboardApi";
import { FloatingPanel } from "../components/shell/FloatingPanel";
import { MetricCard } from "../components/dashboard/MetricCard";
import { RegionalInventory } from "../components/dashboard/RegionalInventory";
import { DamageDistribution } from "../components/dashboard/DamageDistribution";
import { ModelPerformance } from "../components/dashboard/ModelPerformance";
import { ResearchStatus } from "../components/dashboard/ResearchStatus";

interface OverviewProps {
  data: DashboardData | null;
  loading: boolean;
  apiError: string;
  apiStatusCode?: number | null;
  onRetry: () => void;
  theme: ThemeMode;
  boundsRef: RefObject<HTMLDivElement | null>;
  panelLayout: PanelLayoutMap;
  focusOrder: OverviewPanelId[];
  onFocusPanel: (id: OverviewPanelId) => void;
  onPanelDragEnd: (id: OverviewPanelId, x: number, y: number) => void;
  onPanelSnap: (id: OverviewPanelId, snap: PanelSnapSlot) => void;
  onPanelToggleMinimize: (id: OverviewPanelId) => void;
  onInspect: (target: InspectorTarget) => void;
}

export function Overview({
  data,
  loading,
  apiError,
  apiStatusCode = null,
  onRetry,
  theme,
  boundsRef,
  panelLayout,
  focusOrder,
  onFocusPanel,
  onPanelDragEnd,
  onPanelSnap,
  onPanelToggleMinimize,
  onInspect,
}: OverviewProps) {
  const overview = data?.overview;
  const regionsList = data?.regions.regions ?? [];
  const health = data?.health ?? null;

  const mlp = overview?.model_metrics?.mlp;
  const gcn = overview?.model_metrics?.gcn;

  const buildingCount = overview?.building_count ?? null;
  const regionCount =
    overview?.region_count ??
    (regionsList.length > 0 ? regionsList.length : null);

  const regionNamesLine =
    regionsList.length > 0
      ? regionsList.map((r) => formatRegionName(r.region)).join(" · ")
      : overview?.regions
        ? Object.keys(overview.regions).map(formatRegionName).join(" · ")
        : "Awaiting regional roster";

  const largestRegion =
    regionsList.length > 0
      ? [...regionsList].sort((a, b) => b.building_count - a.building_count)[0]
      : null;

  const macroDelta =
    mlp && gcn ? (gcn.macro_f1 - mlp.macro_f1) * 100 : null;

  const gcnDeltaBadge =
    macroDelta !== null
      ? {
          label: `${macroDelta >= 0 ? "+" : ""}${macroDelta.toFixed(1)} pp vs MLP`,
          tone:
            macroDelta > 0.05
              ? ("positive" as const)
              : macroDelta < -0.05
                ? ("negative" as const)
                : ("neutral" as const),
        }
      : undefined;

  return (
    <div className="overview-observatory">
      {apiError && (
        <div className="api-error-banner observatory-error-banner" role="alert">
          <AlertTriangle size={18} aria-hidden="true" />
          <div className="api-error-copy">
            <strong>
              {apiStatusCode === 503
                ? "FastAPI Research Backend Not Configured (503)"
                : "Backend Telemetry Unavailable"}
            </strong>
            <span>
              {apiStatusCode === 503
                ? `${apiError} Configure FASTAPI_BACKEND_URL on the server to connect the Python FastAPI service. No synthetic fallback data is shown.`
                : `${apiError} Ensure the FastAPI backend server is configured and reachable.`}
            </span>
          </div>
          <button
            type="button"
            className="retry-button"
            onClick={onRetry}
            disabled={loading}
          >
            <RefreshCw size={13} className={loading ? "spin" : ""} />
            <span>Retry</span>
          </button>
        </div>
      )}

      <div className="floating-panels-layer">
        <FloatingPanel
          id="telemetry-regional"
          kicker="OBSERVATORY TELEMETRY · OVERVIEW + REGIONS"
          title="Inventory & Regional Footprints"
          badge={buildingCount !== null ? formatCount(buildingCount) : undefined}
          state={panelLayout["telemetry-regional"]}
          boundsRef={boundsRef}
          focusOrder={focusOrder}
          onFocus={() => onFocusPanel("telemetry-regional")}
          onDragEndPosition={(x, y) => onPanelDragEnd("telemetry-regional", x, y)}
          onSnapChange={(snap) => onPanelSnap("telemetry-regional", snap)}
          onToggleMinimize={() => onPanelToggleMinimize("telemetry-regional")}
          variant="standard"
        >
          <section
            className="metrics-grid metrics-grid-compact"
            aria-label="Key telemetry metrics"
          >
            <MetricCard
              label="BUILDINGS ANALYSED"
              value={buildingCount}
              format="integer"
              sublabel="Integrated footprint records"
              secondaryStats={[
                {
                  label: "Disagreement",
                  value: formatCount(
                    overview?.uncertainty?.model_disagreement_count,
                  ),
                },
                {
                  label: "Entropy",
                  value:
                    overview?.uncertainty?.mean_normalized_entropy !== undefined
                      ? overview.uncertainty.mean_normalized_entropy.toFixed(3)
                      : "—",
                },
              ]}
              icon={Building2}
              accent="cyan"
              loading={loading && !overview}
              index={0}
            />

            <MetricCard
              label="STUDY REGIONS"
              value={regionCount}
              format="integer"
              sublabel={regionNamesLine}
              secondaryStats={[
                {
                  label: "Primary",
                  value: largestRegion
                    ? formatRegionName(largestRegion.region)
                    : "—",
                },
                {
                  label: "Records",
                  value: largestRegion
                    ? formatCount(largestRegion.building_count)
                    : "—",
                },
              ]}
              icon={Compass}
              accent="teal"
              loading={loading && !overview}
              index={1}
            />

            <MetricCard
              label="MLP MACRO-F1"
              value={mlp?.macro_f1}
              format="percent"
              decimals={1}
              sublabel="Tabular baseline"
              secondaryStats={[
                { label: "Acc", value: formatPercent(mlp?.accuracy) },
                {
                  label: "Bal. Acc",
                  value: formatPercent(mlp?.balanced_accuracy),
                },
              ]}
              icon={Activity}
              accent="indigo"
              loading={loading && !overview}
              index={2}
            />

            <MetricCard
              label="GCN MACRO-F1"
              value={gcn?.macro_f1}
              format="percent"
              decimals={1}
              sublabel="Spatial-graph model"
              delta={gcnDeltaBadge}
              secondaryStats={[
                { label: "Acc", value: formatPercent(gcn?.accuracy) },
                {
                  label: "Bal. Acc",
                  value: formatPercent(gcn?.balanced_accuracy),
                },
              ]}
              icon={BrainCircuit}
              accent="amber"
              loading={loading && !overview}
              index={3}
            />
          </section>

          <RegionalInventory
            regions={regionsList}
            totalBuildings={buildingCount}
            theme={theme}
            loading={loading && !data}
          />

          {regionsList.length > 0 && (
            <div className="panel-inline-actions">
              <span>Inspect region breakdown:</span>
              {regionsList.map((region) => (
                <button
                  key={region.region}
                  type="button"
                  className="inline-inspect-btn"
                  onClick={() =>
                    onInspect({
                      kind: "region",
                      regionName: region.region,
                      regionSummary: region,
                      totalBuildings: buildingCount,
                    })
                  }
                >
                  {formatRegionName(region.region)}
                </button>
              ))}
            </div>
          )}
        </FloatingPanel>

        <FloatingPanel
          id="damage-uncertainty"
          kicker="CLASS IMBALANCE · DAMAGE_CLASS_DISTRIBUTION"
          title="Damage Distribution & Uncertainty"
          badge={
            overview?.uncertainty
              ? `H=${overview.uncertainty.mean_normalized_entropy.toFixed(3)}`
              : undefined
          }
          state={panelLayout["damage-uncertainty"]}
          boundsRef={boundsRef}
          focusOrder={focusOrder}
          onFocus={() => onFocusPanel("damage-uncertainty")}
          onDragEndPosition={(x, y) => onPanelDragEnd("damage-uncertainty", x, y)}
          onSnapChange={(snap) => onPanelSnap("damage-uncertainty", snap)}
          onToggleMinimize={() => onPanelToggleMinimize("damage-uncertainty")}
          variant="standard"
        >
          <DamageDistribution
            distribution={overview?.damage_class_distribution}
            theme={theme}
            loading={loading && !data}
          />
        </FloatingPanel>

        <FloatingPanel
          id="model-evidence"
          kicker="SPATIALLY BLOCKED VALIDATION · CLASS 2 & 4 RECALL"
          title="MLP vs. GCN & Class-Wise Evidence"
          badge={
            gcn ? `GCN F1 ${formatPercent(gcn.macro_f1)}` : undefined
          }
          state={panelLayout["model-evidence"]}
          boundsRef={boundsRef}
          focusOrder={focusOrder}
          onFocus={() => onFocusPanel("model-evidence")}
          onDragEndPosition={(x, y) => onPanelDragEnd("model-evidence", x, y)}
          onSnapChange={(snap) => onPanelSnap("model-evidence", snap)}
          onToggleMinimize={() => onPanelToggleMinimize("model-evidence")}
          variant="wide"
        >
          <ModelPerformance
            mlp={mlp}
            gcn={gcn}
            theme={theme}
            loading={loading && !data}
          />

          {mlp && gcn && (
            <div className="panel-inline-actions">
              <button
                type="button"
                className="inline-inspect-btn"
                onClick={() =>
                  onInspect({
                    kind: "model-evidence",
                    mlp,
                    gcn,
                  })
                }
              >
                Open Model Dossier in Inspector
              </button>
            </div>
          )}
        </FloatingPanel>

        <FloatingPanel
          id="research-provenance"
          kicker="PROVENANCE & SCOPE BOUNDARY"
          title="Uncertainty & Research Qualification"
          badge="OUT-OF-FOLD CV"
          state={panelLayout["research-provenance"]}
          boundsRef={boundsRef}
          focusOrder={focusOrder}
          onFocus={() => onFocusPanel("research-provenance")}
          onDragEndPosition={(x, y) =>
            onPanelDragEnd("research-provenance", x, y)
          }
          onSnapChange={(snap) => onPanelSnap("research-provenance", snap)}
          onToggleMinimize={() => onPanelToggleMinimize("research-provenance")}
          variant="compact"
        >
          <ResearchStatus
            uncertainty={overview?.uncertainty}
            researchQualification={overview?.research_qualification}
            buildingCount={buildingCount}
            health={health}
            loading={loading && !data}
          />

          <div className="panel-inline-actions">
            <button
              type="button"
              className="inline-inspect-btn"
              onClick={() =>
                onInspect({
                  kind: "qualification",
                  uncertainty: overview?.uncertainty,
                  researchQualification: overview?.research_qualification,
                  buildingCount,
                  health,
                })
              }
            >
              Open Qualification Dossier
            </button>
          </div>
        </FloatingPanel>
      </div>
    </div>
  );
}
