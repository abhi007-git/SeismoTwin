import {
  lazy,
  Suspense,
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import {
  ArrowRight,
  Compass,
  Info,
  Presentation,
  Search,
} from "lucide-react";
import { MotionConfig } from "motion/react";
import {
  DashboardApiError,
  fetchDashboardData,
  isApiHealthy,
} from "./services/dashboardApi";
import type { DashboardData, PageId } from "./types/dashboard";
import { NAV_ITEMS } from "./config/navigation";
import { OBSERVATORY_ROUTE_PATHS } from "./config/routes";
import { VERIFIED_REGIONS } from "./config/regions";
import { useObservatoryState } from "./hooks/useObservatoryState";
import { ObservatoryShell } from "./components/shell/ObservatoryShell";
import { BootSequence } from "./components/motion/BootSequence";
import { PageTransition } from "./components/motion/PageTransition";
import { LoadingState } from "./components/ui/LoadingState";
import { ErrorBoundary } from "./components/ui/ErrorBoundary";
import { CommandPalette } from "./components/shell/CommandPalette";
import type { CommandItem } from "./components/shell/CommandPalette";
import { PresentationMode } from "./components/shell/PresentationMode";
import { Overview } from "./pages/Overview";
import { PublicPortalPlaceholder } from "./pages/PublicPortalPlaceholder";

const SpatialExplorer = lazy(() => import("./pages/SpatialExplorer"));
const BuildingIntelligence = lazy(() => import("./pages/BuildingIntelligence"));
const SpatialNetwork = lazy(() => import("./pages/SpatialNetwork"));
const DamageInspection = lazy(() => import("./pages/DamageInspection"));
const SimulationLaboratory = lazy(() => import("./pages/SimulationLaboratory"));
const ModelIntelligence = lazy(() => import("./pages/ModelIntelligence"));
const ResearchEvidence = lazy(() => import("./pages/ResearchEvidence"));
const ControlCentre = lazy(() => import("./pages/ControlCentre"));

const BOOT_SESSION_KEY = "seismotwin_observatory_boot_v1";

function shouldPlayInitialBoot(): boolean {
  if (typeof window === "undefined") return false;
  try {
    const params = new URLSearchParams(window.location.search);
    if (params.get("autostart") === "1") return false;
  } catch {
    // Ignore URL parse issues
  }
  try {
    return window.sessionStorage.getItem(BOOT_SESSION_KEY) !== "1";
  } catch {
    return false;
  }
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
    commandPaletteOpen,
    setCommandPaletteOpen,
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
    selectedRegion,
    setSelectedRegion,
    selectedBuildingId,
    selectedBuildingRecord,
    selectBuildingContext,
    presentationModeOpen,
    setPresentationModeOpen,
  } = useObservatoryState();

  const isObservatoryRoute = routeState.kind === "observatory";

  const [bootVisible, setBootVisible] = useState<boolean>(() =>
    isObservatoryRoute ? shouldPlayInitialBoot() : false,
  );
  const [data, setData] = useState<DashboardData | null>(null);
  const [loading, setLoading] = useState<boolean>(isObservatoryRoute);
  const [apiError, setApiError] = useState<string>("");
  const [apiStatusCode, setApiStatusCode] = useState<number | null>(null);

  const activeControllerRef = useRef<AbortController | null>(null);
  const requestSeqRef = useRef<number>(0);

  const executeTelemetryFetch = useCallback((showLoadingState: boolean) => {
    activeControllerRef.current?.abort();
    const controller = new AbortController();
    activeControllerRef.current = controller;
    const seq = ++requestSeqRef.current;

    if (showLoadingState) {
      setLoading(true);
    }

    fetchDashboardData(controller.signal)
      .then((result) => {
        if (controller.signal.aborted || seq !== requestSeqRef.current) {
          return;
        }
        setData(result);
        setApiError("");
        setApiStatusCode(null);
      })
      .catch((err: unknown) => {
        if (controller.signal.aborted || seq !== requestSeqRef.current) {
          return;
        }
        if (err instanceof DOMException && err.name === "AbortError") {
          return;
        }
        if (err instanceof DashboardApiError) {
          setApiStatusCode(err.status);
          setApiError(err.detail || err.message);
        } else {
          setApiStatusCode(null);
          setApiError(
            err instanceof Error
              ? err.message
              : "Unable to reach the SeismoTwin backend API.",
          );
        }
      })
      .finally(() => {
        if (!controller.signal.aborted && seq === requestSeqRef.current) {
          setLoading(false);
        }
      });
  }, []);

  const handleRefresh = useCallback(() => {
    setApiError("");
    setApiStatusCode(null);
    executeTelemetryFetch(true);
  }, [executeTelemetryFetch]);

  useEffect(() => {
    if (!isObservatoryRoute) {
      activeControllerRef.current?.abort();
      activeControllerRef.current = null;
      return;
    }

    activeControllerRef.current?.abort();
    const controller = new AbortController();
    activeControllerRef.current = controller;
    const seq = ++requestSeqRef.current;

    fetchDashboardData(controller.signal)
      .then((result) => {
        if (controller.signal.aborted || seq !== requestSeqRef.current) {
          return;
        }
        setData(result);
        setApiError("");
        setApiStatusCode(null);
      })
      .catch((err: unknown) => {
        if (controller.signal.aborted || seq !== requestSeqRef.current) {
          return;
        }
        if (err instanceof DOMException && err.name === "AbortError") {
          return;
        }
        if (err instanceof DashboardApiError) {
          setApiStatusCode(err.status);
          setApiError(err.detail || err.message);
        } else {
          setApiStatusCode(null);
          setApiError(
            err instanceof Error
              ? err.message
              : "Unable to reach the SeismoTwin backend API.",
          );
        }
      })
      .finally(() => {
        if (!controller.signal.aborted && seq === requestSeqRef.current) {
          setLoading(false);
        }
      });

    return () => {
      controller.abort();
      if (activeControllerRef.current === controller) {
        activeControllerRef.current = null;
      }
    };
  }, [isObservatoryRoute]);

  useEffect(() => {
    if (typeof document === "undefined") return;
    const root = document.documentElement;
    const appliedTheme = isObservatoryRoute ? activeTheme : "dark";
    root.dataset.theme = appliedTheme;
    root.style.colorScheme = appliedTheme;
    root.style.backgroundColor =
      appliedTheme === "light" ? "#f2f5f9" : "#040913";
  }, [isObservatoryRoute, activeTheme]);

  useEffect(() => {
    function handleKeyDown(event: KeyboardEvent) {
      const target = event.target as HTMLElement | null;
      const tag = target?.tagName?.toLowerCase();
      const isEditable =
        tag === "input" ||
        tag === "textarea" ||
        tag === "select" ||
        Boolean(target?.isContentEditable);

      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setCommandPaletteOpen((prev) => !prev);
        return;
      }

      if (event.key === "Escape") {
        if (commandPaletteOpen) {
          setCommandPaletteOpen(false);
          return;
        }
        if (mobileNavOpen) {
          setMobileNavOpen(false);
          return;
        }
        if (inspectorTarget) {
          closeInspector();
          return;
        }
      }

      if (!isObservatoryRoute || isEditable || event.metaKey || event.ctrlKey || event.altKey) {
        return;
      }

      const idx = Number(event.key) - 1;
      if (idx >= 0 && idx < NAV_ITEMS.length) {
        selectPage(NAV_ITEMS[idx].id as PageId);
      }
    }

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [
    isObservatoryRoute,
    commandPaletteOpen,
    mobileNavOpen,
    inspectorTarget,
    setCommandPaletteOpen,
    setMobileNavOpen,
    closeInspector,
    selectPage,
  ]);

  const handleBootComplete = useCallback(() => {
    setBootVisible(false);
    try {
      window.sessionStorage.setItem(BOOT_SESSION_KEY, "1");
    } catch {
      // Ignore storage errors
    }
  }, []);

  const currentPageConfig = useMemo(
    () => NAV_ITEMS.find((item) => item.id === activePage) ?? NAV_ITEMS[0],
    [activePage],
  );

  const apiOnline = isApiHealthy(data?.health ?? null) && !apiError;
  const buildingCount =
    data?.overview?.building_count ?? data?.health?.building_count ?? null;

  const lastUpdated = useMemo(() => {
    if (!data?.fetchedAt) return "";
    const parsed = new Date(data.fetchedAt);
    if (Number.isNaN(parsed.getTime())) return "";
    return parsed.toLocaleTimeString(undefined, {
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
    });
  }, [data]);

  const commandItems = useMemo<CommandItem[]>(
    () => [
      {
        id: "portal-home",
        label: "Public Scientific Portal (3D Globe)",
        group: "PORTAL",
        hint: "/",
        onSelect: () => navigateToPath("/"),
      },
      ...NAV_ITEMS.map((item, idx) => ({
        id: `nav-${item.id}`,
        label: item.label,
        group: item.section,
        hint: `Key ${idx + 1}`,
        onSelect: () => selectPage(item.id),
      })),
      ...Object.values(VERIFIED_REGIONS).map((meta) => ({
        id: `region-${meta.region}`,
        label: `Explore ${meta.label} in Spatial Explorer`,
        group: "REGION",
        hint: `${meta.centroidLat.toFixed(2)}°N`,
        onSelect: () => navigateToPath(OBSERVATORY_ROUTE_PATHS["spatial-explorer"]),
      })),
      {
        id: "open-presentation",
        label: "Launch Presentation Mode (9-Slide Walkthrough)",
        group: "VIEW",
        onSelect: () => setPresentationModeOpen(true),
      },
      {
        id: "toggle-theme",
        label:
          activeTheme === "dark"
            ? "Switch to Scientific Light Theme"
            : "Switch to Observatory Dark Theme",
        group: "VIEW",
        onSelect: toggleTheme,
      },
      {
        id: "refresh-api",
        label: "Refresh Live API Telemetry",
        group: "ACTION",
        onSelect: handleRefresh,
      },
    ],
    [activeTheme, navigateToPath, selectPage, setPresentationModeOpen, toggleTheme, handleRefresh],
  );

  const dockContent = useMemo(() => {
    if (!isObservatoryRoute) return undefined;
    return (
      <div className="dock-group">
        <button
          type="button"
          className="dock-btn"
          onClick={() => navigateToPath("/")}
          title="Return to Public Portal & 3D Earth Globe"
        >
          <Compass size={13} aria-hidden="true" />
          <span>3D Portal</span>
        </button>
        <button
          type="button"
          className="dock-btn"
          onClick={() => setCommandPaletteOpen(true)}
          title="Open Quick Search (Ctrl+K)"
        >
          <Search size={13} aria-hidden="true" />
          <span>
            Jump<span className="st-hide-mobile"> (⌘K)</span>
          </span>
        </button>
        <button
          type="button"
          className="dock-btn"
          onClick={() => setPresentationModeOpen(true)}
          title="Open Guided Presentation Walkthrough"
        >
          <Presentation size={13} aria-hidden="true" />
          <span>Present</span>
        </button>
        <button
          type="button"
          className="dock-btn"
          onClick={() =>
            setInspectorTarget({
              kind: "qualification",
              uncertainty: data?.overview?.uncertainty,
              researchQualification: data?.overview?.research_qualification,
              buildingCount,
              health: data?.health ?? null,
            })
          }
        >
          <Info size={13} aria-hidden="true" />
          <span>Provenance</span>
        </button>
      </div>
    );
  }, [
    isObservatoryRoute,
    navigateToPath,
    setCommandPaletteOpen,
    setPresentationModeOpen,
    setInspectorTarget,
    data,
    buildingCount,
  ]);

  return (
    <MotionConfig reducedMotion="user">
      <CommandPalette
        open={commandPaletteOpen}
        items={commandItems}
        onClose={() => setCommandPaletteOpen(false)}
      />

      <PresentationMode
        open={presentationModeOpen}
        onClose={() => setPresentationModeOpen(false)}
        onOpenWorkspace={selectPage}
      />

      {routeState.kind === "public" && (
        <PublicPortalPlaceholder
          routeId={routeState.routeId}
          onNavigatePath={(path) => navigateToPath(path)}
          apiOnline={apiOnline}
          apiStatusCode={apiStatusCode}
          buildingCount={buildingCount}
        />
      )}

      {routeState.kind === "not-found" && (
        <div className="st-portal" style={{ justifyContent: "center", alignItems: "center", padding: 32 }}>
          <div className="st-card" style={{ maxWidth: 480, width: "100%", textAlign: "center" }}>
            <div className="st-module-kicker">HTTP 404 · ROUTE NOT FOUND</div>
            <h1 className="st-module-title">Page Not Found</h1>
            <p className="st-module-desc">
              The path <code>{routeState.requestedPath}</code> does not match an
              active SeismoTwin portal or observatory module.
            </p>
            <div style={{ display: "flex", gap: 10, justifyContent: "center", flexWrap: "wrap" }}>
              <button
                type="button"
                className="st-btn-primary"
                onClick={() => navigateToPath("/app/overview")}
              >
                <span>Open Observatory</span>
                <ArrowRight size={14} aria-hidden="true" />
              </button>
              <button
                type="button"
                className="st-btn-ghost"
                onClick={() => navigateToPath("/")}
              >
                Portal Home
              </button>
            </div>
          </div>
        </div>
      )}

      {isObservatoryRoute && (
        <>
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
            onRefresh={handleRefresh}
            onResetLayout={resetPanelLayout}
            isLayoutModified={isLayoutModified}
            loading={loading}
            apiOnline={apiOnline}
            apiStatusCode={apiStatusCode}
            apiError={apiError}
            lastUpdated={lastUpdated}
            buildingCount={buildingCount}
            inspectorTarget={inspectorTarget}
            onCloseInspector={closeInspector}
            dockContent={dockContent}
          >
            {(boundsRef) => (
              <ErrorBoundary key={activePage}>
                <PageTransition pageKey={activePage}>
                  <Suspense
                    fallback={
                      <LoadingState
                        message={`Loading ${currentPageConfig.label}…`}
                        lines={3}
                      />
                    }
                  >
                    {activePage === "overview" && (
                      <Overview
                        data={data}
                        loading={loading}
                        apiError={apiError}
                        apiStatusCode={apiStatusCode}
                        onRetry={handleRefresh}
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

                    {activePage === "spatial-explorer" && (
                      <SpatialExplorer
                        theme={activeTheme}
                        data={data}
                        selectedRegion={selectedRegion}
                        onChangeRegion={setSelectedRegion}
                        onSelectBuilding={selectBuildingContext}
                        onNavigatePage={selectPage}
                        apiOnline={apiOnline}
                        apiStatusCode={apiStatusCode}
                        apiError={apiError}
                        onRetry={handleRefresh}
                      />
                    )}

                    {activePage === "buildings" && (
                      <BuildingIntelligence
                        theme={activeTheme}
                        selectedRegion={selectedRegion}
                        onChangeRegion={setSelectedRegion}
                        selectedBuildingId={selectedBuildingId}
                        selectedBuildingRecord={selectedBuildingRecord}
                        onSelectBuilding={selectBuildingContext}
                        onNavigatePage={selectPage}
                        apiOnline={apiOnline}
                        apiStatusCode={apiStatusCode}
                        apiError={apiError}
                        onRetry={handleRefresh}
                      />
                    )}

                    {activePage === "spatial-network" && (
                      <SpatialNetwork
                        theme={activeTheme}
                        selectedRegion={selectedRegion}
                        onChangeRegion={setSelectedRegion}
                        selectedBuildingId={selectedBuildingId}
                        onSelectBuilding={selectBuildingContext}
                        onNavigatePage={selectPage}
                        apiOnline={apiOnline}
                        apiStatusCode={apiStatusCode}
                        apiError={apiError}
                        onRetry={handleRefresh}
                      />
                    )}

                    {activePage === "damage-inspection" && (
                      <DamageInspection
                        activeTab={damageInspectionTab}
                        onSelectTab={selectDamageInspectionTab}
                        theme={activeTheme}
                        data={data}
                        selectedRegion={selectedRegion}
                        onChangeRegion={setSelectedRegion}
                        onSelectBuilding={selectBuildingContext}
                        onNavigatePage={selectPage}
                        apiOnline={apiOnline}
                        apiStatusCode={apiStatusCode}
                        apiError={apiError}
                        onRetry={handleRefresh}
                      />
                    )}

                    {activePage === "simulation-laboratory" && (
                      <SimulationLaboratory
                        theme={activeTheme}
                        data={data}
                        apiOnline={apiOnline}
                        apiStatusCode={apiStatusCode}
                        apiError={apiError}
                        onRetry={handleRefresh}
                      />
                    )}

                    {activePage === "model-intelligence" && (
                      <ModelIntelligence
                        theme={activeTheme}
                        data={data}
                        selectedRegion={selectedRegion}
                        onSelectBuilding={selectBuildingContext}
                        onNavigatePage={selectPage}
                        apiOnline={apiOnline}
                        apiStatusCode={apiStatusCode}
                        apiError={apiError}
                        onRetry={handleRefresh}
                      />
                    )}

                    {activePage === "research-evidence" && (
                      <ResearchEvidence
                        data={data}
                        apiOnline={apiOnline}
                        apiStatusCode={apiStatusCode}
                        apiError={apiError}
                        onRetry={handleRefresh}
                      />
                    )}

                    {activePage === "control-centre" && (
                      <ControlCentre
                        data={data}
                        apiOnline={apiOnline}
                        apiStatusCode={apiStatusCode}
                        onRefresh={handleRefresh}
                      />
                    )}
                  </Suspense>
                </PageTransition>
              </ErrorBoundary>
            )}
          </ObservatoryShell>
        </>
      )}
    </MotionConfig>
  );
}
