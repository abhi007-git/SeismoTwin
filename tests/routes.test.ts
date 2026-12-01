import assert from "node:assert/strict";
import test from "node:test";
import {
  buildObservatoryPath,
  resolveRouteFromLocation,
} from "../frontend/src/config/routes.ts";

test("canonical public and observatory routes resolve without replacement", () => {
  assert.deepEqual(resolveRouteFromLocation("/"), {
    kind: "public",
    routeId: "portal-home",
    canonicalPath: "/",
    needsReplace: false,
  });
  assert.deepEqual(resolveRouteFromLocation("/methodology"), {
    kind: "public",
    routeId: "methodology",
    canonicalPath: "/methodology",
    needsReplace: false,
  });
  assert.deepEqual(resolveRouteFromLocation("/app/overview"), {
    kind: "observatory",
    pageId: "overview",
    damageInspectionTab: "damage",
    canonicalPath: "/app/overview",
    needsReplace: false,
  });
  assert.deepEqual(
    resolveRouteFromLocation("/app/damage-inspection", "?tab=inspection"),
    {
      kind: "observatory",
      pageId: "damage-inspection",
      damageInspectionTab: "inspection",
      canonicalPath: "/app/damage-inspection?tab=inspection",
      needsReplace: false,
    },
  );
});

test("duplicate and invalid tab query parameters normalize while preserving non-tab params", () => {
  assert.deepEqual(
    resolveRouteFromLocation(
      "/app/damage-inspection",
      "?tab=damage&tab=inspection&region=antakya&limit=25",
    ),
    {
      kind: "observatory",
      pageId: "damage-inspection",
      damageInspectionTab: "damage",
      canonicalPath: "/app/damage-inspection?tab=damage&region=antakya&limit=25",
      needsReplace: true,
    },
  );

  assert.deepEqual(
    resolveRouteFromLocation(
      "/app/damage-inspection",
      "?tab=INSPECTION&tab=damage&region=jindires",
    ),
    {
      kind: "observatory",
      pageId: "damage-inspection",
      damageInspectionTab: "inspection",
      canonicalPath: "/app/damage-inspection?tab=inspection&region=jindires",
      needsReplace: true,
    },
  );

  assert.deepEqual(
    resolveRouteFromLocation(
      "/app/damage-inspection",
      "?tab=bogus&region=nurdagi",
    ),
    {
      kind: "observatory",
      pageId: "damage-inspection",
      damageInspectionTab: "damage",
      canonicalPath: "/app/damage-inspection?tab=damage&region=nurdagi",
      needsReplace: true,
    },
  );
});

test("legitimate query parameters are preserved on canonical routes and legacy normalizations", () => {
  assert.deepEqual(
    resolveRouteFromLocation("/app/spatial-explorer", "?region=antakya"),
    {
      kind: "observatory",
      pageId: "spatial-explorer",
      damageInspectionTab: "damage",
      canonicalPath: "/app/spatial-explorer?region=antakya",
      needsReplace: false,
    },
  );

  assert.deepEqual(resolveRouteFromLocation("/app", "?region=jindires"), {
    kind: "observatory",
    pageId: "overview",
    damageInspectionTab: "damage",
    canonicalPath: "/app/overview?region=jindires",
    needsReplace: true,
  });

  assert.deepEqual(
    resolveRouteFromLocation("/damage-intelligence", "?region=antakya"),
    {
      kind: "observatory",
      pageId: "damage-inspection",
      damageInspectionTab: "damage",
      canonicalPath: "/app/damage-inspection?tab=damage&region=antakya",
      needsReplace: true,
    },
  );

  assert.deepEqual(
    resolveRouteFromLocation("/", "", "#/inspection-intelligence?region=nurdagi"),
    {
      kind: "observatory",
      pageId: "damage-inspection",
      damageInspectionTab: "inspection",
      canonicalPath: "/app/damage-inspection?tab=inspection&region=nurdagi",
      needsReplace: true,
    },
  );
});

test("buildObservatoryPath preserves non-tab query params when switching Damage & Inspection tabs", () => {
  assert.equal(
    buildObservatoryPath(
      "damage-inspection",
      "inspection",
      "?tab=damage&region=antakya&limit=50",
    ),
    "/app/damage-inspection?tab=inspection&region=antakya&limit=50",
  );
  assert.equal(
    buildObservatoryPath(
      "damage-inspection",
      "damage",
      "?tab=inspection&tab=damage&region=jindires",
    ),
    "/app/damage-inspection?tab=damage&region=jindires",
  );
});

test("unknown paths resolve explicitly to not-found", () => {
  assert.deepEqual(resolveRouteFromLocation("/unknown/route", "?foo=bar"), {
    kind: "not-found",
    requestedPath: "/unknown/route",
    canonicalPath: "/unknown/route?foo=bar",
    needsReplace: false,
  });
});
