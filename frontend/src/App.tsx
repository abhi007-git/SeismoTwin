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
import { AlertTriangle, BarChart3, Compass, ShieldAlert } from "lucide-react";
import type { DashboardData, PageId } from "./types/dashboard";
import { NAV_ITEMS } from "./config/navigation";
import { BOOT_SESSION_KEY } from "./config/motion";
import {
  DashboardApiError,
  fetchDashboardData,
  formatRegionName,
  isApiHealthy,
} from "./services/dashboardApi";
import { useObservatoryState } from "./hooks/useObservatoryState";
import { ObservatoryShell } from "./components/shell/ObservatoryShell";
import { BootSequence } from "./components/motion/BootSequence";
import { PageTransition } from "./components/motion/PageTransition";
import { Overview } from "./pages/Overview";
import { PublicPortalPlaceholder } from "./pages/PublicPortalPlaceholder";

const SpatialExplorer = lazy(() =>
  import("./pages/SpatialExplorer").then((m) => ({
    default: m.SpatialExplorer,
  })),
);
const DamageInspection = lazy(() =>
  import("./pages/DamageInspection").then((m) => ({
    default: m.DamageInspection,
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

function extractApiError(error: unknown): {
  message: string;
  statusCode: number | null;
} {
  if (error instanceof DashboardApiError) {
    return { message: error.message, statusCode: error.status };
  }
  if (error instanceof Error) {
    return { message: error.message, statusCode: null };
  }
  return {
    message: "Unable to connect to the SeismoTwin API.",
    statusCode: null,
  };
}

function executeSharedDashboardRequest(
  controller: AbortController,
  requestId: number,
  requestSeqRef: { current: number },
  abortRef: { current: AbortController | null },
  onSuccess: (result: DashboardData) => void,
  onError: (message: string, statusCode: number | null) => void,
  onSettled: () => void,
): Promise<void> {
  return fetchDashboardData(controller.signal)
    .then((result) => {
      if (controller.signal.aborted || requestId !== requestSeqRef.current) {
        return;
      }
      onSuccess(result);
    })
    .catch((error: unknown) => {
      if (
        controller.signal.aborted ||
        requestId !== requestSeqRef.current ||
        (error instanceof DOMException && error.name === "AbortError")
      ) {
        return;
      }
      const parsed = extractApiError(error);
      onError(parsed.message, parsed.statusCode);
    })
    .finally(() => {
      if (abortRef.current === controller) {
        abortRef.current = null;
      }
      if (!controller.signal.aborted && requestId === requestSeqRef.current) {
        onSettled();
      }
    });
}

export default function App() {
  const {
    routeState,
    activePage,
    damageInspectionTab,
    navigateToPath,
    selectPage,
    selectDamageInspectionTab,
    activeTheme,
    toggleTheme,
    mobileNavOpen,
    setMobileNavOpen,
    panelLayout,
    focusOrder,
    bringPanelToFront,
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
  const [loading, setLoading] = useState(
    () => routeState.kind === "observatory",
  );
  const [apiError, setApiError] = useState("");
  const [apiStatusCode, setApiStatusCode] = useState<number | null>(null);
  const [lastUpdated, setLastUpdated] = useState("");

  const abortRef = useRef<AbortController | null>(null);
  const requestSeqRef = useRef(0);
  const isObservatoryRoute = routeState.kind === "observatory";
  const isDashboardLoading =
    loading || (isObservatoryRoute && data === null && apiError === "");

  const applyDashboardSuccess = useCallback((result: DashboardData) => {
    setData(result);
    setApiError("");
    setApiStatusCode(null);
    setLastUpdated(
      new Date(result.fetchedAt).toLocaleTimeString([], {
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
      }),
    );
  }, []);

  const applyDashboardError = useCallback(
    (message: string, statusCode: number | null) => {
      setData(null);
      setApiError(message);
      setApiStatusCode(statusCode);
    },
    [],
  );

  const applyDashboardSettled = useCallback(() => {
    setLoading(false);
  }, []);

  const loadDashboard = useCallback(async () => {
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    const requestId = ++requestSeqRef.current;

    setLoading(true);
    setApiError("");
    setApiStatusCode(null);

    await executeSharedDashboardRequest(
      controller,
      requestId,
      requestSeqRef,
      abortRef,
      applyDashboardSuccess,
      applyDashboardError,
      applyDashboardSettled,
    );
  }, [applyDashboardSuccess, applyDashboardError, applyDashboardSettled]);

  useEffect(() => {
    if (!isObservatoryRoute) {
      return;
    }

    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    const requestId = ++requestSeqRef.current;

    void executeSharedDashboardRequest(
      controller,
      requestId,
      requestSeqRef,
      abortRef,
      applyDashboardSuccess,
      applyDashboardError,
      applyDashboardSettled,
    );

    return () => {
      requestSeqRef.current += 1;
      abortRef.current?.abort();
      abortRef.current = null;
    };
  }, [
    isObservatoryRoute,
    applyDashboardSuccess,
    applyDashboardError,
    applyDashboardSettled,
  ]);

  useEffect(() => {
    if (!isObservatoryRoute) return;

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
        event.key <= "5"
      ) {
        const targetPage: PageId = NAV_ITEMS[idx].id;
        selectPage(targetPage);
      }
    }

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [
    isObservatoryRoute,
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

  if (routeState.kind === "public") {
    return (
      <MotionConfig reducedMotion="user">
        <PublicPortalPlaceholder
          routeId={routeState.routeId}
          onNavigatePath={navigateToPath}
        />
      </MotionConfig>
    );
  }

  if (routeState.kind === "not-found") {
    return (
      <MotionConfig reducedMotion="user">
        <div className="observatory-shell theme-dark">
          <div className="observatory-coordinate-backdrop" aria-hidden="true">
            <div className="coordinate-graticule" />
          </div>
          <main className="observatory-workspace-bounds">
            <section className="placeholder-panel" aria-labelledby="route-404-title">
              <div className="placeholder-top">
                <div className="placeholder-icon" aria-hidden="true">
                  <AlertTriangle size={24} strokeWidth={1.8} />
                </div>
                <div>
                  <div className="panel-kicker">HTTP 404 · ROUTE NOT FOUND</div>
                  <h1 id="route-404-title">Unknown SeismoTwin Route</h1>
                </div>
              </div>

              <p className="placeholder-description">
                The requested path <code>{routeState.requestedPath}</code> does not
                match a canonical Public Portal or Observatory route.
              </p>

              <div className="placeholder-meta">
                <div className="dock-group">
                  <button
                    type="button"
                    className="dock-btn active"
                    onClick={() => navigateToPath("/")}
                  >
                    Public Scientific Portal (/)
                  </button>
                  <button
                    type="button"
                    className="dock-btn"
                    onClick={() => navigateToPath("/app/overview")}
                  >
                    Observatory Hub (/app/overview)
                  </button>
                </div>
              </div>
            </section>
          </main>
        </div>
      </MotionConfig>
    );
  }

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
        loading={isDashboardLoading}
        apiOnline={apiOnline}
        apiStatusCode={apiStatusCode}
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
                  loading={isDashboardLoading}
                  apiError={apiError}
                  apiStatusCode={apiStatusCode}
                  onRetry={() => void loadDashboard()}
                  theme={activeTheme}
                  boundsRef={boundsRef}
                  panelLayout={panelLayout}
                  focusOrder={focusOrder}
                  onFocusPanel={bringPanelToFront}
                  onPanelDragEnd={setPanelPosition}
                  onPanelSnap={setPanelSnap}
                  onPanelToggleMinimize={togglePanelMinimize}
                  onInspect={setInspectorTarget}
                />
              )}
              {activePage === "spatial-explorer" && <SpatialExplorer />}
              {activePage === "damage-inspection" && (
                <DamageInspection
                  activeTab={damageInspectionTab}
                  onSelectTab={selectDamageInspectionTab}
                />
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
