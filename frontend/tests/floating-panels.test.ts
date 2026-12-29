import assert from "node:assert/strict";
import test from "node:test";
import { JSDOM } from "jsdom";
import React, { act } from "react";
import { createRoot } from "react-dom/client";
import type { Root } from "react-dom/client";
import { FloatingPanel } from "../src/components/shell/FloatingPanel.tsx";
import {
  DEFAULT_PANEL_LAYOUT,
  DEFAULT_FOCUS_ORDER,
  useObservatoryState,
} from "../src/hooks/useObservatoryState.ts";

interface Harness {
  dom: JSDOM;
  container: HTMLElement;
  root: Root;
  cleanup: () => Promise<void>;
}

function setupHarness(url = "http://localhost:3000/app/overview"): Harness {
  const dom = new JSDOM(
    "<!doctype html><html><body><div id='root'></div><div id='bounds' style='position:relative; width:1200px; height:800px;'></div></body></html>",
    { url },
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

  dom.window.matchMedia = ((query: string) => ({
    matches: false,
    media: query,
    onchange: null,
    addListener: () => {},
    removeListener: () => {},
    addEventListener: () => {},
    removeEventListener: () => {},
    dispatchEvent: () => false,
  })) as unknown as typeof window.matchMedia;

  globals.ResizeObserver = class {
    observe() {}
    unobserve() {}
    disconnect() {}
  };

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
      dom.window.close();
    },
  };
}

test("FloatingPanel renders correctly with snapping, minimization, keyboard navigation, and authoritative focus order", async () => {
  const harness = setupHarness();
  const boundsRef = {
    current: harness.dom.window.document.getElementById("bounds"),
  };

  let dragX = 0;
  let dragY = 0;
  let currentSnap = "top-left" as const;
  let minimized = false;
  let focusCount = 0;
  const focusOrder = DEFAULT_FOCUS_ORDER;

  function TestWrapper() {
    return React.createElement(
      FloatingPanel,
      {
        id: "telemetry-regional",
        kicker: "TEST KICKER",
        title: "Test Panel",
        badge: "100",
        state: { snap: currentSnap, minimized, x: dragX, y: dragY },
        boundsRef,
        focusOrder,
        onFocus: () => {
          focusCount += 1;
        },
        onDragEndPosition: (x, y) => {
          dragX = x;
          dragY = y;
        },
        onSnapChange: (snap) => {
          currentSnap = snap;
        },
        onToggleMinimize: () => {
          minimized = !minimized;
        },
        variant: "standard",
      },
      React.createElement("div", null, "Panel Content"),
    );
  }

  await act(async () => {
    harness.root.render(React.createElement(TestWrapper));
  });

  const panel = harness.container.querySelector("[data-panel-id='telemetry-regional']");
  assert.ok(panel, "Floating panel renders");
  assert.ok(panel.textContent?.includes("Test Panel"));
  assert.ok(panel.textContent?.includes("Panel Content"));

  // 1. Test minimize and restore toggle
  const minBtn = harness.container.querySelector(
    ".panel-control-btn",
  ) as HTMLButtonElement;
  assert.ok(minBtn);
  await act(async () => {
    minBtn.click();
  });
  assert.equal(minimized, true, "Minimize toggles state");
  assert.equal(
    harness.container.querySelector(".floating-panel-body"),
    null,
    "Panel body hidden when minimized",
  );

  await act(async () => {
    minBtn.click();
  });
  assert.equal(minimized, false, "Restore toggles state");
  assert.ok(harness.container.querySelector(".floating-panel-body"));

  // 2. Test corner snapping
  const snapTrBtn = harness.container.querySelector(
    "button[aria-label='Snap panel to top right']",
  ) as HTMLButtonElement;
  assert.ok(snapTrBtn);
  await act(async () => {
    snapTrBtn.click();
  });
  assert.equal(currentSnap, "top-right");

  // 3. Test keyboard movement (arrow keys)
  await act(async () => {
    panel.dispatchEvent(
      new harness.dom.window.KeyboardEvent("keydown", {
        key: "ArrowRight",
        bubbles: true,
        cancelable: true,
      }),
    );
  });
  assert.equal(dragX, 20, "ArrowRight nudges panel X position");
  assert.ok(focusCount > 0, "Focus callback invoked on panel interaction");

  await harness.cleanup();
});

test("useObservatoryState handles localStorage v2 persistence, sessionStorage v1 migration, and corrupted storage fallback", async () => {
  // Test 1: Corrupted localStorage v2 falls back to defaults
  const harness1 = setupHarness();
  harness1.dom.window.localStorage.setItem("seismotwin_observatory_panels_v2", "{invalid-json");

  let hookResult: ReturnType<typeof useObservatoryState> | null = null;
  function HookTestComponent() {
    hookResult = useObservatoryState();
    return null;
  }

  await act(async () => {
    harness1.root.render(React.createElement(HookTestComponent));
  });

  assert.deepEqual(hookResult!.panelLayout, DEFAULT_PANEL_LAYOUT);
  assert.deepEqual(hookResult!.focusOrder, DEFAULT_FOCUS_ORDER);
  await harness1.cleanup();

  // Test 2: Migration from sessionStorage v1 to localStorage v2
  const harness2 = setupHarness();
  const v1Layout = {
    ...DEFAULT_PANEL_LAYOUT,
    "telemetry-regional": { snap: "bottom-left" as const, minimized: true, x: 45, y: 55 },
  };
  harness2.dom.window.sessionStorage.setItem(
    "seismotwin_observatory_panels_v1",
    JSON.stringify(v1Layout),
  );

  let hookResult2: ReturnType<typeof useObservatoryState> | null = null;
  function HookTestComponent2() {
    hookResult2 = useObservatoryState();
    return null;
  }

  await act(async () => {
    harness2.root.render(React.createElement(HookTestComponent2));
  });

  assert.equal(hookResult2!.panelLayout["telemetry-regional"].snap, "bottom-left");
  assert.equal(hookResult2!.panelLayout["telemetry-regional"].minimized, true);
  assert.equal(hookResult2!.panelLayout["telemetry-regional"].x, 45);
  assert.equal(hookResult2!.panelLayout["telemetry-regional"].y, 55);

  const storedV2 = harness2.dom.window.localStorage.getItem("seismotwin_observatory_panels_v2");
  assert.ok(storedV2, "Migrated layout is saved to localStorage v2");
  const parsedV2 = JSON.parse(storedV2);
  assert.equal(parsedV2.version, 2);
  assert.deepEqual(parsedV2.focusOrder, DEFAULT_FOCUS_ORDER);

  await harness2.cleanup();
});
