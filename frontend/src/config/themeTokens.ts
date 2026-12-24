import type { CanonicalObservatoryPageId, ThemeMode } from "../types/dashboard";

export const THEME_OVERRIDES_STORAGE_KEY = "seismotwin_theme_overrides_v1";

const CANONICAL_OBSERVATORY_PAGE_IDS: readonly CanonicalObservatoryPageId[] = [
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

export interface ThemeColorPalette {
  canvasBg: string;
  surfaceHud: string;
  surfaceSolid: string;
  surfaceElevated: string;
  surfaceRecessed: string;
  borderSubtle: string;
  borderDefault: string;
  borderStrong: string;
  textPrimary: string;
  textSecondary: string;
  textMuted: string;
  focusRing: string;
  selectionBg: string;
  scrimBg: string;
  accentCyan: string;
  accentCyanSoft: string;
  accentCyanBorder: string;
  accentTeal: string;
  accentTealSoft: string;
  accentIndigo: string;
  accentIndigoSoft: string;
  accentAmber: string;
  accentAmberSoft: string;
  accentEmerald: string;
  accentEmeraldSoft: string;
  accentRose: string;
  accentRoseSoft: string;
  warningSurface: string;
  warningBorder: string;
  dangerSurface: string;
  dangerBorder: string;
  severity: {
    "1": string;
    "2": string;
    "3": string;
    "4": string;
    unknown: string;
  };
  chart: {
    axisText: string;
    splitLine: string;
    tooltipBg: string;
    tooltipBorder: string;
    tooltipText: string;
    pieBorder: string;
    modelMlp: string;
    modelGcn: string;
  };
}

/**
 * Exact TypeScript mirror of `/frontend/src/styles/tokens.css`.
 * Severity ramps follow ColorBrewer-informed ordered perceptual steps
 * (Cynthia Brewer / Axis Maps, Apache License 2.0).
 */
export const THEME_PALETTES: Record<ThemeMode, ThemeColorPalette> = {
  dark: {
    canvasBg: "#040913",
    surfaceHud: "rgba(9, 17, 31, 0.9)",
    surfaceSolid: "#0a1425",
    surfaceElevated: "#101e36",
    surfaceRecessed: "#07101f",
    borderSubtle: "rgba(148, 163, 184, 0.09)",
    borderDefault: "rgba(148, 163, 184, 0.16)",
    borderStrong: "rgba(148, 163, 184, 0.28)",
    textPrimary: "#eef4fb",
    textSecondary: "#9bb0ca",
    textMuted: "#839bb8",
    focusRing: "#22d3ee",
    selectionBg: "rgba(34, 211, 238, 0.25)",
    scrimBg: "rgba(2, 6, 14, 0.58)",
    accentCyan: "#22d3ee",
    accentCyanSoft: "rgba(34, 211, 238, 0.12)",
    accentCyanBorder: "rgba(34, 211, 238, 0.28)",
    accentTeal: "#2dd4bf",
    accentTealSoft: "rgba(45, 212, 191, 0.12)",
    accentIndigo: "#818cf8",
    accentIndigoSoft: "rgba(129, 140, 248, 0.12)",
    accentAmber: "#f59e0b",
    accentAmberSoft: "rgba(245, 158, 11, 0.12)",
    accentEmerald: "#34d399",
    accentEmeraldSoft: "rgba(52, 211, 153, 0.12)",
    accentRose: "#fb7185",
    accentRoseSoft: "rgba(251, 113, 133, 0.12)",
    warningSurface: "rgba(245, 158, 11, 0.12)",
    warningBorder: "rgba(245, 158, 11, 0.32)",
    dangerSurface: "rgba(251, 113, 133, 0.12)",
    dangerBorder: "rgba(251, 113, 133, 0.38)",
    severity: {
      "1": "#22d3ee",
      "2": "#f59e0b",
      "3": "#fb923c",
      "4": "#f43f5e",
      unknown: "#64748b",
    },
    chart: {
      axisText: "#8ea3be",
      splitLine: "rgba(148, 163, 184, 0.1)",
      tooltipBg: "#0a1526",
      tooltipBorder: "#23364f",
      tooltipText: "#edf3fa",
      pieBorder: "#0c1729",
      modelMlp: "#818cf8",
      modelGcn: "#22d3ee",
    },
  },
  light: {
    canvasBg: "#f2f5f9",
    surfaceHud: "rgba(255, 255, 255, 0.94)",
    surfaceSolid: "#ffffff",
    surfaceElevated: "#f1f5fa",
    surfaceRecessed: "#f7f9fc",
    borderSubtle: "#e6edf5",
    borderDefault: "#d5dfec",
    borderStrong: "#b6c6da",
    textPrimary: "#0f172a",
    textSecondary: "#475569",
    textMuted: "#52647a",
    focusRing: "#0891b2",
    selectionBg: "rgba(8, 145, 178, 0.2)",
    scrimBg: "rgba(15, 23, 42, 0.45)",
    accentCyan: "#0891b2",
    accentCyanSoft: "rgba(8, 145, 178, 0.1)",
    accentCyanBorder: "rgba(8, 145, 178, 0.28)",
    accentTeal: "#0d9488",
    accentTealSoft: "rgba(13, 148, 136, 0.1)",
    accentIndigo: "#4f46e5",
    accentIndigoSoft: "rgba(79, 70, 229, 0.1)",
    accentAmber: "#b45309",
    accentAmberSoft: "rgba(180, 83, 9, 0.1)",
    accentEmerald: "#059669",
    accentEmeraldSoft: "rgba(5, 150, 105, 0.1)",
    accentRose: "#be123c",
    accentRoseSoft: "rgba(190, 18, 60, 0.1)",
    warningSurface: "rgba(180, 83, 9, 0.1)",
    warningBorder: "rgba(180, 83, 9, 0.3)",
    dangerSurface: "rgba(190, 18, 60, 0.1)",
    dangerBorder: "rgba(190, 18, 60, 0.32)",
    severity: {
      "1": "#0891b2",
      "2": "#d97706",
      "3": "#ea580c",
      "4": "#e11d48",
      unknown: "#64748b",
    },
    chart: {
      axisText: "#475569",
      splitLine: "#e2e8f0",
      tooltipBg: "#ffffff",
      tooltipBorder: "#cbd5e1",
      tooltipText: "#0f172a",
      pieBorder: "#ffffff",
      modelMlp: "#4f46e5",
      modelGcn: "#0891b2",
    },
  },
};

export interface ChartThemeTokens {
  mode: ThemeMode;
  axisText: string;
  splitLine: string;
  tooltipBg: string;
  tooltipBorder: string;
  tooltipText: string;
  pieBorder: string;
  modelMlp: string;
  modelGcn: string;
  severity: ThemeColorPalette["severity"];
  fontBody: string;
  fontMono: string;
}

export function getChartThemeTokens(theme: ThemeMode): ChartThemeTokens {
  const palette = THEME_PALETTES[theme];
  return {
    mode: theme,
    ...palette.chart,
    severity: palette.severity,
    fontBody: "DM Sans, sans-serif",
    fontMono: "DM Mono, ui-monospace, monospace",
  };
}

export function defaultThemeForObservatoryPage(
  page: CanonicalObservatoryPageId,
): ThemeMode {
  return page === "research-evidence" ? "light" : "dark";
}

function normalizePathSegment(rawPath: string): string {
  if (!rawPath || rawPath === "/") return "/";
  const trimmed = rawPath.replace(/\/+$/, "");
  return trimmed === "" ? "/" : trimmed;
}

export function resolveObservatoryPageForInitialTheme(
  rawPathname: string,
  rawHash = "",
): CanonicalObservatoryPageId | null {
  if (rawHash && rawHash.startsWith("#/")) {
    const fragment = rawHash.slice(1);
    const queryIdx = fragment.indexOf("?");
    const hashPath = normalizePathSegment(
      queryIdx === -1 ? fragment : fragment.slice(0, queryIdx),
    );

    switch (hashPath) {
      case "/app":
      case "/overview":
      case "/app/overview":
        return "overview";
      case "/spatial-explorer":
      case "/app/spatial-explorer":
        return "spatial-explorer";
      case "/buildings":
      case "/app/buildings":
        return "buildings";
      case "/spatial-network":
      case "/app/spatial-network":
        return "spatial-network";
      case "/model-intelligence":
      case "/app/model-intelligence":
        return "model-intelligence";
      case "/control-centre":
      case "/app/control-centre":
        return "control-centre";
      case "/damage-intelligence":
      case "/app/damage-intelligence":
      case "/inspection-intelligence":
      case "/app/inspection-intelligence":
      case "/damage-inspection":
      case "/app/damage-inspection":
        return "damage-inspection";
      case "/simulation-laboratory":
      case "/app/simulation-laboratory":
        return "simulation-laboratory";
      case "/research-evidence":
      case "/app/research-evidence":
        return "research-evidence";
      default:
        return null;
    }
  }

  const pathname = normalizePathSegment(rawPathname);
  switch (pathname) {
    case "/app":
    case "/app/overview":
      return "overview";
    case "/app/spatial-explorer":
      return "spatial-explorer";
    case "/app/buildings":
      return "buildings";
    case "/app/spatial-network":
      return "spatial-network";
    case "/app/model-intelligence":
      return "model-intelligence";
    case "/app/control-centre":
      return "control-centre";
    case "/damage-intelligence":
    case "/app/damage-intelligence":
    case "/inspection-intelligence":
    case "/app/inspection-intelligence":
    case "/app/damage-inspection":
      return "damage-inspection";
    case "/app/simulation-laboratory":
      return "simulation-laboratory";
    case "/app/research-evidence":
      return "research-evidence";
    default:
      return null;
  }
}

export type ThemeOverridesMap = Partial<
  Record<CanonicalObservatoryPageId, ThemeMode>
>;

export function parseThemeOverrides(raw: string | null): ThemeOverridesMap {
  if (!raw) return {};
  try {
    const parsed: unknown = JSON.parse(raw);
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
      return {};
    }
    const record = parsed as Record<string, unknown>;
    const sanitized: ThemeOverridesMap = {};
    for (const pageId of CANONICAL_OBSERVATORY_PAGE_IDS) {
      const candidate = record[pageId];
      if (candidate === "dark" || candidate === "light") {
        sanitized[pageId] = candidate;
      }
    }
    return sanitized;
  } catch {
    return {};
  }
}

export function readStoredThemeOverrides(
  storage?: Pick<Storage, "getItem"> | null,
): ThemeOverridesMap {
  try {
    const targetStorage =
      storage ??
      (typeof window !== "undefined" ? window.localStorage : undefined);
    if (!targetStorage) return {};
    return parseThemeOverrides(
      targetStorage.getItem(THEME_OVERRIDES_STORAGE_KEY),
    );
  } catch {
    return {};
  }
}

export function writeStoredThemeOverrides(
  overrides: ThemeOverridesMap,
  storage?: Pick<Storage, "setItem"> | null,
): void {
  try {
    const targetStorage =
      storage ??
      (typeof window !== "undefined" ? window.localStorage : undefined);
    if (!targetStorage) return;
    targetStorage.setItem(
      THEME_OVERRIDES_STORAGE_KEY,
      JSON.stringify(overrides),
    );
  } catch {
    // Ignore storage unavailability or quota limits
  }
}

export function resolveInitialTheme(
  rawPathname: string,
  rawHash = "",
  overrides?: ThemeOverridesMap,
): ThemeMode {
  const pageId = resolveObservatoryPageForInitialTheme(rawPathname, rawHash);
  if (!pageId) return "dark";
  const resolvedOverrides = overrides ?? readStoredThemeOverrides();
  return (
    resolvedOverrides[pageId] ?? defaultThemeForObservatoryPage(pageId)
  );
}
