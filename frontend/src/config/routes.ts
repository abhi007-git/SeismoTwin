import type {
  CanonicalObservatoryPageId,
  DamageInspectionTab,
  PageId,
  PublicRouteId,
  ResolvedRoute,
} from "../types/dashboard";

export const PUBLIC_ROUTE_PATHS: Record<PublicRouteId, string> = {
  "portal-home": "/",
  methodology: "/methodology",
  "study-regions": "/study-regions",
  capabilities: "/capabilities",
};

export const OBSERVATORY_ROUTE_PATHS: Record<
  CanonicalObservatoryPageId,
  string
> = {
  overview: "/app/overview",
  "spatial-explorer": "/app/spatial-explorer",
  buildings: "/app/buildings",
  "spatial-network": "/app/spatial-network",
  "damage-inspection": "/app/damage-inspection",
  "simulation-laboratory": "/app/simulation-laboratory",
  "model-intelligence": "/app/model-intelligence",
  "research-evidence": "/app/research-evidence",
  "control-centre": "/app/control-centre",
};

export function normalizePageId(page: PageId): {
  pageId: CanonicalObservatoryPageId;
  defaultTab: DamageInspectionTab;
} {
  if (page === "damage-intelligence") {
    return { pageId: "damage-inspection", defaultTab: "damage" };
  }
  if (page === "inspection-intelligence") {
    return { pageId: "damage-inspection", defaultTab: "inspection" };
  }
  return { pageId: page, defaultTab: "damage" };
}

function buildCanonicalSearch(
  search: string,
  explicitTab?: DamageInspectionTab,
): string {
  const query = search.startsWith("?") ? search.slice(1) : search;
  const source = new URLSearchParams(query);
  const next = new URLSearchParams();

  if (explicitTab !== undefined) {
    next.set("tab", explicitTab);
  }

  for (const [key, value] of source.entries()) {
    if (key !== "tab") {
      next.append(key, value);
    }
  }

  const serialized = next.toString();
  return serialized ? `?${serialized}` : "";
}

export function buildObservatoryPath(
  page: PageId,
  explicitTab?: DamageInspectionTab,
  preserveSearchFrom = "",
): string {
  const { pageId, defaultTab } = normalizePageId(page);
  const basePath = OBSERVATORY_ROUTE_PATHS[pageId];
  if (pageId !== "damage-inspection") {
    return basePath;
  }
  const tab = explicitTab ?? defaultTab;
  return `${basePath}${buildCanonicalSearch(preserveSearchFrom, tab)}`;
}

export function buildPublicPath(routeId: PublicRouteId): string {
  return PUBLIC_ROUTE_PATHS[routeId];
}

function normalizePathname(rawPathname: string): string {
  if (!rawPathname || rawPathname === "/") return "/";
  const collapsed = rawPathname.replace(/\/+$/, "");
  return collapsed === "" ? "/" : collapsed;
}

function parseTabQuery(
  search: string,
  fallback: DamageInspectionTab = "damage",
): { tab: DamageInspectionTab; hasParam: boolean; needsTabNormalize: boolean } {
  const query = search.startsWith("?") ? search.slice(1) : search;
  const params = new URLSearchParams(query);
  const rawTabs = params.getAll("tab");
  if (rawTabs.length === 0) {
    return { tab: fallback, hasParam: false, needsTabNormalize: false };
  }

  let resolvedTab: DamageInspectionTab | null = null;
  for (const rawTab of rawTabs) {
    const lowered = rawTab.trim().toLowerCase();
    if (lowered === "inspection" || lowered === "damage") {
      resolvedTab = lowered;
      break;
    }
  }

  const finalTab = resolvedTab ?? fallback;
  const needsTabNormalize =
    rawTabs.length > 1 || rawTabs[0] !== finalTab;

  return {
    tab: finalTab,
    hasParam: true,
    needsTabNormalize,
  };
}

function resolveLegacyHash(
  hash: string,
  outerSearch: string,
): ResolvedRoute | null {
  if (!hash || !hash.startsWith("#/")) {
    return null;
  }

  const rawFragment = hash.slice(1);
  const qIdx = rawFragment.indexOf("?");
  const hashPathRaw = qIdx === -1 ? rawFragment : rawFragment.slice(0, qIdx);
  const hashSearch = qIdx === -1 ? "" : rawFragment.slice(qIdx);
  const effectiveSearch = hashSearch || outerSearch;
  const hashPath = normalizePathname(hashPathRaw);

  switch (hashPath) {
    case "/":
      return {
        kind: "public",
        routeId: "portal-home",
        canonicalPath: `/${effectiveSearch}`,
        needsReplace: true,
      };
    case "/methodology":
      return {
        kind: "public",
        routeId: "methodology",
        canonicalPath: `/methodology${effectiveSearch}`,
        needsReplace: true,
      };
    case "/study-regions":
      return {
        kind: "public",
        routeId: "study-regions",
        canonicalPath: `/study-regions${effectiveSearch}`,
        needsReplace: true,
      };
    case "/capabilities":
      return {
        kind: "public",
        routeId: "capabilities",
        canonicalPath: `/capabilities${effectiveSearch}`,
        needsReplace: true,
      };
    case "/app":
    case "/overview":
    case "/app/overview":
      return {
        kind: "observatory",
        pageId: "overview",
        damageInspectionTab: "damage",
        canonicalPath: `/app/overview${effectiveSearch}`,
        needsReplace: true,
      };
    case "/spatial-explorer":
    case "/app/spatial-explorer":
      return {
        kind: "observatory",
        pageId: "spatial-explorer",
        damageInspectionTab: "damage",
        canonicalPath: `/app/spatial-explorer${effectiveSearch}`,
        needsReplace: true,
      };
    case "/buildings":
    case "/app/buildings":
      return {
        kind: "observatory",
        pageId: "buildings",
        damageInspectionTab: "damage",
        canonicalPath: `/app/buildings${effectiveSearch}`,
        needsReplace: true,
      };
    case "/spatial-network":
    case "/app/spatial-network":
      return {
        kind: "observatory",
        pageId: "spatial-network",
        damageInspectionTab: "damage",
        canonicalPath: `/app/spatial-network${effectiveSearch}`,
        needsReplace: true,
      };
    case "/model-intelligence":
    case "/app/model-intelligence":
      return {
        kind: "observatory",
        pageId: "model-intelligence",
        damageInspectionTab: "damage",
        canonicalPath: `/app/model-intelligence${effectiveSearch}`,
        needsReplace: true,
      };
    case "/control-centre":
    case "/app/control-centre":
      return {
        kind: "observatory",
        pageId: "control-centre",
        damageInspectionTab: "damage",
        canonicalPath: `/app/control-centre${effectiveSearch}`,
        needsReplace: true,
      };
    case "/damage-intelligence":
    case "/app/damage-intelligence":
      return {
        kind: "observatory",
        pageId: "damage-inspection",
        damageInspectionTab: "damage",
        canonicalPath: `/app/damage-inspection${buildCanonicalSearch(effectiveSearch, "damage")}`,
        needsReplace: true,
      };
    case "/inspection-intelligence":
    case "/app/inspection-intelligence":
      return {
        kind: "observatory",
        pageId: "damage-inspection",
        damageInspectionTab: "inspection",
        canonicalPath: `/app/damage-inspection${buildCanonicalSearch(effectiveSearch, "inspection")}`,
        needsReplace: true,
      };
    case "/damage-inspection":
    case "/app/damage-inspection": {
      const parsed = parseTabQuery(effectiveSearch, "damage");
      return {
        kind: "observatory",
        pageId: "damage-inspection",
        damageInspectionTab: parsed.tab,
        canonicalPath: `/app/damage-inspection${buildCanonicalSearch(effectiveSearch, parsed.tab)}`,
        needsReplace: true,
      };
    }
    case "/simulation-laboratory":
    case "/app/simulation-laboratory":
      return {
        kind: "observatory",
        pageId: "simulation-laboratory",
        damageInspectionTab: "damage",
        canonicalPath: `/app/simulation-laboratory${effectiveSearch}`,
        needsReplace: true,
      };
    case "/research-evidence":
    case "/app/research-evidence":
      return {
        kind: "observatory",
        pageId: "research-evidence",
        damageInspectionTab: "damage",
        canonicalPath: `/app/research-evidence${effectiveSearch}`,
        needsReplace: true,
      };
    default:
      return null;
  }
}

export function resolveRouteFromLocation(
  rawPathname: string,
  rawSearch = "",
  rawHash = "",
): ResolvedRoute {
  const hashResolved = resolveLegacyHash(rawHash, rawSearch);
  if (hashResolved) {
    return hashResolved;
  }

  const pathname = normalizePathname(rawPathname);
  const hadTrailingSlash =
    rawPathname.length > 1 && rawPathname.endsWith("/");

  switch (pathname) {
    case "/":
      return {
        kind: "public",
        routeId: "portal-home",
        canonicalPath: `/${rawSearch}`,
        needsReplace: rawPathname !== "/" || rawHash !== "",
      };
    case "/methodology":
      return {
        kind: "public",
        routeId: "methodology",
        canonicalPath: `/methodology${rawSearch}`,
        needsReplace: hadTrailingSlash || rawHash !== "",
      };
    case "/study-regions":
      return {
        kind: "public",
        routeId: "study-regions",
        canonicalPath: `/study-regions${rawSearch}`,
        needsReplace: hadTrailingSlash || rawHash !== "",
      };
    case "/capabilities":
      return {
        kind: "public",
        routeId: "capabilities",
        canonicalPath: `/capabilities${rawSearch}`,
        needsReplace: hadTrailingSlash || rawHash !== "",
      };
    case "/app":
      return {
        kind: "observatory",
        pageId: "overview",
        damageInspectionTab: "damage",
        canonicalPath: `/app/overview${rawSearch}`,
        needsReplace: true,
      };
    case "/app/overview":
      return {
        kind: "observatory",
        pageId: "overview",
        damageInspectionTab: "damage",
        canonicalPath: `/app/overview${rawSearch}`,
        needsReplace: hadTrailingSlash || rawHash !== "",
      };
    case "/app/spatial-explorer":
      return {
        kind: "observatory",
        pageId: "spatial-explorer",
        damageInspectionTab: "damage",
        canonicalPath: `/app/spatial-explorer${rawSearch}`,
        needsReplace: hadTrailingSlash || rawHash !== "",
      };
    case "/app/buildings":
      return {
        kind: "observatory",
        pageId: "buildings",
        damageInspectionTab: "damage",
        canonicalPath: `/app/buildings${rawSearch}`,
        needsReplace: hadTrailingSlash || rawHash !== "",
      };
    case "/app/spatial-network":
      return {
        kind: "observatory",
        pageId: "spatial-network",
        damageInspectionTab: "damage",
        canonicalPath: `/app/spatial-network${rawSearch}`,
        needsReplace: hadTrailingSlash || rawHash !== "",
      };
    case "/app/model-intelligence":
      return {
        kind: "observatory",
        pageId: "model-intelligence",
        damageInspectionTab: "damage",
        canonicalPath: `/app/model-intelligence${rawSearch}`,
        needsReplace: hadTrailingSlash || rawHash !== "",
      };
    case "/app/control-centre":
      return {
        kind: "observatory",
        pageId: "control-centre",
        damageInspectionTab: "damage",
        canonicalPath: `/app/control-centre${rawSearch}`,
        needsReplace: hadTrailingSlash || rawHash !== "",
      };
    case "/app/damage-inspection": {
      const parsed = parseTabQuery(rawSearch, "damage");
      const canonicalSearch = parsed.hasParam
        ? buildCanonicalSearch(rawSearch, parsed.tab)
        : rawSearch;
      return {
        kind: "observatory",
        pageId: "damage-inspection",
        damageInspectionTab: parsed.tab,
        canonicalPath: `/app/damage-inspection${canonicalSearch}`,
        needsReplace:
          hadTrailingSlash || parsed.needsTabNormalize || rawHash !== "",
      };
    }
    case "/damage-intelligence":
    case "/app/damage-intelligence":
      return {
        kind: "observatory",
        pageId: "damage-inspection",
        damageInspectionTab: "damage",
        canonicalPath: `/app/damage-inspection${buildCanonicalSearch(rawSearch, "damage")}`,
        needsReplace: true,
      };
    case "/inspection-intelligence":
    case "/app/inspection-intelligence":
      return {
        kind: "observatory",
        pageId: "damage-inspection",
        damageInspectionTab: "inspection",
        canonicalPath: `/app/damage-inspection${buildCanonicalSearch(rawSearch, "inspection")}`,
        needsReplace: true,
      };
    case "/app/simulation-laboratory":
      return {
        kind: "observatory",
        pageId: "simulation-laboratory",
        damageInspectionTab: "damage",
        canonicalPath: `/app/simulation-laboratory${rawSearch}`,
        needsReplace: hadTrailingSlash || rawHash !== "",
      };
    case "/app/research-evidence":
      return {
        kind: "observatory",
        pageId: "research-evidence",
        damageInspectionTab: "damage",
        canonicalPath: `/app/research-evidence${rawSearch}`,
        needsReplace: hadTrailingSlash || rawHash !== "",
      };
    default:
      return {
        kind: "not-found",
        requestedPath: rawPathname || "/",
        canonicalPath: `${rawPathname || "/"}${rawSearch}`,
        needsReplace: false,
      };
  }
}
