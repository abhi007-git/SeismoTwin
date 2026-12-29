import assert from "node:assert/strict";
import test from "node:test";
import { JSDOM } from "jsdom";
import React, { act } from "react";
import { createRoot } from "react-dom/client";
import type { Root } from "react-dom/client";

function setupDom(initialUrl: string, isMobile = false) {
  const dom = new JSDOM("<!doctype html><html><body><div id='root'></div></body></html>", {
    url: initialUrl,
  });

  const globals = globalThis as unknown as Record<string, unknown>;
  globals.window = dom.window;
  globals.document = dom.window.document;
  globals.HTMLElement = dom.window.HTMLElement;
  globals.Element = dom.window.Element;
  globals.SVGElement = dom.window.SVGElement;
  globals.Node = dom.window.Node;
  globals.Event = dom.window.Event;
  globals.KeyboardEvent = dom.window.KeyboardEvent;
  globals.MouseEvent = dom.window.MouseEvent;
  globals.PopStateEvent = dom.window.PopStateEvent;
  globals.AbortController = dom.window.AbortController;
  globals.DOMException = dom.window.DOMException;
  globals.React = React;
  globals.IS_REACT_ACT_ENVIRONMENT = true;

  Object.defineProperty(globals, "navigator", {
    value: dom.window.navigator,
    configurable: true,
  });

  const mediaListeners = new Set<(event: MediaQueryListEvent) => void>();
  dom.window.matchMedia = ((query: string) => ({
    matches: query.includes("max-width: 900px") ? isMobile : false,
    media: query,
    onchange: null,
    addListener: () => {},
    removeListener: () => {},
    addEventListener: (_type: string, cb: (e: MediaQueryListEvent) => void) => {
      mediaListeners.add(cb);
    },
    removeEventListener: (_type: string, cb: (e: MediaQueryListEvent) => void) => {
      mediaListeners.delete(cb);
    },
    dispatchEvent: () => false,
  })) as unknown as typeof window.matchMedia;

  const originalGetComputedStyle = dom.window.getComputedStyle.bind(dom.window);
  dom.window.getComputedStyle = ((el: Element) => {
    const style = originalGetComputedStyle(el);
    if (isMobile && el.classList.contains("rail-pin-button")) {
      return { ...style, display: "none", visibility: "hidden" } as CSSStyleDeclaration;
    }
    return {
      ...style,
      display: style.display || "block",
      visibility: style.visibility || "visible",
    } as CSSStyleDeclaration;
  }) as typeof window.getComputedStyle;
  globals.getComputedStyle = dom.window.getComputedStyle;
  globals.ResizeObserver = class {
    observe() {}
    unobserve() {}
    disconnect() {}
  };
  globals.IntersectionObserver = class {
    observe() {}
    unobserve() {}
    disconnect() {}
  };
  globals.requestAnimationFrame = (cb: FrameRequestCallback) =>
    setTimeout(() => cb(Date.now()), 0) as unknown as number;
  globals.cancelAnimationFrame = (id: number) => clearTimeout(id);

  if (dom.window.HTMLCanvasElement) {
    dom.window.HTMLCanvasElement.prototype.getContext = (() => ({
      measureText: () => ({ width: 0 }),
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
    })) as unknown as typeof HTMLCanvasElement.prototype.getContext;
  }

  try {
    dom.window.sessionStorage.setItem("seismotwin_observatory_boot_v1", "1");
  } catch {
    // Ignore
  }

  return dom;
}

function makeDashboardPayloads(buildingCount: number) {
  return {
    "/api/v1/health": {
      status: "healthy",
      project: "SeismoTwin",
      building_count: buildingCount,
      simulation_datasets: {},
      statistical_comparisons: 0,
    },
    "/api/v1/overview": {
      project: "SeismoTwin",
      building_count: buildingCount,
      region_count: 1,
      regions: { antakya: buildingCount },
      damage_class_distribution: { "1": buildingCount },
      model_metrics: {
        mlp: {
          model: "MLP",
          sample_count: buildingCount,
          accuracy: 0.7,
          balanced_accuracy: 0.6,
          macro_f1: 0.6,
          class_metrics: [],
        },
        gcn: {
          model: "GCN",
          sample_count: buildingCount,
          accuracy: 0.75,
          balanced_accuracy: 0.65,
          macro_f1: 0.65,
          class_metrics: [],
        },
      },
      uncertainty: {
        mean_normalized_entropy: 0.5,
        model_disagreement_count: 10,
      },
      research_qualification: "Test qualification.",
    },
    "/api/v1/regions": {
      regions: [
        {
          region: "antakya",
          building_count: buildingCount,
          damage_distribution: { "1": buildingCount },
        },
      ],
    },
  };
}

async function flushMicrotasks(rounds = 6) {
  for (let i = 0; i < rounds; i++) {
    await act(async () => {
      await new Promise((r) => setTimeout(r, 10));
    });
  }
}

test("App request lifecycle cancels in-flight manual refresh on navigation/unmount and ignores stale responses", async () => {
  const dom = setupDom("http://localhost:3000/app/spatial-explorer", false);

  interface DeferredFetch {
    url: string;
    signal?: AbortSignal;
    resolve: (res: Response) => void;
    reject: (err: unknown) => void;
  }

  const pending: DeferredFetch[] = [];
  const abortedSignals: AbortSignal[] = [];

  globalThis.fetch = ((input: RequestInfo | URL, init?: RequestInit) => {
    const url = typeof input === "string" ? input : input.toString();
    const signal = init?.signal ?? undefined;
    if (signal) {
      signal.addEventListener("abort", () => {
        abortedSignals.push(signal);
      });
    }
    return new Promise<Response>((resolve, reject) => {
      pending.push({ url, signal, resolve, reject });
    });
  }) as typeof fetch;

  const { default: App } = await import("../src/App.tsx");
  const container = dom.window.document.getElementById("root")!;
  let root: Root | null = null;

  await act(async () => {
    root = createRoot(container);
    root.render(React.createElement(App));
  });

  assert.equal(pending.length, 3, "Initial mount triggers 3 telemetry fetches");
  const initialSignals = pending.map((p) => p.signal);

  // Trigger manual refresh while initial fetch is still pending
  const refreshBtn = container.querySelector(
    'button[aria-label="Refresh API telemetry"]',
  ) as HTMLButtonElement;
  assert.ok(refreshBtn, "Refresh button exists");
  assert.equal(refreshBtn.disabled, true, "Refresh disabled while loading");

  // Resolve initial request cleanly first, then test manual refresh + stale race + abort on unmount
  const firstPayloads = makeDashboardPayloads(100);
  await act(async () => {
    for (const item of pending.splice(0, 3)) {
      const payload = firstPayloads[item.url as keyof typeof firstPayloads];
      item.resolve(
        new Response(JSON.stringify(payload), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        }),
      );
    }
  });
  await flushMicrotasks(2);
  assert.ok(container.textContent?.includes("100 bldgs"));

  // Start Refresh #1 (will become stale)
  await act(async () => {
    refreshBtn.click();
  });
  assert.equal(pending.length, 3);
  const refresh1Batch = pending.splice(0, 3);
  const refresh1Signals = refresh1Batch.map((p) => p.signal);

  // Simulate another request starting (via Retry/Refresh by calling unmount/remount or route toggle? Wait: refresh button is disabled while loading, so navigate to / and back, or verify abort on route exit!)
  // Leaving observatory via popstate to "/" while Refresh #1 is active MUST abort Refresh #1's controller!
  await act(async () => {
    dom.window.history.pushState(null, "", "/");
    dom.window.dispatchEvent(new dom.window.PopStateEvent("popstate"));
  });
  await flushMicrotasks(2);

  assert.ok(
    refresh1Signals.every((s) => s?.aborted === true),
    "Manual refresh AbortController was aborted when leaving observatory route",
  );

  // Re-enter observatory (starts batch #2), resolve batch #2 first (200 bldgs), then resolve stale batch (999 bldgs)
  await act(async () => {
    dom.window.history.pushState(null, "", "/app/spatial-explorer");
    dom.window.dispatchEvent(new dom.window.PopStateEvent("popstate"));
  });
  assert.equal(pending.length, 3);
  const batch2 = pending.splice(0, 3);

  // Resolve stale refresh1Batch with 999 (their signal is aborted, verifying stale signal guard)
  const stalePayloads = makeDashboardPayloads(999);
  const batch2Payloads = makeDashboardPayloads(200);

  await act(async () => {
    for (const item of batch2) {
      const payload = batch2Payloads[item.url as keyof typeof batch2Payloads];
      item.resolve(
        new Response(JSON.stringify(payload), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        }),
      );
    }
    for (const item of refresh1Batch) {
      const payload = stalePayloads[item.url as keyof typeof stalePayloads];
      item.resolve(
        new Response(JSON.stringify(payload), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        }),
      );
    }
  });
  await flushMicrotasks(2);

  assert.ok(container.textContent?.includes("200 bldgs"));
  assert.ok(!container.textContent?.includes("999 bldgs"));
  assert.equal(initialSignals.some((s) => s?.aborted), false);

  // Verify requestSeqRef protection even if AbortSignal.aborted remains false:
  // Start Batch #3 (refresh) with a non-aborting AbortController, re-enter to start Batch #4,
  // resolve Batch #4 with 300 bldgs, then resolve Batch #3 with 777 bldgs.
  const remountedRefreshBtn = container.querySelector(
    'button[aria-label="Refresh API telemetry"]',
  ) as HTMLButtonElement;
  assert.ok(remountedRefreshBtn, "Remounted refresh button exists");

  const RealAbortController = globalThis.AbortController;
  globalThis.AbortController = class NonAbortingController {
    signal = {
      aborted: false,
      reason: undefined,
      onabort: null,
      addEventListener() {},
      removeEventListener() {},
      dispatchEvent() {
        return false;
      },
      throwIfAborted() {},
    } as unknown as AbortSignal;
    abort() {}
  } as unknown as typeof AbortController;

  try {
    await act(async () => {
      remountedRefreshBtn.click();
    });
  } finally {
    globalThis.AbortController = RealAbortController;
  }

  assert.equal(pending.length, 3);
  const batch3 = pending.splice(0, 3);

  await act(async () => {
    dom.window.history.pushState(null, "", "/");
    dom.window.dispatchEvent(new dom.window.PopStateEvent("popstate"));
  });
  await act(async () => {
    dom.window.history.pushState(null, "", "/app/spatial-explorer");
    dom.window.dispatchEvent(new dom.window.PopStateEvent("popstate"));
  });
  assert.equal(pending.length, 3);
  const batch4 = pending.splice(0, 3);
  const batch4Payloads = makeDashboardPayloads(300);
  const batch3Payloads = makeDashboardPayloads(777);

  await act(async () => {
    for (const item of batch4) {
      item.resolve(
        new Response(
          JSON.stringify(batch4Payloads[item.url as keyof typeof batch4Payloads]),
          { status: 200, headers: { "Content-Type": "application/json" } },
        ),
      );
    }
    for (const item of batch3) {
      item.resolve(
        new Response(
          JSON.stringify(batch3Payloads[item.url as keyof typeof batch3Payloads]),
          { status: 200, headers: { "Content-Type": "application/json" } },
        ),
      );
    }
  });
  await flushMicrotasks(2);
  assert.ok(container.textContent?.includes("300 bldgs"));
  assert.ok(!container.textContent?.includes("777 bldgs"));

  // Start a fresh manual refresh and verify unmount aborts the active manual-refresh controller
  const finalRefreshBtn = container.querySelector(
    'button[aria-label="Refresh API telemetry"]',
  ) as HTMLButtonElement;
  await act(async () => {
    finalRefreshBtn.click();
  });
  assert.equal(pending.length, 3);
  const unmountSignals = pending.splice(0, 3).map((p) => p.signal);
  assert.ok(unmountSignals.every((s) => s?.aborted === false));

  await act(async () => {
    root?.unmount();
  });
  assert.ok(
    unmountSignals.every((s) => s?.aborted === true),
    "Unmounting aborts active manual-refresh controller",
  );
  dom.window.close();
});

test("Mobile drawer accessibility: focus entry, Tab containment, inert closed drawer, and focus restoration across all close paths", async () => {
  const dom = setupDom("http://localhost:3000/app/spatial-explorer", true);
  const payloads = makeDashboardPayloads(30122);
  globalThis.fetch = (async (input: RequestInfo | URL) => {
    const url = typeof input === "string" ? input : input.toString();
    return new Response(
      JSON.stringify(payloads[url as keyof typeof payloads] ?? {}),
      { status: 200, headers: { "Content-Type": "application/json" } },
    );
  }) as typeof fetch;

  const { default: App } = await import("../src/App.tsx");
  const container = dom.window.document.getElementById("root")!;
  let root: Root | null = null;

  await act(async () => {
    root = createRoot(container);
    root.render(React.createElement(App));
  });
  await flushMicrotasks(2);

  const menuTrigger = container.querySelector(
    ".utility-mobile-menu",
  ) as HTMLButtonElement;
  const drawer = container.querySelector("#observatory-nav-rail") as HTMLElement;
  const closeBtn = container.querySelector(
    ".rail-mobile-close",
  ) as HTMLButtonElement;

  assert.ok(menuTrigger && drawer && closeBtn);
  assert.equal(menuTrigger.getAttribute("aria-expanded"), "false");
  assert.equal(
    menuTrigger.getAttribute("aria-controls"),
    "observatory-nav-rail",
  );
  assert.equal(drawer.getAttribute("aria-hidden"), "true");
  assert.equal(drawer.hasAttribute("inert"), true);

  // 1. Open -> focus enters closeBtn
  await act(async () => {
    menuTrigger.click();
  });
  assert.equal(menuTrigger.getAttribute("aria-expanded"), "true");
  assert.equal(drawer.getAttribute("role"), "dialog");
  assert.equal(drawer.getAttribute("aria-modal"), "true");
  assert.equal(drawer.hasAttribute("inert"), false);
  assert.equal(dom.window.document.activeElement, closeBtn);

  // 2. Tab wrap inside drawer
  const railButtons = Array.from(
    drawer.querySelectorAll<HTMLButtonElement>(".rail-item"),
  );
  const lastRailBtn = railButtons[railButtons.length - 1];

  await act(async () => {
    lastRailBtn.focus();
    const tabForward = new dom.window.KeyboardEvent("keydown", {
      key: "Tab",
      bubbles: true,
      cancelable: true,
    });
    drawer.dispatchEvent(tabForward);
  });
  assert.equal(dom.window.document.activeElement, closeBtn);

  await act(async () => {
    const tabBackward = new dom.window.KeyboardEvent("keydown", {
      key: "Tab",
      shiftKey: true,
      bubbles: true,
      cancelable: true,
    });
    drawer.dispatchEvent(tabBackward);
  });
  assert.equal(dom.window.document.activeElement, lastRailBtn);

  // 3a. Close via close button -> focus returns to menuTrigger
  await act(async () => {
    closeBtn.click();
  });
  assert.equal(dom.window.document.activeElement, menuTrigger);

  // 3b. Open and close via scrim -> focus returns to menuTrigger
  await act(async () => {
    menuTrigger.click();
  });
  const scrim = container.querySelector(".mobile-scrim") as HTMLButtonElement;
  assert.ok(scrim);
  await act(async () => {
    scrim.click();
  });
  assert.equal(dom.window.document.activeElement, menuTrigger);

  // 3c. Open and close via Escape -> focus returns to menuTrigger
  await act(async () => {
    menuTrigger.click();
  });
  await act(async () => {
    dom.window.dispatchEvent(
      new dom.window.KeyboardEvent("keydown", {
        key: "Escape",
        bubbles: true,
      }),
    );
  });
  assert.equal(dom.window.document.activeElement, menuTrigger);

  // 3d. Open and close via nav selection -> focus returns to menuTrigger
  await act(async () => {
    menuTrigger.click();
  });
  await act(async () => {
    railButtons[3].click();
  });
  assert.equal(dom.window.document.activeElement, menuTrigger);
  assert.equal(dom.window.location.pathname, "/app/simulation-laboratory");

  await act(async () => {
    root?.unmount();
  });
  dom.window.close();

  const desktopDom = setupDom("http://localhost:3000/app/spatial-explorer", false);
  const desktopContainer = desktopDom.window.document.getElementById("root")!;
  let desktopRoot: Root | null = null;
  await act(async () => {
    desktopRoot = createRoot(desktopContainer);
    desktopRoot.render(React.createElement(App));
  });
  await flushMicrotasks(2);
  const desktopDrawer = desktopContainer.querySelector(
    "#observatory-nav-rail",
  ) as HTMLElement;
  assert.ok(desktopDrawer);
  assert.equal(desktopDrawer.hasAttribute("inert"), false);
  assert.equal(desktopDrawer.getAttribute("aria-hidden"), null);
  await act(async () => {
    desktopRoot?.unmount();
  });
  desktopDom.window.close();
});

test("JSDOM History API Back/Forward popstate sequence normalizes legacy hash and preserves active tab", async () => {
  const dom = setupDom(
    "http://localhost:3000/#/inspection-intelligence?region=nurdagi",
    false,
  );
  const payloads = makeDashboardPayloads(30122);
  globalThis.fetch = (async (input: RequestInfo | URL) => {
    const url = typeof input === "string" ? input : input.toString();
    return new Response(
      JSON.stringify(payloads[url as keyof typeof payloads] ?? {}),
      { status: 200, headers: { "Content-Type": "application/json" } },
    );
  }) as typeof fetch;

  const initialHistoryLen = dom.window.history.length;
  const { default: App } = await import("../src/App.tsx");
  const container = dom.window.document.getElementById("root")!;
  let root: Root | null = null;

  await act(async () => {
    root = createRoot(container);
    root.render(React.createElement(App));
  });
  await flushMicrotasks(4);

  // Synchronously normalized via replaceState (no extra history entry)
  assert.equal(
    `${dom.window.location.pathname}${dom.window.location.search}${dom.window.location.hash}`,
    "/app/damage-inspection?tab=inspection&region=nurdagi",
  );
  assert.equal(dom.window.history.length, initialHistoryLen);

  const inspectionTab = container.querySelector(
    "#tab-inspection-intelligence",
  ) as HTMLButtonElement;
  assert.equal(inspectionTab?.getAttribute("aria-selected"), "true");

  // Navigate to Overview Hub then Spatial Explorer
  const navButtons = container.querySelectorAll<HTMLButtonElement>(".rail-item");
  await act(async () => {
    navButtons[0].click(); // Observatory Hub
  });
  assert.equal(dom.window.location.pathname, "/app/overview");

  await act(async () => {
    navButtons[1].click(); // Spatial Explorer
  });
  assert.equal(dom.window.location.pathname, "/app/spatial-explorer");

  // Simulate Back -> /app/overview, Back -> /app/damage-inspection?tab=inspection&region=nurdagi
  await act(async () => {
    dom.window.history.back();
    await new Promise((r) => setTimeout(r, 20));
    dom.window.dispatchEvent(new dom.window.PopStateEvent("popstate"));
  });
  assert.equal(dom.window.location.pathname, "/app/overview");

  await act(async () => {
    dom.window.history.back();
    await new Promise((r) => setTimeout(r, 20));
    dom.window.dispatchEvent(new dom.window.PopStateEvent("popstate"));
  });
  await flushMicrotasks(2);
  assert.equal(
    `${dom.window.location.pathname}${dom.window.location.search}`,
    "/app/damage-inspection?tab=inspection&region=nurdagi",
  );
  assert.equal(
    container
      .querySelector("#tab-inspection-intelligence")
      ?.getAttribute("aria-selected"),
    "true",
  );

  // Forward -> /app/overview
  await act(async () => {
    dom.window.history.forward();
    await new Promise((r) => setTimeout(r, 20));
    dom.window.dispatchEvent(new dom.window.PopStateEvent("popstate"));
  });
  assert.equal(dom.window.location.pathname, "/app/overview");

  await act(async () => {
    root?.unmount();
  });
  dom.window.close();
});
