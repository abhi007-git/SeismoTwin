import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { THEME_PALETTES } from "../src/config/themeTokens.ts";

function luminance(hex: string): number {
  const clean = hex.replace("#", "");
  const r = parseInt(clean.slice(0, 2), 16) / 255;
  const g = parseInt(clean.slice(2, 4), 16) / 255;
  const b = parseInt(clean.slice(4, 6), 16) / 255;
  const lin = (c: number) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
  return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b);
}

function contrast(a: string, b: string): number {
  const l1 = luminance(a);
  const l2 = luminance(b);
  return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
}

test("tokens.css and themeTokens.ts maintain exact color parity across light and dark modes", () => {
  const css = fs.readFileSync(path.resolve("frontend/src/styles/tokens.css"), "utf-8");
  for (const mode of ["light", "dark"] as const) {
    const p = THEME_PALETTES[mode];
    assert.ok(css.includes(p.canvasBg), `Missing ${mode} canvasBg ${p.canvasBg}`);
    assert.ok(css.includes(p.surfaceSolid), `Missing ${mode} surfaceSolid ${p.surfaceSolid}`);
    assert.ok(css.includes(p.textPrimary), `Missing ${mode} textPrimary ${p.textPrimary}`);
    assert.ok(css.includes(p.accentPrimary), `Missing ${mode} accentPrimary ${p.accentPrimary}`);
  }
});

test("light and dark palettes meet WCAG 2.2 AA contrast thresholds (>= 4.5:1)", () => {
  for (const mode of ["light", "dark"] as const) {
    const p = THEME_PALETTES[mode];
    assert.ok(
      contrast(p.textPrimary, p.surfaceSolid) >= 10,
      `${mode} primary text contrast too low`,
    );
    assert.ok(
      contrast(p.textSecondary, p.surfaceSolid) >= 6,
      `${mode} secondary text contrast too low`,
    );
    assert.ok(
      contrast(p.textMuted, p.surfaceSolid) >= 4.5,
      `${mode} muted text contrast too low: ${contrast(p.textMuted, p.surfaceSolid).toFixed(2)}`,
    );
    assert.ok(
      contrast(p.accentPrimary, p.surfaceSolid) >= 4.5,
      `${mode} accent contrast too low: ${contrast(p.accentPrimary, p.surfaceSolid).toFixed(2)}`,
    );
  }
});
