import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { JSDOM } from "jsdom";
import {
  THEME_OVERRIDES_STORAGE_KEY,
  THEME_PALETTES,
  getChartThemeTokens,
  parseThemeOverrides,
  readStoredThemeOverrides,
  resolveInitialTheme,
  writeStoredThemeOverrides,
} from "../src/config/themeTokens.ts";

const FRONTEND_DIR = path.resolve(import.meta.dirname, "..");
const TOKENS_CSS_PATH = path.join(FRONTEND_DIR, "src/styles/tokens.css");
const INDEX_HTML_PATH = path.join(FRONTEND_DIR, "index.html");

function extractThemeBlockVars(
  cssText: string,
  selectorPrefix: string,
): Record<string, string> {
  const start = cssText.indexOf(selectorPrefix);
  assert.ok(start !== -1, `Missing CSS block for ${selectorPrefix}`);
  const openBrace = cssText.indexOf("{", start);
  const closeBrace = cssText.indexOf("}", openBrace);
  const body = cssText.slice(openBrace + 1, closeBrace);

  const vars: Record<string, string> = {};
  const declRegex = /(--st-[a-z0-9-]+)\s*:\s*([^;]+);/gi;
  let match: RegExpExecArray | null = declRegex.exec(body);
  while (match !== null) {
    vars[match[1]] = match[2].replace(/\s+/g, " ").trim();
    match = declRegex.exec(body);
  }
  return vars;
}

function parseHexToRgb(hex: string): [number, number, number] {
  const clean = hex.replace("#", "");
  assert.equal(clean.length, 6, `Expected 6-digit hex, got ${hex}`);
  return [
    parseInt(clean.slice(0, 2), 16),
    parseInt(clean.slice(2, 4), 16),
    parseInt(clean.slice(4, 6), 16),
  ];
}

function relativeLuminance(hex: string): number {
  const [r8, g8, b8] = parseHexToRgb(hex);
  const channels = [r8, g8, b8].map((v) => {
    const s = v / 255;
    return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2];
}

function contrastRatio(hexA: string, hexB: string): number {
  const lumA = relativeLuminance(hexA);
  const lumB = relativeLuminance(hexB);
  const lighter = Math.max(lumA, lumB);
  const darker = Math.min(lumA, lumB);
  return (lighter + 0.05) / (darker + 0.05);
}

test("tokens.css and themeTokens.ts maintain exact color parity across dark and light modes", () => {
  const css = fs.readFileSync(TOKENS_CSS_PATH, "utf8");

  for (const mode of ["dark", "light"] as const) {
    const cssVars = extractThemeBlockVars(css, `:root[data-theme="${mode}"]`);
    const ts = THEME_PALETTES[mode];
    const chart = getChartThemeTokens(mode);

    const pairs: [string, string][] = [
      ["--st-bg-canvas", ts.canvasBg],
      ["--st-surface-hud", ts.surfaceHud],
      ["--st-surface-solid", ts.surfaceSolid],
      ["--st-surface-elevated", ts.surfaceElevated],
      ["--st-surface-recessed", ts.surfaceRecessed],
      ["--st-border-subtle", ts.borderSubtle],
      ["--st-border-default", ts.borderDefault],
      ["--st-border-strong", ts.borderStrong],
      ["--st-text-primary", ts.textPrimary],
      ["--st-text-secondary", ts.textSecondary],
      ["--st-text-muted", ts.textMuted],
      ["--st-focus-ring", ts.focusRing],
      ["--st-selection-bg", ts.selectionBg],
      ["--st-scrim-bg", ts.scrimBg],
      ["--st-accent-cyan", ts.accentCyan],
      ["--st-accent-cyan-soft", ts.accentCyanSoft],
      ["--st-accent-cyan-border", ts.accentCyanBorder],
      ["--st-accent-teal", ts.accentTeal],
      ["--st-accent-teal-soft", ts.accentTealSoft],
      ["--st-accent-indigo", ts.accentIndigo],
      ["--st-accent-indigo-soft", ts.accentIndigoSoft],
      ["--st-accent-amber", ts.accentAmber],
      ["--st-accent-amber-soft", ts.accentAmberSoft],
      ["--st-accent-emerald", ts.accentEmerald],
      ["--st-accent-emerald-soft", ts.accentEmeraldSoft],
      ["--st-accent-rose", ts.accentRose],
      ["--st-accent-rose-soft", ts.accentRoseSoft],
      ["--st-warning-surface", ts.warningSurface],
      ["--st-warning-border", ts.warningBorder],
      ["--st-danger-surface", ts.dangerSurface],
      ["--st-danger-border", ts.dangerBorder],
      ["--st-severity-1", ts.severity["1"]],
      ["--st-severity-2", ts.severity["2"]],
      ["--st-severity-3", ts.severity["3"]],
      ["--st-severity-4", ts.severity["4"]],
      ["--st-severity-unknown", ts.severity.unknown],
      ["--st-chart-axis-text", chart.axisText],
      ["--st-chart-split-line", chart.splitLine],
      ["--st-chart-tooltip-bg", chart.tooltipBg],
      ["--st-chart-tooltip-border", chart.tooltipBorder],
      ["--st-chart-tooltip-text", chart.tooltipText],
      ["--st-chart-pie-border", chart.pieBorder],
      ["--st-model-mlp", chart.modelMlp],
      ["--st-model-gcn", chart.modelGcn],
    ];

    for (const [cssVar, tsValue] of pairs) {
      assert.equal(
        cssVars[cssVar],
        tsValue,
        `Mismatch for ${mode} ${cssVar}: CSS=${cssVars[cssVar]} vs TS=${tsValue}`,
      );
    }
  }
});

test("dark and light palettes meet WCAG 2.1 contrast thresholds on primary surfaces", () => {
  for (const mode of ["dark", "light"] as const) {
    const p = THEME_PALETTES[mode];
    const surfaces = [p.canvasBg, p.surfaceSolid, p.surfaceElevated, p.surfaceRecessed];

    for (const surface of surfaces) {
      assert.ok(
        contrastRatio(p.textPrimary, surface) >= 4.5,
        `${mode} textPrimary on ${surface} failed 4.5:1`,
      );
      assert.ok(
        contrastRatio(p.textSecondary, surface) >= 4.5,
        `${mode} textSecondary on ${surface} failed 4.5:1`,
      );
      assert.ok(
        contrastRatio(p.textMuted, surface) >= 4.5,
        `${mode} textMuted on ${surface} failed 4.5:1`,
      );
    }

    for (const graphic of [
      p.focusRing,
      p.accentCyan,
      p.accentAmber,
      p.accentRose,
      p.severity["1"],
      p.severity["2"],
      p.severity["3"],
      p.severity["4"],
      p.chart.modelMlp,
      p.chart.modelGcn,
    ]) {
      assert.ok(
        contrastRatio(graphic, p.surfaceSolid) >= 3.0,
        `${mode} graphic ${graphic} on ${p.surfaceSolid} failed 3.0:1`,
      );
    }
  }
});

test("resolveInitialTheme resolves canonical paths, legacy hash routes, and stored overrides safely", () => {
  assert.equal(resolveInitialTheme("/", "", {}), "dark");
  assert.equal(resolveInitialTheme("/methodology", "", {}), "dark");
  assert.equal(resolveInitialTheme("/app/overview", "", {}), "dark");
  assert.equal(resolveInitialTheme("/app/spatial-explorer", "", {}), "dark");
  assert.equal(resolveInitialTheme("/app/damage-inspection", "", {}), "dark");
  assert.equal(resolveInitialTheme("/app/simulation-laboratory", "", {}), "dark");

  assert.equal(resolveInitialTheme("/app/research-evidence", "", {}), "light");
  assert.equal(resolveInitialTheme("/app/research-evidence/", "", {}), "light");
  assert.equal(resolveInitialTheme("/", "#/research-evidence", {}), "light");
  assert.equal(
    resolveInitialTheme("/", "#/app/research-evidence?region=antakya", {}),
    "light",
  );
  assert.equal(resolveInitialTheme("/", "#/overview", {}), "dark");
  assert.equal(
    resolveInitialTheme("/", "#/inspection-intelligence?tab=inspection", {}),
    "dark",
  );

  assert.equal(
    resolveInitialTheme("/app/research-evidence", "", {
      "research-evidence": "dark",
    }),
    "dark",
  );
  assert.equal(
    resolveInitialTheme("/app/overview", "", { overview: "light" }),
    "light",
  );

  // Invalid / malformed storage parsing returns {}
  assert.deepEqual(parseThemeOverrides(null), {});
  assert.deepEqual(parseThemeOverrides("{bad-json"), {});
  assert.deepEqual(parseThemeOverrides('["light"]'), {});
  assert.deepEqual(
    parseThemeOverrides(
      '{"research-evidence":"dark","overview":"neon","__proto__":"light"}',
    ),
    { "research-evidence": "dark" },
  );

  // Unavailable/throwing storage returns {} without throwing
  const throwingStorage = {
    getItem() {
      throw new Error("Storage disabled");
    },
    setItem() {
      throw new Error("Quota exceeded");
    },
  };
  assert.deepEqual(readStoredThemeOverrides(throwingStorage), {});
  assert.doesNotThrow(() =>
    writeStoredThemeOverrides({ overview: "light" }, throwingStorage),
  );
});

test("index.html inline zero-flash script sets data-theme before module execution across routes and storage failures", () => {
  const html = fs.readFileSync(INDEX_HTML_PATH, "utf8");
  const scriptMatch = html.match(/<script>\s*([\s\S]*?)\s*<\/script>/);
  assert.ok(scriptMatch, "Expected inline pre-paint script in index.html");
  const inlineScript = scriptMatch[1];

  const cases: {
    url: string;
    storageRaw?: string;
    throwStorage?: boolean;
    expectedTheme: "dark" | "light";
  }[] = [
    { url: "http://localhost:3000/", expectedTheme: "dark" },
    { url: "http://localhost:3000/app/overview", expectedTheme: "dark" },
    { url: "http://localhost:3000/app/research-evidence", expectedTheme: "light" },
    { url: "http://localhost:3000/app/research-evidence/", expectedTheme: "light" },
    { url: "http://localhost:3000/#/research-evidence", expectedTheme: "light" },
    {
      url: "http://localhost:3000/#/app/research-evidence?focus=1",
      expectedTheme: "light",
    },
    { url: "http://localhost:3000/#/overview", expectedTheme: "dark" },
    {
      url: "http://localhost:3000/app/research-evidence",
      storageRaw: JSON.stringify({ "research-evidence": "dark" }),
      expectedTheme: "dark",
    },
    {
      url: "http://localhost:3000/app/overview",
      storageRaw: JSON.stringify({ overview: "light" }),
      expectedTheme: "light",
    },
    {
      url: "http://localhost:3000/app/research-evidence",
      storageRaw: "{corrupted-json",
      expectedTheme: "light",
    },
    {
      url: "http://localhost:3000/app/research-evidence",
      throwStorage: true,
      expectedTheme: "light",
    },
  ];

  for (const c of cases) {
    const dom = new JSDOM("<!doctype html><html><head></head><body></body></html>", {
      url: c.url,
      runScripts: "outside-only",
    });

    if (c.throwStorage) {
      Object.defineProperty(dom.window, "localStorage", {
        get() {
          throw new Error("Blocked");
        },
      });
    } else if (c.storageRaw !== undefined) {
      dom.window.localStorage.setItem(THEME_OVERRIDES_STORAGE_KEY, c.storageRaw);
    }

    dom.window.eval(inlineScript);

    assert.equal(
      dom.window.document.documentElement.dataset.theme,
      c.expectedTheme,
      `Expected data-theme=${c.expectedTheme} for ${c.url}`,
    );
    const expectedBg =
      c.expectedTheme === "light" ? "rgb(242, 245, 249)" : "rgb(4, 9, 19)";
    assert.equal(
      dom.window.document.documentElement.style.backgroundColor,
      expectedBg,
      `Expected pre-paint backgroundColor=${expectedBg} for ${c.url}`,
    );
    dom.window.close();
  }
});
