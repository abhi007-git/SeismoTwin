import { useCallback, useEffect, useState } from "react";
import type {
  BuildingRecord,
  CanonicalObservatoryPageId,
  DamageInspectionTab,
  InspectorTarget,
  OverviewPanelId,
  PageId,
  PanelLayoutMap,
  PanelSnapSlot,
  ResolvedRoute,
  StudyRegionFilter,
  ThemeMode,
} from "../types/dashboard";
import {
  buildObservatoryPath,
  resolveRouteFromLocation,
} from "../config/routes";

const PANEL_STORAGE_KEY_V2 = "seismotwin_observatory_panels_v2";
const PANEL_SESSION_KEY_V1 = "seismotwin_observatory_panels_v1";
const THEME_STORAGE_KEY_V1 = "seismotwin_theme_overrides_v1";

export const DEFAULT_PANEL_LAYOUT: PanelLayoutMap = {
  "telemetry-regional": {
    snap: "top-left",
    minimized: false,
    x: 0,
    y: 0,
  },
  "damage-uncertainty": {
    snap: "top-right",
    minimized: false,
    x: 0,
    y: 0,
  },
  "model-evidence": {
    snap: "bottom-left",
    minimized: false,
    x: 0,
    y: 0,
  },
  "research-provenance": {
    snap: "bottom-right",
    minimized: false,
    x: 0,
    y: 0,
  },
};

export const DEFAULT_FOCUS_ORDER: OverviewPanelId[] = [
  "telemetry-regional",
  "damage-uncertainty",
  "model-evidence",
  "research-provenance",
];

function isValidSnap(value: unknown): value is PanelSnapSlot {
  return (
    value === "top-left" ||
    value === "top-right" ||
    value === "bottom-left" ||
    value === "bottom-right"
  );
}

function isValidPanelId(value: unknown): value is OverviewPanelId {
  return (
    value === "telemetry-regional" ||
    value === "damage-uncertainty" ||
    value === "model-evidence" ||
    value === "research-provenance"
  );
}

interface LoadedPanelState {
  layout: PanelLayoutMap;
  focusOrder: OverviewPanelId[];
}

function readStoredThemeOverrides(): Partial<
  Record<CanonicalObservatoryPageId, ThemeMode>
> {
  if (typeof window === "undefined") return {};
  try {
    const raw = window.localStorage.getItem(THEME_STORAGE_KEY_V1);
    if (!raw) return {};
    const parsed = JSON.parse(raw) as Record<string, unknown>;
    const validPages: CanonicalObservatoryPageId[] = [
      "overview",
      "spatial-explorer",
      "buildings",
      "spatial-network",
      "damage-inspection",
      "simulation-laboratory",
      "model-intelligence",
      "research-evidence",
      "control-centre",
    ];
    const next: Partial<Record<CanonicalObservatoryPageId, ThemeMode>> = {};
    validPages.forEach((page) => {
      const value = parsed?.[page];
      if (value === "dark" || value === "light") {
        next[page] = value;
      }
    });
    return next;
  } catch {
    return {};
  }
}

function writeStoredThemeOverrides(
  overrides: Partial<Record<CanonicalObservatoryPageId, ThemeMode>>,
): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(THEME_STORAGE_KEY_V1, JSON.stringify(overrides));
  } catch {
    // Ignore storage quota or privacy-mode errors
  }
}

function loadInitialPanelState(): LoadedPanelState {
  if (typeof window === "undefined") {
    return { layout: DEFAULT_PANEL_LAYOUT, focusOrder: DEFAULT_FOCUS_ORDER };
  }

  // 1. Try loading localStorage v2 schema
  try {
    const rawV2 = window.localStorage.getItem(PANEL_STORAGE_KEY_V2);
    if (rawV2) {
      const parsed = JSON.parse(rawV2) as unknown;
      if (
        parsed &&
        typeof parsed === "object" &&
        "version" in parsed &&
        (parsed as { version: number }).version === 2 &&
        "layout" in parsed &&
        "focusOrder" in parsed
      ) {
        const v2Obj = parsed as {
          layout: Partial<PanelLayoutMap>;
          focusOrder: unknown[];
        };
        const nextLayout: PanelLayoutMap = { ...DEFAULT_PANEL_LAYOUT };
        (Object.keys(DEFAULT_PANEL_LAYOUT) as OverviewPanelId[]).forEach(
          (id) => {
            const candidate = v2Obj.layout[id];
            if (
              candidate &&
              typeof candidate === "object" &&
              isValidSnap(candidate.snap) &&
              typeof candidate.minimized === "boolean" &&
              typeof candidate.x === "number" &&
              Number.isFinite(candidate.x) &&
              typeof candidate.y === "number" &&
              Number.isFinite(candidate.y)
            ) {
              nextLayout[id] = {
                snap: candidate.snap,
                minimized: candidate.minimized,
                x: candidate.x,
                y: candidate.y,
              };
            }
          },
        );

        const validFocusOrder: OverviewPanelId[] = [];
        if (Array.isArray(v2Obj.focusOrder)) {
          v2Obj.focusOrder.forEach((item) => {
            if (isValidPanelId(item) && !validFocusOrder.includes(item)) {
              validFocusOrder.push(item);
            }
          });
        }
        DEFAULT_FOCUS_ORDER.forEach((id) => {
          if (!validFocusOrder.includes(id)) {
            validFocusOrder.push(id);
          }
        });

        return { layout: nextLayout, focusOrder: validFocusOrder };
      }
    }
  } catch {
    // Ignore corrupted localStorage v2
  }

  // 2. Try migrating sessionStorage v1 schema
  try {
    const rawV1 = window.sessionStorage.getItem(PANEL_SESSION_KEY_V1);
    if (rawV1) {
      const parsed = JSON.parse(rawV1) as Partial<PanelLayoutMap>;
      const nextLayout: PanelLayoutMap = { ...DEFAULT_PANEL_LAYOUT };
      (Object.keys(DEFAULT_PANEL_LAYOUT) as OverviewPanelId[]).forEach((id) => {
        const candidate = parsed[id];
        if (
          candidate &&
          typeof candidate === "object" &&
          isValidSnap(candidate.snap) &&
          typeof candidate.minimized === "boolean" &&
          typeof candidate.x === "number" &&
          Number.isFinite(candidate.x) &&
          typeof candidate.y === "number" &&
          Number.isFinite(candidate.y)
        ) {
          nextLayout[id] = {
            snap: candidate.snap,
            minimized: candidate.minimized,
            x: candidate.x,
            y: candidate.y,
          };
        }
      });

      const migratedState: LoadedPanelState = {
        layout: nextLayout,
        focusOrder: DEFAULT_FOCUS_ORDER,
      };

      try {
        window.localStorage.setItem(
          PANEL_STORAGE_KEY_V2,
          JSON.stringify({
            version: 2,
            layout: migratedState.layout,
            focusOrder: migratedState.focusOrder,
          }),
        );
        window.sessionStorage.removeItem(PANEL_SESSION_KEY_V1);
      } catch {
        // Ignore storage write issues
      }

      return migratedState;
    }
  } catch {
    // Ignore migration issues
  }

  return { layout: DEFAULT_PANEL_LAYOUT, focusOrder: DEFAULT_FOCUS_ORDER };
}

function resolveAndNormalizeInitialRoute(): ResolvedRoute {
  if (typeof window === "undefined") {
    return {
      kind: "public",
      routeId: "portal-home",
      canonicalPath: "/",
      needsReplace: false,
    };
  }

  const resolved = resolveRouteFromLocation(
    window.location.pathname,
    window.location.search,
    window.location.hash,
  );

  if (resolved.needsReplace) {
    window.history.replaceState(null, "", resolved.canonicalPath);
    return { ...resolved, needsReplace: false };
  }

  return resolved;
}

export function defaultThemeForPage(
  page: CanonicalObservatoryPageId,
): ThemeMode {
  return page === "research-evidence" ? "light" : "dark";
}

export function useObservatoryState() {
  const [routeState, setRouteState] = useState<ResolvedRoute>(
    resolveAndNormalizeInitialRoute,
  );
  const [themeOverrides, setThemeOverrides] = useState<
    Partial<Record<CanonicalObservatoryPageId, ThemeMode>>
  >(readStoredThemeOverrides);
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [commandPaletteOpen, setCommandPaletteOpen] = useState(false);

  const [initialPanelState] = useState<LoadedPanelState>(() =>
    loadInitialPanelState(),
  );
  const [panelLayout, setPanelLayout] = useState<PanelLayoutMap>(
    initialPanelState.layout,
  );
  const [focusOrder, setFocusOrder] = useState<OverviewPanelId[]>(
    initialPanelState.focusOrder,
  );
  const [inspectorTarget, setInspectorTarget] =
    useState<InspectorTarget | null>(null);
  const [selectedRegion, setSelectedRegion] =
    useState<StudyRegionFilter>("all");
  const [selectedBuildingId, setSelectedBuildingId] = useState<string>("");
  const [selectedBuildingRecord, setSelectedBuildingRecord] =
    useState<BuildingRecord | null>(null);
  const [presentationModeOpen, setPresentationModeOpen] = useState(false);

  useEffect(() => {
    function handlePopState() {
      const resolved = resolveRouteFromLocation(
        window.location.pathname,
        window.location.search,
        window.location.hash,
      );
      if (resolved.needsReplace) {
        window.history.replaceState(null, "", resolved.canonicalPath);
        setRouteState({ ...resolved, needsReplace: false });
      } else {
        setRouteState(resolved);
      }
      setMobileNavOpen(false);
      setCommandPaletteOpen(false);
      if (resolved.kind !== "observatory" || resolved.pageId !== "overview") {
        setInspectorTarget(null);
      }
    }

    window.addEventListener("popstate", handlePopState);
    return () => window.removeEventListener("popstate", handlePopState);
  }, []);

  useEffect(() => {
    try {
      window.localStorage.setItem(
        PANEL_STORAGE_KEY_V2,
        JSON.stringify({
          version: 2,
          layout: panelLayout,
          focusOrder,
        }),
      );
    } catch {
      // Ignore storage unavailability or quota limits
    }
  }, [panelLayout, focusOrder]);

  useEffect(() => {
    writeStoredThemeOverrides(themeOverrides);
  }, [themeOverrides]);

  const bringPanelToFront = useCallback((id: OverviewPanelId) => {
    setFocusOrder((prev) => {
      const filtered = prev.filter((item) => item !== id);
      return [...filtered, id];
    });
  }, []);

  const activePage: CanonicalObservatoryPageId =
    routeState.kind === "observatory" ? routeState.pageId : "overview";

  const damageInspectionTab: DamageInspectionTab =
    routeState.kind === "observatory"
      ? routeState.damageInspectionTab
      : "damage";

  const activeTheme: ThemeMode =
    themeOverrides[activePage] ?? defaultThemeForPage(activePage);

  const toggleTheme = useCallback(() => {
    setThemeOverrides((prev) => {
      const current = prev[activePage] ?? defaultThemeForPage(activePage);
      return {
        ...prev,
        [activePage]: current === "dark" ? "light" : "dark",
      };
    });
  }, [activePage]);

  const setPanelPosition = useCallback(
    (id: OverviewPanelId, x: number, y: number) => {
      setPanelLayout((prev) => ({
        ...prev,
        [id]: { ...prev[id], x, y },
      }));
      bringPanelToFront(id);
    },
    [bringPanelToFront],
  );

  const setPanelSnap = useCallback(
    (id: OverviewPanelId, snap: PanelSnapSlot) => {
      setPanelLayout((prev) => ({
        ...prev,
        [id]: { ...prev[id], snap, x: 0, y: 0 },
      }));
      bringPanelToFront(id);
    },
    [bringPanelToFront],
  );

  const togglePanelMinimize = useCallback(
    (id: OverviewPanelId) => {
      setPanelLayout((prev) => ({
        ...prev,
        [id]: { ...prev[id], minimized: !prev[id].minimized },
      }));
      bringPanelToFront(id);
    },
    [bringPanelToFront],
  );

  const resetPanelLayout = useCallback(() => {
    setPanelLayout(DEFAULT_PANEL_LAYOUT);
    setFocusOrder(DEFAULT_FOCUS_ORDER);
  }, []);

  const isLayoutModified = (
    Object.keys(DEFAULT_PANEL_LAYOUT) as OverviewPanelId[]
  ).some((id) => {
    const cur = panelLayout[id];
    const def = DEFAULT_PANEL_LAYOUT[id];
    return (
      cur.snap !== def.snap ||
      cur.minimized !== def.minimized ||
      Math.abs(cur.x - def.x) > 1 ||
      Math.abs(cur.y - def.y) > 1
    );
  });

  const navigateToPath = useCallback((path: string, replace = false) => {
    if (typeof window === "undefined") return;
    const parsed = new URL(path, window.location.origin);
    const resolved = resolveRouteFromLocation(
      parsed.pathname,
      parsed.search,
      parsed.hash,
    );
    const currentFull = `${window.location.pathname}${window.location.search}${window.location.hash}`;
    const nextState = resolved.needsReplace
      ? { ...resolved, needsReplace: false }
      : resolved;

    if (nextState.canonicalPath !== currentFull) {
      if (replace) {
        window.history.replaceState(null, "", nextState.canonicalPath);
      } else {
        window.history.pushState(null, "", nextState.canonicalPath);
      }
    }

    setRouteState(nextState);
    setMobileNavOpen(false);
    setCommandPaletteOpen(false);
    if (nextState.kind !== "observatory" || nextState.pageId !== "overview") {
      setInspectorTarget(null);
    }
  }, []);

  const selectPage = useCallback(
    (page: PageId) => {
      navigateToPath(buildObservatoryPath(page));
    },
    [navigateToPath],
  );

  const selectDamageInspectionTab = useCallback(
    (tab: DamageInspectionTab) => {
      const currentSearch =
        typeof window !== "undefined" ? window.location.search : "";
      navigateToPath(
        buildObservatoryPath("damage-inspection", tab, currentSearch),
      );
    },
    [navigateToPath],
  );

  const closeInspector = useCallback(() => {
    setInspectorTarget(null);
  }, []);

  const selectBuildingContext = useCallback(
    (buildingId: string, record: BuildingRecord | null = null) => {
      setSelectedBuildingId(buildingId);
      setSelectedBuildingRecord(record);
      const regionCandidate = record?.region?.toLowerCase();
      if (
        regionCandidate === "antakya" ||
        regionCandidate === "jindires" ||
        regionCandidate === "nurdagi"
      ) {
        setSelectedRegion(regionCandidate);
      }
    },
    [],
  );

  return {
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
  };
}
