import {
  Suspense,
  lazy,
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { MotionConfig } from "motion/react";
import { Compass, ShieldAlert, BarChart3 } from "lucide-react";
import type { DashboardData, PageId } from "./types/dashboard";
import { NAV_ITEMS } from "./config/navigation";
import { BOOT_SESSION_KEY } from "./config/motion";
import {
  fetchDashboardData,
  formatRegionName,
  isApiHealthy,
} from "./services/dashboardApi";
import { useObservatoryState } from "./hooks/useObservatoryState";
import { ObservatoryShell } from "./components/shell/ObservatoryShell";
import { BootSequence } from "./components/motion/BootSequence";
import { PageTransition } from "./components/motion/PageTransition";
import { Overview } from "./pages/Overview";

const SpatialExplorer = lazy(() =>
  import("./pages/SpatialExplorer").then((m) => ({
    default: m.SpatialExplorer,
  })),
);
const DamageIntelligence = lazy(() =>
  import("./pages/DamageIntelligence").then((m) => ({
    default: m.DamageIntelligence,
  })),
);
const InspectionIntelligence = lazy(() =>
  import("./pages/InspectionIntelligence").then((m) => ({
    default: m.InspectionIntelligence,
  })),
);
const SimulationLaboratory = lazy(() =>
  import("./pages/SimulationLaboratory").then((m) => ({
    default: m.SimulationLaboratory,
  })),
);
const ResearchEvidence = lazy(() =>
  import("./pages/ResearchEvidence").then((m) => ({
    default: m.ResearchEvidence,
  })),
);

function shouldShowBootInitially(): boolean {
  if (typeof window === "undefined") return false;
  if (window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) {
    return false;
  }
  try {
    return window.sessionStorage.getItem(BOOT_SESSION_KEY) !== "1";
  } catch {
    return false;
  }
}

function isEditableElement(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false;
  const tag = target.tagName;
  if (
    tag === "INPUT" ||
    tag === "TEXTAREA" ||
    tag === "SELECT" ||
    target.isContentEditable
  ) {
    return true;
  }
  return Boolean(target.closest("[contenteditable='true']"));
}

export default function App() {
  const {
    activePage,
    selectPage,
    activeTheme,
    toggleTheme,
    mobileNavOpen,
    setMobileNavOpen,
    panelLayout,
    setPanelPosition,
    setPanelSnap,
    togglePanelMinimize,
    resetPanelLayout,
    isLayoutModified,
    inspectorTarget,
    setInspectorTarget,
    closeInspector,
  } = useObservatoryState();

  const [bootVisible, setBootVisible] = useState<boolean>(
    shouldShowBootInitially,
  );
  const [data, setData] = useState<DashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [apiError, setApiError] = useState("");
  const [lastUpdated, setLastUpdated] = useState("");

  const abortRef = useRef<AbortController | null>(null);

  const runFetch = useCallback(async (signal: AbortSignal) => {
    try {
      const result = await fetchDashboardData(signal);
      if (signal.aborted) return;

      setData(result);
      setApiError("");
      setLastUpdated(
        new Date(result.fetchedAt).toLocaleTimeString([], {
          hour: "2-digit",
          minute: "2-digit",
          second: "2-digit",
        }),
      );
    } catch (error) {
      if (error instanceof DOMException && error.name === "AbortError") return;
      setApiError(
        error instanceof Error
          ? error.message
          : "Unable to connect to the SeismoTwin API.",
      );
    } finally {
      if (!signal.aborted) {
        setLoading(false);
      }
    }
  }, []);

  const loadDashboard = useCallback(async () => {
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;

    setLoading(true);
    setApiError("");
    await runFetch(controller.signal);
  }, [runFetch]);

  useEffect(() => {
    const controller = new AbortController();
    abortRef.current = controller;

    fetchDashboardData(controller.signal)
      .then((result) => {
        if (controller.signal.aborted) return;
        setData(result);
        setApiError("");
        setLastUpdated(
          new Date(result.fetchedAt).toLocaleTimeString([], {
            hour: "2-digit",
            minute: "2-digit",
            second: "2-digit",
          }),
        );
      })
      .catch((error: unknown) => {
        if (error instanceof DOMException && error.name === "AbortError") return;
        setApiError(
          error instanceof Error
            ? error.message
            : "Unable to connect to the SeismoTwin API.",
        );
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoading(false);
        }
      });

    return () => {
      controller.abort();
    };
  }, []);

  useEffect(() => {
    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        if (inspectorTarget) {
          closeInspector();
          return;
        }
        if (mobileNavOpen) {
          setMobileNavOpen(false);
        }
        return;
      }

      if (event.metaKey || event.ctrlKey || event.altKey) return;
      if (isEditableElement(event.target)) return;

      const idx = Number(event.key) - 1;
      if (
        Number.isInteger(idx) &&
        idx >= 0 &&
        idx < NAV_ITEMS.length &&
        event.key >= "1" &&
        event.key <= "6"
      ) {
        const targetPage: PageId = NAV_ITEMS[idx].id;
        selectPage(targetPage);
      }
    }

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [
    inspectorTarget,
    closeInspector,
    mobileNavOpen,
    setMobileNavOpen,
    selectPage,
  ]);

  const handleBootComplete = useCallback(() => {
    setBootVisible(false);
    try {
      window.sessionStorage.setItem(BOOT_SESSION_KEY, "1");
    } catch {
      // Ignore storage restrictions
    }
  }, []);

  const currentPageConfig =
    NAV_ITEMS.find((item) => item.id === activePage) ?? NAV_ITEMS[0];

  const apiOnline = isApiHealthy(data?.health ?? null) && !apiError;
  const buildingCount = data?.overview.building_count ?? null;

  const overviewDockContent = useMemo(() => {
    if (activePage !== "overview") return null;

    const regions = data?.regions.regions ?? [];
    const mlp = data?.overview.model_metrics?.mlp;
    const gcn = data?.overview.model_metrics?.gcn;

    return (
      <>
        <div className="dock-group">
          <span className="dock-label">
            <Compass size={12} aria-hidden="true" />
            REGIONS
          </span>
          {regions.map((region) => {
            const selected =
              inspectorTarget?.kind === "region" &&
              inspectorTarget.regionName === region.region;
            return (
              <button
                key={region.region}
                type="button"
                className={`dock-btn ${selected ? "active" : ""}`}
                onClick={() =>
                  setInspectorTarget(
                    selected
                      ? null
                      : {
                          kind: "region",
                          regionName: region.region,
                          regionSummary: region,
                          totalBuildings: buildingCount,
                        },
                  )
                }
              >
                {formatRegionName(region.region)}
              </button>
            );
          })}
        </div>

        <span className="dock-sep" aria-hidden="true" />

        <div className="dock-group">
          <button
            type="button"
            className={`dock-btn ${
              inspectorTarget?.kind === "model-evidence" ? "active" : ""
            }`}
            disabled={!mlp || !gcn}
            onClick={() => {
              if (!mlp || !gcn) return;
              setInspectorTarget(
                inspectorTarget?.kind === "model-evidence"
                  ? null
                  : { kind: "model-evidence", mlp, gcn },
              );
            }}
          >
            <BarChart3 size={12} aria-hidden="true" />
            <span>Recall Evidence</span>
          </button>

          <button
            type="button"
            className={`dock-btn dock-btn-amber ${
              inspectorTarget?.kind === "qualification" ? "active" : ""
            }`}
            onClick={() =>
              setInspectorTarget(
                inspectorTarget?.kind === "qualification"
                  ? null
                  : {
                      kind: "qualification",
                      uncertainty: data?.overview.uncertainty,
                      researchQualification:
                        data?.overview.research_qualification,
                      buildingCount,
                      health: data?.health ?? null,
                    },
              )
            }
          >
            <ShieldAlert size={12} aria-hidden="true" />
            <span>Qualification</span>
          </button>
        </div>
      </>
    );
  }, [activePage, data, buildingCount, inspectorTarget, setInspectorTarget]);

  return (
    <MotionConfig reducedMotion="user">
      <BootSequence visible={bootVisible} onComplete={handleBootComplete} />

      <ObservatoryShell
        activePage={activePage}
        currentPageConfig={currentPageConfig}
        onSelectPage={selectPage}
        theme={activeTheme}
        onToggleTheme={toggleTheme}
        mobileNavOpen={mobileNavOpen}
        onOpenMobileNav={() => setMobileNavOpen(true)}
        onCloseMobileNav={() => setMobileNavOpen(false)}
        onRefresh={() => void loadDashboard()}
        onResetLayout={resetPanelLayout}
        isLayoutModified={isLayoutModified}
        loading={loading}
        apiOnline={apiOnline}
        apiError={apiError}
        lastUpdated={lastUpdated}
        buildingCount={buildingCount}
        inspectorTarget={inspectorTarget}
        onCloseInspector={closeInspector}
        dockContent={overviewDockContent}
      >
        {(boundsRef) => (
          <PageTransition pageKey={activePage}>
            <Suspense
              fallback={
                <div className="route-fallback" role="status">
                  Loading module…
                </div>
              }
            >
              {activePage === "overview" && (
                <Overview
                  data={data}
                  loading={loading}
                  apiError={apiError}
                  onRetry={() => void loadDashboard()}
                  theme={activeTheme}
                  boundsRef={boundsRef}
                  panelLayout={panelLayout}
                  onPanelDragEnd={setPanelPosition}
                  onPanelSnap={setPanelSnap}
                  onPanelToggleMinimize={togglePanelMinimize}
                  onInspect={setInspectorTarget}
                />
              )}
              {activePage === "spatial-explorer" && <SpatialExplorer />}
              {activePage === "damage-intelligence" && <DamageIntelligence />}
              {activePage === "inspection-intelligence" && (
                <InspectionIntelligence />
              )}
              {activePage === "simulation-laboratory" && (
                <SimulationLaboratory />
              )}
              {activePage === "research-evidence" && <ResearchEvidence />}
            </Suspense>
          </PageTransition>
        )}
      </ObservatoryShell>
    </MotionConfig>
  );
}
