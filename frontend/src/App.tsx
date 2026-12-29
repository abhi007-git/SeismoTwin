import { lazy, Suspense, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { AnimatePresence, motion, MotionConfig, useReducedMotion } from "motion/react";
import {
  ALL_NAV_ITEMS,
  PRIMARY_NAV,
} from "./config/navigation";
import type { AssessTab, PrimaryNavId, ResearchTab } from "./config/navigation";
import { VERIFIED_REGIONS } from "./config/regions";
import { buildAppPath, resolveRouteFromLocation } from "./config/routes";
import type { ResolvedAppRoute } from "./config/routes";
import {
  getSystemTheme,
  readStoredThemePreference,
  resolveEffectiveTheme,
  writeStoredThemePreference,
} from "./config/themeTokens";
import type { ThemePreference } from "./config/themeTokens";
import {
  DashboardApiError,
  fetchDashboardData,
  isApiHealthy,
} from "./services/dashboardApi";
import type {
  BuildingRecord,
  DashboardData,
  StudyRegionFilter,
  ThemeMode,
} from "./types/dashboard";
import { AppShell } from "./components/shell/AppShell";
import { CommandPalette } from "./components/shell/CommandPalette";
import type { CommandItem } from "./components/shell/CommandPalette";
import { ErrorBanner } from "./components/ui/ErrorBanner";
import { ErrorBoundary } from "./components/ui/ErrorBoundary";
import { FirstVisitTour, TOUR_STORAGE_KEY } from "./components/ui/FirstVisitTour";
import { LoadingState } from "./components/ui/LoadingState";
import { PublicSite } from "./pages/PublicSite";
import { OverviewPage } from "./pages/OverviewPage";

const ExplorePage = lazy(() => import("./pages/ExplorePage").then((m) => ({ default: m.ExplorePage })));
const AssessPage = lazy(() => import("./pages/AssessPage").then((m) => ({ default: m.AssessPage })));
const PrioritisePage = lazy(() => import("./pages/PrioritisePage").then((m) => ({ default: m.PrioritisePage })));
const SimulatePage = lazy(() => import("./pages/SimulatePage").then((m) => ({ default: m.SimulatePage })));
const ResearchPage = lazy(() => import("./pages/ResearchPage").then((m) => ({ default: m.ResearchPage })));
const SystemPage = lazy(() => import("./pages/SystemPage").then((m) => ({ default: m.SystemPage })));

function readInitialRoute(): ResolvedAppRoute {
  if (typeof window === "undefined") {
    return { kind: "public", routeId: "home", canonicalPath: "/", needsReplace: false };
  }
  return resolveRouteFromLocation(window.location.pathname, window.location.search, window.location.hash);
}

export default function App() {
  const shouldReduceMotion = useReducedMotion();
  const [route, setRoute] = useState<ResolvedAppRoute>(readInitialRoute);
  const [themePref, setThemePref] = useState<ThemePreference>(readStoredThemePreference);
  const [systemTheme, setSystemTheme] = useState<ThemeMode>(getSystemTheme);
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [tourOpen, setTourOpen] = useState(false);

  // Show dismissible walkthrough once for first-time app visitors
  useEffect(() => {
    if (route.kind !== "app" || typeof window === "undefined") return;
    try {
      if (!window.localStorage.getItem(TOUR_STORAGE_KEY)) {
        const timer = window.setTimeout(() => setTourOpen(true), 450);
        return () => window.clearTimeout(timer);
      }
    } catch {
      // ignore storage errors
    }
    return undefined;
  }, [route.kind]);

  // Shared cross-workspace scientific context
  const [selectedRegion, setSelectedRegion] = useState<StudyRegionFilter>(() => {
    if (typeof window === "undefined") return "all";
    const r = new URLSearchParams(window.location.search).get("region")?.toLowerCase();
    return r === "antakya" || r === "jindires" || r === "nurdagi" ? r : "all";
  });
  const [selectedBuildingId, setSelectedBuildingId] = useState(() => {
    if (typeof window === "undefined") return "";
    return new URLSearchParams(window.location.search).get("buildingId")?.trim() ?? "";
  });
  const [selectedBuildingRecord, setSelectedBuildingRecord] = useState<BuildingRecord | null>(null);

  // Live API telemetry
  const [data, setData] = useState<DashboardData | null>(null);
  const [loading, setLoading] = useState(false);
  const [apiError, setApiError] = useState("");
  const [apiStatusCode, setApiStatusCode] = useState<number | null>(null);
  const abortRef = useRef<AbortController | null>(null);
  const seqRef = useRef(0);

  const effectiveTheme: ThemeMode = themePref === "system" ? systemTheme : resolveEffectiveTheme(themePref);

  useEffect(() => {
    if (typeof window === "undefined" || typeof window.matchMedia !== "function") return;
    const mq = window.matchMedia("(prefers-color-scheme: dark)");
    const onChange = (e: MediaQueryListEvent) => setSystemTheme(e.matches ? "dark" : "light");
    mq.addEventListener("change", onChange);
    return () => mq.removeEventListener("change", onChange);
  }, []);

  useEffect(() => {
    if (typeof document === "undefined") return;
    const root = document.documentElement;
    root.dataset.theme = effectiveTheme;
    root.style.colorScheme = effectiveTheme;
    root.style.backgroundColor = effectiveTheme === "dark" ? "#0f1318" : "#f7f8f8";
  }, [effectiveTheme]);

  const handleChangeTheme = useCallback((pref: ThemePreference) => {
    setThemePref(pref);
    writeStoredThemePreference(pref);
  }, []);

  const navigate = useCallback((path: string, replace = false) => {
    if (typeof window === "undefined") return;
    const url = new URL(path, window.location.origin);
    const resolved = resolveRouteFromLocation(url.pathname, url.search, url.hash);
    if (replace) window.history.replaceState({}, "", resolved.canonicalPath);
    else window.history.pushState({}, "", resolved.canonicalPath);
    const regParam = url.searchParams.get("region")?.toLowerCase();
    if (regParam === "antakya" || regParam === "jindires" || regParam === "nurdagi") {
      setSelectedRegion(regParam);
    }
    const bidParam = url.searchParams.get("buildingId")?.trim();
    if (bidParam) setSelectedBuildingId(bidParam);
    setRoute(resolved);
    setMobileNavOpen(false);
    window.scrollTo({ top: 0, behavior: "auto" });
  }, []);

  useEffect(() => {
    if (route.needsReplace && typeof window !== "undefined") {
      window.history.replaceState({}, "", route.canonicalPath);
    }
  }, [route]);

  useEffect(() => {
    const onPop = () => setRoute(readInitialRoute());
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);

  const loadTelemetry = useCallback(() => {
    abortRef.current?.abort();
    const ctrl = new AbortController();
    abortRef.current = ctrl;
    const seq = ++seqRef.current;
    setLoading(true);
    fetchDashboardData(ctrl.signal)
      .then((res) => {
        if (ctrl.signal.aborted || seq !== seqRef.current) return;
        setData(res);
        setApiError("");
        setApiStatusCode(null);
      })
      .catch((err: unknown) => {
        if (ctrl.signal.aborted || seq !== seqRef.current) return;
        if (err instanceof DOMException && err.name === "AbortError") return;
        if (err instanceof DashboardApiError) {
          setApiStatusCode(err.status);
          setApiError(err.detail || err.message);
        } else {
          setApiStatusCode(null);
          setApiError(err instanceof Error ? err.message : "Unable to reach the backend API.");
        }
      })
      .finally(() => {
        if (!ctrl.signal.aborted && seq === seqRef.current) setLoading(false);
      });
  }, []);

  useEffect(() => {
    const ctrl = new AbortController();
    abortRef.current = ctrl;
    const seq = ++seqRef.current;
    fetchDashboardData(ctrl.signal)
      .then((res) => {
        if (ctrl.signal.aborted || seq !== seqRef.current) return;
        setData(res);
        setApiError("");
        setApiStatusCode(null);
      })
      .catch((err: unknown) => {
        if (ctrl.signal.aborted || seq !== seqRef.current) return;
        if (err instanceof DOMException && err.name === "AbortError") return;
        if (err instanceof DashboardApiError) {
          setApiStatusCode(err.status);
          setApiError(err.detail || err.message);
        } else {
          setApiStatusCode(null);
          setApiError(err instanceof Error ? err.message : "Unable to reach the backend API.");
        }
      });
    return () => ctrl.abort();
  }, []);

  // Optional keyboard shortcuts (power-user only — all navigation is visible directly)
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setPaletteOpen((v) => !v);
        return;
      }
      if (e.key === "Escape") {
        if (paletteOpen) setPaletteOpen(false);
        else if (mobileNavOpen) setMobileNavOpen(false);
        return;
      }
      const tag = (e.target as HTMLElement | null)?.tagName?.toLowerCase();
      if (tag === "input" || tag === "textarea" || tag === "select" || e.metaKey || e.ctrlKey || e.altKey) return;
      if (route.kind === "app") {
        const idx = Number(e.key) - 1;
        if (idx >= 0 && idx < PRIMARY_NAV.length) navigate(PRIMARY_NAV[idx].path);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [paletteOpen, mobileNavOpen, route.kind, navigate]);

  const apiOnline = isApiHealthy(data?.health ?? null) && !apiError;
  const buildingCount = data?.overview?.building_count ?? data?.health?.building_count ?? null;

  const handleSelectNav = useCallback(
    (navId: PrimaryNavId) => navigate(buildAppPath(navId)),
    [navigate],
  );

  const handleAssessBuilding = useCallback(
    (id: string, record: BuildingRecord | null) => {
      setSelectedBuildingId(id);
      if (record) setSelectedBuildingRecord(record);
      navigate("/app/assess?tab=record");
    },
    [navigate],
  );

  const commandItems = useMemo<CommandItem[]>(
    () => [
      { id: "pub-home", label: "Public home & study overview", group: "Portal", hint: "/", onSelect: () => navigate("/") },
      ...ALL_NAV_ITEMS.map((item, idx) => ({
        id: `nav-${item.id}`,
        label: item.label,
        group: "Workspace",
        hint: idx < PRIMARY_NAV.length ? `Key ${idx + 1}` : undefined,
        onSelect: () => navigate(item.path),
      })),
      ...Object.values(VERIFIED_REGIONS).map((r) => ({
        id: `reg-${r.region}`,
        label: `Explore ${r.label}`,
        group: "Region",
        hint: `${r.centroidLat.toFixed(2)}°N`,
        onSelect: () => navigate(`/app/explore?region=${r.region}`),
      })),
      { id: "t-light", label: "Switch to Light theme", group: "Appearance", onSelect: () => handleChangeTheme("light") },
      { id: "t-dark", label: "Switch to Dark theme", group: "Appearance", onSelect: () => handleChangeTheme("dark") },
      { id: "t-sys", label: "Use System theme", group: "Appearance", onSelect: () => handleChangeTheme("system") },
      { id: "act-refresh", label: "Refresh backend telemetry", group: "Action", onSelect: loadTelemetry },
    ],
    [navigate, handleChangeTheme, loadTelemetry],
  );

  return (
    <MotionConfig reducedMotion="user">
      <CommandPalette open={paletteOpen} items={commandItems} onClose={() => setPaletteOpen(false)} />
      <FirstVisitTour open={tourOpen} onClose={() => setTourOpen(false)} onNavigate={handleSelectNav} />

      {route.kind === "public" && (
        <PublicSite
          routeId={route.routeId}
          onNavigate={(p) => navigate(p)}
          themePreference={themePref}
          onChangeThemePreference={handleChangeTheme}
          apiOnline={apiOnline}
          buildingCount={buildingCount}
        />
      )}

      {route.kind === "not-found" && (
        <div className="sx-pub-page" style={{ justifyContent: "center", alignItems: "center", padding: 32 }}>
          <div className="sx-card" style={{ maxWidth: 460, textAlign: "center" }}>
            <h1 className="sx-page-title">Page not found</h1>
            <p className="sx-page-desc">
              <code>{route.requestedPath}</code> does not match a SeismoTwin page.
            </p>
            <div style={{ display: "flex", gap: 8, justifyContent: "center", marginTop: 18 }}>
              <button type="button" className="sx-btn sx-btn-primary" onClick={() => navigate("/app/overview")}>Open app</button>
              <button type="button" className="sx-btn" onClick={() => navigate("/")}>Home</button>
            </div>
          </div>
        </div>
      )}

      {route.kind === "app" && (
        <AppShell
          activeNav={route.navId}
          onSelectNav={handleSelectNav}
          onOpenPublicHome={() => navigate("/")}
          onOpenSearch={() => setPaletteOpen(true)}
          onOpenGuide={() => setTourOpen(true)}
          themePreference={themePref}
          onChangeThemePreference={handleChangeTheme}
          mobileNavOpen={mobileNavOpen}
          onOpenMobileNav={() => setMobileNavOpen(true)}
          onCloseMobileNav={() => setMobileNavOpen(false)}
          apiOnline={apiOnline}
          apiStatusCode={apiStatusCode}
          loading={loading}
          onRefresh={loadTelemetry}
          buildingCount={buildingCount}
          wideContent={route.navId === "explore"}
        >
          <ErrorBoundary key={route.navId}>
            {route.navId !== "overview" && apiError && (
              <div style={{ marginBottom: 16 }}>
                <ErrorBanner
                  statusCode={apiStatusCode}
                  message={apiError}
                  loading={loading}
                  onRetry={loadTelemetry}
                />
              </div>
            )}
            <AnimatePresence mode="wait" initial={false}>
              <motion.div
                key={route.navId}
                initial={shouldReduceMotion ? false : { opacity: 0, y: 6 }}
                animate={{ opacity: 1, y: 0 }}
                exit={shouldReduceMotion ? undefined : { opacity: 0 }}
                transition={{ duration: 0.16, ease: [0.16, 1, 0.3, 1] }}
              >
                <Suspense fallback={<LoadingState message="Loading workspace…" lines={3} />}>
                  {route.navId === "overview" && (
                    <OverviewPage
                      data={data}
                      loading={loading}
                      apiOnline={apiOnline}
                      apiStatusCode={apiStatusCode}
                      apiError={apiError}
                      onRetry={loadTelemetry}
                      theme={effectiveTheme}
                      onNavigate={handleSelectNav}
                      onExploreRegion={(reg) => navigate(`/app/explore?region=${reg}`)}
                    />
                  )}
                  {route.navId === "explore" && (
                    <ExplorePage
                      theme={effectiveTheme}
                      selectedRegion={selectedRegion}
                      onChangeRegion={setSelectedRegion}
                      onInspectBuilding={handleAssessBuilding}
                      apiOnline={apiOnline}
                    />
                  )}
                  {route.navId === "assess" && (
                    <AssessPage
                      theme={effectiveTheme}
                      activeTab={route.assessTab}
                      onChangeTab={(tab: AssessTab) => navigate(buildAppPath("assess", { assessTab: tab }))}
                      selectedRegion={selectedRegion}
                      onChangeRegion={setSelectedRegion}
                      selectedBuildingId={selectedBuildingId}
                      selectedBuildingRecord={selectedBuildingRecord}
                      onSelectBuilding={(id, rec) => {
                        setSelectedBuildingId(id);
                        setSelectedBuildingRecord(rec);
                      }}
                      apiOnline={apiOnline}
                    />
                  )}
                  {route.navId === "prioritise" && (
                    <PrioritisePage
                      theme={effectiveTheme}
                      selectedRegion={selectedRegion}
                      onChangeRegion={setSelectedRegion}
                      onAssessBuilding={handleAssessBuilding}
                    />
                  )}
                  {route.navId === "simulate" && (
                    <SimulatePage theme={effectiveTheme} data={data} apiOnline={apiOnline} />
                  )}
                  {route.navId === "research" && (
                    <ResearchPage
                      theme={effectiveTheme}
                      activeTab={route.researchTab}
                      onChangeTab={(tab: ResearchTab) => navigate(buildAppPath("research", { researchTab: tab }))}
                      data={data}
                      apiOnline={apiOnline}
                    />
                  )}
                  {route.navId === "system" && <SystemPage />}
                </Suspense>
              </motion.div>
            </AnimatePresence>
          </ErrorBoundary>
        </AppShell>
      )}
    </MotionConfig>
  );
}
