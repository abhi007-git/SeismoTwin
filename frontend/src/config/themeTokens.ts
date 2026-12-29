import type { ThemeMode } from "../types/dashboard";

export type ThemePreference = "light" | "dark" | "system";
export const THEME_MODE_STORAGE_KEY = "seismotwin_theme_mode_v2";
export const THEME_OVERRIDES_STORAGE_KEY = "seismotwin_theme_overrides_v1";

export interface ThemeColorPalette {
  canvasBg: string;
  surfaceSolid: string;
  surfaceElevated: string;
  surfaceRecessed: string;
  borderSubtle: string;
  borderDefault: string;
  borderStrong: string;
  textPrimary: string;
  textSecondary: string;
  textMuted: string;
  accentPrimary: string;
  focusRing: string;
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

export const THEME_PALETTES: Record<ThemeMode, ThemeColorPalette> = {
  light: {
    canvasBg: "#f7f8f8",
    surfaceSolid: "#ffffff",
    surfaceElevated: "#f0f3f4",
    surfaceRecessed: "#f4f6f7",
    borderSubtle: "#e4e8eb",
    borderDefault: "#d2d8de",
    borderStrong: "#9aa5b1",
    textPrimary: "#111827",
    textSecondary: "#3d4a5c",
    textMuted: "#5b6778",
    accentPrimary: "#0f766e",
    focusRing: "#0f766e",
    severity: {
      "1": "#0e7490",
      "2": "#b45309",
      "3": "#c2410c",
      "4": "#be123c",
      unknown: "#64748b",
    },
    chart: {
      axisText: "#475569",
      splitLine: "#e4e8eb",
      tooltipBg: "#ffffff",
      tooltipBorder: "#d2d8de",
      tooltipText: "#111827",
      pieBorder: "#ffffff",
      modelMlp: "#4338ca",
      modelGcn: "#0f766e",
    },
  },
  dark: {
    canvasBg: "#0f1318",
    surfaceSolid: "#161c24",
    surfaceElevated: "#1d2530",
    surfaceRecessed: "#12171e",
    borderSubtle: "#232c38",
    borderDefault: "#2f3b4a",
    borderStrong: "#4b5a6e",
    textPrimary: "#eef2f6",
    textSecondary: "#b6c2d1",
    textMuted: "#8b99ab",
    accentPrimary: "#2dd4bf",
    focusRing: "#2dd4bf",
    severity: {
      "1": "#38bdf8",
      "2": "#f59e0b",
      "3": "#fb923c",
      "4": "#fb7185",
      unknown: "#64748b",
    },
    chart: {
      axisText: "#94a3b8",
      splitLine: "#232c38",
      tooltipBg: "#1d2530",
      tooltipBorder: "#2f3b4a",
      tooltipText: "#eef2f6",
      pieBorder: "#161c24",
      modelMlp: "#818cf8",
      modelGcn: "#2dd4bf",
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
  const p = THEME_PALETTES[theme];
  return {
    mode: theme,
    ...p.chart,
    severity: p.severity,
    fontBody: "DM Sans, sans-serif",
    fontMono: "DM Mono, ui-monospace, monospace",
  };
}

export function getSystemTheme(): ThemeMode {
  if (typeof window === "undefined" || typeof window.matchMedia !== "function") {
    return "light";
  }
  return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

export function readStoredThemePreference(): ThemePreference {
  if (typeof window === "undefined") return "system";
  try {
    const raw = window.localStorage.getItem(THEME_MODE_STORAGE_KEY);
    if (raw === "light" || raw === "dark" || raw === "system") return raw;
  } catch {
    // Ignore unavailable storage
  }
  return "system";
}

export function writeStoredThemePreference(pref: ThemePreference): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(THEME_MODE_STORAGE_KEY, pref);
  } catch {
    // Ignore storage errors
  }
}

export function resolveEffectiveTheme(pref: ThemePreference): ThemeMode {
  return pref === "system" ? getSystemTheme() : pref;
}
