import assert from "node:assert/strict";
import { createRequire } from "node:module";
import path from "node:path";
import test from "node:test";
import { JSDOM } from "jsdom";
import React, { act } from "react";
import { createRoot } from "react-dom/client";
import type { Root } from "react-dom/client";

const frontendRequire = createRequire(
  path.resolve(process.cwd(), "frontend/package.json"),
);

interface DomHarness {
  dom: JSDOM;
  container: HTMLElement;
  root: Root;
  cleanup: () => Promise<void>;
}

function createHarness(reducedMotion = false): DomHarness {
  const dom = new JSDOM(
    "<!doctype html><html><body><div id='root'></div></body></html>",
    { url: "http://localhost:3000/app/overview" },
  );

  const globals = globalThis as unknown as Record<string, unknown>;
  globals.window = dom.window;
  globals.document = dom.window.document;
  globals.HTMLElement = dom.window.HTMLElement;
  globals.Element = dom.window.Element;
  globals.SVGElement = dom.window.SVGElement;
  globals.Node = dom.window.Node;
  globals.Event = dom.window.Event;
  globals.MouseEvent = dom.window.MouseEvent;
  globals.KeyboardEvent = dom.window.KeyboardEvent;
  globals.React = React;
  globals.IS_REACT_ACT_ENVIRONMENT = true;

  Object.defineProperty(globals, "navigator", {
    value: dom.window.navigator,
    configurable: true,
  });

  Object.defineProperty(dom.window.HTMLElement.prototype, "clientWidth", {
    configurable: true,
    get: () => 640,
  });
  Object.defineProperty(dom.window.HTMLElement.prototype, "clientHeight", {
    configurable: true,
    get: () => 240,
  });

  dom.window.matchMedia = ((query: string) => ({
    matches: query.includes("prefers-reduced-motion") ? reducedMotion : false,
    media: query,
    onchange: null,
    addListener: () => {},
    removeListener: () => {},
    addEventListener: () => {},
    removeEventListener: () => {},
    dispatchEvent: () => false,
  })) as unknown as typeof window.matchMedia;

  const rafIds = new Set<ReturnType<typeof setTimeout>>();
  globals.requestAnimationFrame = (cb: FrameRequestCallback) => {
    const id = setTimeout(() => {
      rafIds.delete(id);
      cb(Date.now());
    }, 0);
    rafIds.add(id);
    return id as unknown as number;
  };
  globals.cancelAnimationFrame = (id: number) => {
    const timer = id as unknown as ReturnType<typeof setTimeout>;
    rafIds.delete(timer);
    clearTimeout(timer);
  };

  if (dom.window.HTMLCanvasElement) {
    dom.window.HTMLCanvasElement.prototype.getContext = (() => ({
      measureText: (text: string) => ({ width: text.length * 7 }),
      fillRect: () => {},
      clearRect: () => {},
      getImageData: () => ({ data: new Uint8ClampedArray(0) }),
      putImageData: () => {},
      createImageData: () => [],
      setTransform: () => {},
      drawImage: () => {},
      save: () => {},
      restore: () => {},
      beginPath: () => {},
      moveTo: () => {},
      lineTo: () => {},
      closePath: () => {},
      stroke: () => {},
      fill: () => {},
      translate: () => {},
      scale: () => {},
      rotate: () => {},
      arc: () => {},
      rect: () => {},
      clip: () => {},
      fillText: () => {},
      strokeText: () => {},
      createLinearGradient: () => ({ addColorStop: () => {} }),
      createRadialGradient: () => ({ addColorStop: () => {} }),
      font: "",
      fillStyle: "",
      strokeStyle: "",
      lineWidth: 1,
      globalAlpha: 1,
    })) as unknown as typeof HTMLCanvasElement.prototype.getContext;
  }

  const container = dom.window.document.getElementById("root")!;
  let root: Root | null = createRoot(container);

  return {
    dom,
    container,
    root,
    cleanup: async () => {
      await act(async () => {
        root?.unmount();
        root = null;
      });
      for (const id of rafIds) {
        clearTimeout(id);
      }
      rafIds.clear();
      dom.window.close();
    },
  };
}

test("LoadingState provides accessible status semantics, skeleton mode, and respects reduced motion", async () => {
  const harness = createHarness(false);
  const { MotionConfig } = await import("motion/react");
  const { LoadingState } = await import("../src/components/ui/LoadingState.tsx");

  await act(async () => {
    harness.root.render(
      React.createElement(
        MotionConfig,
        { reducedMotion: "never" },
        React.createElement(LoadingState, {
          message: "Loading regional telemetry…",
          variant: "skeleton",
          lines: 3,
        }),
      ),
    );
  });

  const status = harness.container.querySelector('[role="status"]');
  assert.ok(status, "LoadingState renders role='status'");
  assert.equal(status.getAttribute("aria-live"), "polite");
  assert.equal(status.getAttribute("aria-busy"), "true");
  assert.ok(
    harness.container.textContent?.includes("Loading regional telemetry…"),
  );
  assert.equal(
    harness.container.querySelectorAll(".st-skeleton-bar").length,
    3,
    "Renders requested count of skeleton bars",
  );
  assert.ok(
    harness.container.querySelector("svg.spin"),
    "Animates spinner when reduced motion is not active",
  );

  await act(async () => {
    harness.root.render(
      React.createElement(
        MotionConfig,
        { reducedMotion: "never" },
        React.createElement(LoadingState, {
          message: "Fetching health…",
          variant: "inline",
        }),
      ),
    );
  });
  const inlineStatus = harness.container.querySelector('[role="status"]');
  assert.ok(inlineStatus?.classList.contains("st-loading-inline"));

  await act(async () => {
    harness.root.render(
      React.createElement(
        MotionConfig,
        { reducedMotion: "always" },
        React.createElement(LoadingState, {
          message: "Loading telemetry…",
        }),
      ),
    );
  });
  assert.equal(
    harness.container.querySelector("svg.spin"),
    null,
    "Suppresses spin class when reduced motion is active",
  );

  await harness.cleanup();
});

test("ErrorBanner distinguishes 503 unconfigured, general 503, 502, 504, HTTP errors, and network failures accurately", async () => {
  const harness = createHarness(false);
  const { ErrorBanner } = await import("../src/components/ui/ErrorBanner.tsx");
  let retryCalls = 0;

  // 1. 503 Unconfigured backend: explains FASTAPI_BACKEND_URL, MUST NOT show Retry button
  await act(async () => {
    harness.root.render(
      React.createElement(ErrorBanner, {
        statusCode: 503,
        message: "FastAPI research backend is not configured. Set FASTAPI_BACKEND_URL.",
        onRetry: () => {
          retryCalls += 1;
        },
      }),
    );
  });

  const banner503 = harness.container.querySelector('[role="alert"]');
  assert.ok(banner503);
  assert.equal(banner503.getAttribute("data-error-kind"), "unconfigured-503");
  assert.ok(
    banner503.textContent?.includes(
      "FastAPI Research Backend Not Configured (503)",
    ),
  );
  assert.ok(banner503.textContent?.includes("FASTAPI_BACKEND_URL"));
  assert.equal(
    harness.container.querySelector("button.retry-button"),
    null,
    "Does not present a misleading Retry button for unconfigured 503 backend",
  );

  // 2. General 503 without FASTAPI_BACKEND_URL: backend unavailable, retryable
  await act(async () => {
    harness.root.render(
      React.createElement(ErrorBanner, {
        statusCode: 503,
        message: "Service temporarily overloaded.",
        onRetry: () => {
          retryCalls += 1;
        },
      }),
    );
  });
  const bannerGeneral503 = harness.container.querySelector('[role="alert"]')!;
  assert.ok(bannerGeneral503.textContent?.includes("Backend Unavailable (HTTP 503)"));
  const retryGeneral503 = harness.container.querySelector(
    "button.retry-button",
  ) as HTMLButtonElement;
  assert.ok(retryGeneral503);
  await act(async () => {
    retryGeneral503.click();
  });
  assert.equal(retryCalls, 1);

  // 3. 502 Bad Gateway: retryable and invokes supplied handler
  await act(async () => {
    harness.root.render(
      React.createElement(ErrorBanner, {
        statusCode: 502,
        message: "Upstream connection refused.",
        onRetry: () => {
          retryCalls += 1;
        },
      }),
    );
  });
  const banner502 = harness.container.querySelector('[role="alert"]')!;
  assert.equal(banner502.getAttribute("data-error-kind"), "bad-gateway-502");
  assert.ok(
    banner502.textContent?.includes("Upstream FastAPI Bad Gateway (502)"),
  );
  const retry502 = harness.container.querySelector(
    "button.retry-button",
  ) as HTMLButtonElement;
  assert.ok(retry502);
  await act(async () => {
    retry502.click();
  });
  assert.equal(retryCalls, 2);

  // 4. 504 Timeout: retryable and disables while loading
  await act(async () => {
    harness.root.render(
      React.createElement(ErrorBanner, {
        statusCode: 504,
        message: "Proxy timed out after 15000ms.",
        loading: true,
        onRetry: () => {
          retryCalls += 1;
        },
      }),
    );
  });
  const banner504 = harness.container.querySelector('[role="alert"]')!;
  assert.equal(banner504.getAttribute("data-error-kind"), "timeout-504");
  assert.ok(
    banner504.textContent?.includes("Upstream FastAPI Request Timed Out (504)"),
  );
  const retry504 = harness.container.querySelector(
    "button.retry-button",
  ) as HTMLButtonElement;
  assert.equal(retry504.disabled, true);
  assert.ok(retry504.textContent?.includes("Retrying…"));

  // 5. Network error (statusCode: null): retryable
  await act(async () => {
    harness.root.render(
      React.createElement(ErrorBanner, {
        statusCode: null,
        message: "Failed to fetch",
        onRetry: () => {
          retryCalls += 1;
        },
      }),
    );
  });
  const bannerNet = harness.container.querySelector('[role="alert"]')!;
  assert.equal(bannerNet.getAttribute("data-error-kind"), "network-error");
  assert.ok(bannerNet.textContent?.includes("Network Connection Error"));
  const retryNet = harness.container.querySelector(
    "button.retry-button",
  ) as HTMLButtonElement;
  await act(async () => {
    retryNet.click();
  });
  assert.equal(retryCalls, 3);

  await harness.cleanup();
});

test("EmptyState displays explanatory copy, optional field code, and optional action", async () => {
  const harness = createHarness(false);
  const { EmptyState } = await import("../src/components/ui/EmptyState.tsx");
  let clicked = false;

  await act(async () => {
    harness.root.render(
      React.createElement(EmptyState, {
        title: "Regional Breakdown Unavailable",
        description: "The API response omitted class distribution counts.",
        fieldName: "damage_class_distribution",
        action: React.createElement(
          "button",
          {
            type: "button",
            className: "st-empty-test-btn",
            onClick: () => {
              clicked = true;
            },
          },
          "Reload Overview",
        ),
      }),
    );
  });

  assert.ok(
    harness.container.textContent?.includes("Regional Breakdown Unavailable"),
  );
  assert.ok(
    harness.container.textContent?.includes(
      "The API response omitted class distribution counts.",
    ),
  );
  assert.equal(
    harness.container.querySelector("code")?.textContent,
    "damage_class_distribution",
  );

  const actionBtn = harness.container.querySelector(
    ".st-empty-test-btn",
  ) as HTMLButtonElement;
  await act(async () => {
    actionBtn.click();
  });
  assert.equal(clicked, true);

  await harness.cleanup();
});

test("EChartSurface composes LoadingState/EmptyState, applies themeTokens, and respects reduced motion", async () => {
  const harness = createHarness(false);
  const echarts = frontendRequire("echarts") as typeof import("echarts");
  const { MotionConfig } = await import("motion/react");
  const { THEME_PALETTES } = await import("../src/config/themeTokens.ts");
  const { EChartSurface } = await import(
    "../src/components/ui/EChartSurface.tsx"
  );

  // 1. Loading delegates to LoadingState inside figure semantics
  await act(async () => {
    harness.root.render(
      React.createElement(
        MotionConfig,
        { reducedMotion: "never" },
        React.createElement(EChartSurface, {
          theme: "dark",
          loading: true,
          loadingMessage: "Loading distribution chart…",
          ariaLabel: "Regional building inventory bar chart",
          description: "Buildings segmented by region.",
          option: null,
        }),
      ),
    );
  });

  const figure = harness.container.querySelector("figure");
  assert.ok(figure);
  assert.equal(
    figure.getAttribute("aria-label"),
    "Regional building inventory bar chart",
  );
  assert.ok(figure.querySelector("figcaption.sr-only"));
  assert.ok(figure.querySelector('[role="status"]'));
  assert.ok(figure.textContent?.includes("Loading distribution chart…"));

  // 2. Empty delegates to EmptyState
  await act(async () => {
    harness.root.render(
      React.createElement(
        MotionConfig,
        { reducedMotion: "never" },
        React.createElement(EChartSurface, {
          theme: "dark",
          empty: true,
          emptyDescription: "No distribution fields available.",
          emptyFieldName: "regions",
          ariaLabel: "Regional building inventory bar chart",
          option: null,
        }),
      ),
    );
  });
  assert.ok(figure.querySelector(".st-empty-state"));
  assert.equal(figure.querySelector("code")?.textContent, "regions");

  // 3. Ready state resolves themeTokens (dark -> light)
  await act(async () => {
    harness.root.render(
      React.createElement(
        MotionConfig,
        { reducedMotion: "never" },
        React.createElement(EChartSurface, {
          theme: "dark",
          lazyUpdate: false,
          ariaLabel: "Regional building inventory bar chart",
          option: (tokens) => ({
            tooltip: { trigger: "axis" },
            xAxis: { type: "category", data: ["Antakya", "Jindires"] },
            yAxis: { type: "value" },
            series: [
              {
                type: "bar",
                data: [23167, 6081],
                itemStyle: { color: tokens.severity["1"] },
              },
            ],
          }),
        }),
      ),
    );
  });

  const surface = harness.container.querySelector(
    ".st-chart-surface",
  ) as HTMLElement;
  assert.ok(surface);
  assert.equal(surface.getAttribute("data-chart-theme"), "dark");

  const chartHost = surface.firstElementChild as HTMLElement;
  const instance = echarts.getInstanceByDom(chartHost);
  assert.ok(instance, "ECharts instance mounted in host element");

  const darkOpt = instance.getOption() as Record<string, unknown>;
  const darkTooltips = darkOpt.tooltip as Array<Record<string, unknown>>;
  assert.equal(
    darkTooltips[0]?.backgroundColor,
    THEME_PALETTES.dark.chart.tooltipBg,
  );

  // Switch theme to light -> chart options re-evaluate with light chart tokens
  await act(async () => {
    harness.root.render(
      React.createElement(
        MotionConfig,
        { reducedMotion: "never" },
        React.createElement(EChartSurface, {
          theme: "light",
          lazyUpdate: false,
          ariaLabel: "Regional building inventory bar chart",
          option: (tokens) => ({
            tooltip: { trigger: "axis" },
            xAxis: { type: "category", data: ["Antakya", "Jindires"] },
            yAxis: { type: "value" },
            series: [
              {
                type: "bar",
                data: [23167, 6081],
                itemStyle: { color: tokens.severity["1"] },
              },
            ],
          }),
        }),
      ),
    );
  });

  assert.equal(surface.getAttribute("data-chart-theme"), "light");
  const lightOpt = instance.getOption() as Record<string, unknown>;
  const lightTooltips = lightOpt.tooltip as Array<Record<string, unknown>>;
  assert.equal(
    lightTooltips[0]?.backgroundColor,
    THEME_PALETTES.light.chart.tooltipBg,
  );

  // 4. Reduced motion enforces animation: false
  await act(async () => {
    harness.root.render(
      React.createElement(
        MotionConfig,
        { reducedMotion: "always" },
        React.createElement(EChartSurface, {
          theme: "dark",
          lazyUpdate: false,
          ariaLabel: "Reduced motion chart",
          option: {
            xAxis: { type: "category", data: ["A"] },
            yAxis: { type: "value" },
            series: [{ type: "bar", data: [10] }],
          },
        }),
      ),
    );
  });
  const reducedOpt = instance.getOption() as Record<string, unknown>;
  assert.equal(reducedOpt.animation, false);
  assert.equal(reducedOpt.animationDuration, 0);

  await harness.cleanup();
});
