import assert from "node:assert/strict";
import test from "node:test";
import { buildAppPath, resolveRouteFromLocation } from "../frontend/src/config/routes.ts";

test("public and new canonical 6-workflow routes resolve cleanly", () => {
  assert.deepEqual(resolveRouteFromLocation("/"), {
    kind: "public",
    routeId: "home",
    canonicalPath: "/",
    needsReplace: false,
  });
  assert.deepEqual(resolveRouteFromLocation("/methodology"), {
    kind: "public",
    routeId: "methodology",
    canonicalPath: "/methodology",
    needsReplace: false,
  });
  assert.equal(resolveRouteFromLocation("/app/overview").kind, "app");
  assert.deepEqual(resolveRouteFromLocation("/app/explore", "?region=nurdagi"), {
    kind: "app",
    navId: "explore",
    assessTab: "record",
    researchTab: "methodology",
    canonicalPath: "/app/explore?region=nurdagi",
    needsReplace: false,
  });
  assert.deepEqual(resolveRouteFromLocation("/app/assess", "?tab=network"), {
    kind: "app",
    navId: "assess",
    assessTab: "network",
    researchTab: "methodology",
    canonicalPath: "/app/assess?tab=network",
    needsReplace: false,
  });
  assert.equal(buildAppPath("research", { researchTab: "models" }), "/app/research?tab=models");
});

test("legacy observatory URLs and hash routes map cleanly without breaking deep links", () => {
  const sp = resolveRouteFromLocation("/app/spatial-explorer", "?region=antakya");
  assert.equal(sp.kind, "app");
  if (sp.kind === "app") {
    assert.equal(sp.navId, "explore");
    assert.equal(sp.needsReplace, true);
  }

  const di = resolveRouteFromLocation("/app/damage-inspection", "?tab=inspection");
  assert.equal(di.kind, "app");
  if (di.kind === "app") {
    assert.equal(di.navId, "prioritise");
    assert.equal(di.canonicalPath, "/app/prioritise");
    assert.equal(di.needsReplace, true);
  }

  const mi = resolveRouteFromLocation("/app/model-intelligence");
  assert.equal(mi.kind, "app");
  if (mi.kind === "app") {
    assert.equal(mi.navId, "research");
    assert.equal(mi.researchTab, "models");
  }

  const hash = resolveRouteFromLocation("/", "", "#/app/simulation-laboratory");
  assert.equal(hash.kind, "app");
  if (hash.kind === "app") {
    assert.equal(hash.navId, "simulate");
    assert.equal(hash.needsReplace, true);
  }
});

test("unknown paths resolve to not-found", () => {
  assert.equal(resolveRouteFromLocation("/does-not-exist").kind, "not-found");
});
