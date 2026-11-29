import { useCallback, useEffect, useState } from "react";
import type {
  InspectorTarget,
  OverviewPanelId,
  PageId,
  PanelLayoutMap,
  PanelSnapSlot,
  ThemeMode,
} from "../types/dashboard";

const PANEL_LAYOUT_SESSION_KEY = "seismotwin_observatory_panels_v1";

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

function isValidSnap(value: unknown): value is PanelSnapSlot {
  return (
    value === "top-left" ||
    value === "top-right" ||
    value === "bottom-left" ||
    value === "bottom-right"
  );
}

function loadInitialPanelLayout(): PanelLayoutMap {
  if (typeof window === "undefined") return DEFAULT_PANEL_LAYOUT;
  try {
    const raw = window.sessionStorage.getItem(PANEL_LAYOUT_SESSION_KEY);
    if (!raw) return DEFAULT_PANEL_LAYOUT;
    const parsed = JSON.parse(raw) as Partial<PanelLayoutMap>;
    const next: PanelLayoutMap = { ...DEFAULT_PANEL_LAYOUT };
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
        next[id] = {
          snap: candidate.snap,
          minimized: candidate.minimized,
          x: candidate.x,
          y: candidate.y,
        };
      }
    });
    return next;
  } catch {
    return DEFAULT_PANEL_LAYOUT;
  }
}

export function defaultThemeForPage(page: PageId): ThemeMode {
  return page === "research-evidence" ? "light" : "dark";
}

export function useObservatoryState() {
  const [activePage, setActivePage] = useState<PageId>("overview");
  const [themeOverrides, setThemeOverrides] = useState<
    Partial<Record<PageId, ThemeMode>>
  >({});
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [panelLayout, setPanelLayout] = useState<PanelLayoutMap>(
    loadInitialPanelLayout,
  );
  const [inspectorTarget, setInspectorTarget] =
    useState<InspectorTarget | null>(null);

  useEffect(() => {
    try {
      window.sessionStorage.setItem(
        PANEL_LAYOUT_SESSION_KEY,
        JSON.stringify(panelLayout),
      );
    } catch {
      // Ignore storage unavailability
    }
  }, [panelLayout]);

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
    },
    [],
  );

  const setPanelSnap = useCallback(
    (id: OverviewPanelId, snap: PanelSnapSlot) => {
      setPanelLayout((prev) => ({
        ...prev,
        [id]: { ...prev[id], snap, x: 0, y: 0 },
      }));
    },
    [],
  );

  const togglePanelMinimize = useCallback((id: OverviewPanelId) => {
    setPanelLayout((prev) => ({
      ...prev,
      [id]: { ...prev[id], minimized: !prev[id].minimized },
    }));
  }, []);

  const resetPanelLayout = useCallback(() => {
    setPanelLayout(DEFAULT_PANEL_LAYOUT);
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

  const selectPage = useCallback((page: PageId) => {
    setActivePage(page);
    setMobileNavOpen(false);
    if (page !== "overview") {
      setInspectorTarget(null);
    }
  }, []);

  const closeInspector = useCallback(() => {
    setInspectorTarget(null);
  }, []);

  return {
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
  };
}
