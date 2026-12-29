import type { AssessTab, PrimaryNavId, PublicRouteId, ResearchTab } from "./navigation";

export type ResolvedAppRoute =
  | { kind: "public"; routeId: PublicRouteId; canonicalPath: string; needsReplace: boolean }
  | {
      kind: "app";
      navId: PrimaryNavId;
      assessTab: AssessTab;
      researchTab: ResearchTab;
      canonicalPath: string;
      needsReplace: boolean;
    }
  | { kind: "not-found"; requestedPath: string; canonicalPath: string; needsReplace: boolean };

function cleanPathname(raw: string): string {
  if (!raw || raw === "/") return "/";
  const trimmed = raw.replace(/\/+$/, "");
  return trimmed || "/";
}

function getTabParam(search: string): string | null {
  try {
    const q = search.startsWith("?") ? search.slice(1) : search;
    return new URLSearchParams(q).get("tab")?.trim().toLowerCase() ?? null;
  } catch {
    return null;
  }
}

export function resolveRouteFromLocation(
  rawPathname: string,
  rawSearch = "",
  rawHash = "",
): ResolvedAppRoute {
  // Support legacy hash routes (#/app/overview, #/spatial-explorer, etc.)
  if (rawHash && rawHash.startsWith("#/")) {
    const frag = rawHash.slice(1);
    const qi = frag.indexOf("?");
    const hashPath = qi === -1 ? frag : frag.slice(0, qi);
    const hashSearch = qi === -1 ? rawSearch : frag.slice(qi);
    const resolved = resolveRouteFromLocation(hashPath, hashSearch, "");
    return { ...resolved, needsReplace: true };
  }

  const pathname = cleanPathname(rawPathname);
  const hadTrailing = rawPathname.length > 1 && rawPathname.endsWith("/");
  const tabParam = getTabParam(rawSearch);

  switch (pathname) {
    // Public Website
    case "/":
      return { kind: "public", routeId: "home", canonicalPath: "/", needsReplace: rawPathname !== "/" };
    case "/methodology":
      return { kind: "public", routeId: "methodology", canonicalPath: "/methodology", needsReplace: hadTrailing };
    case "/study-regions":
      return { kind: "public", routeId: "study-regions", canonicalPath: "/study-regions", needsReplace: hadTrailing };
    case "/capabilities":
      return { kind: "public", routeId: "capabilities", canonicalPath: "/capabilities", needsReplace: hadTrailing };

    // New Canonical 6 Workflows + System
    case "/app":
      return { kind: "app", navId: "overview", assessTab: "record", researchTab: "methodology", canonicalPath: "/app/overview", needsReplace: true };
    case "/app/overview":
    case "/overview":
      return { kind: "app", navId: "overview", assessTab: "record", researchTab: "methodology", canonicalPath: "/app/overview", needsReplace: pathname !== "/app/overview" || hadTrailing };

    case "/app/explore":
    case "/app/spatial-explorer":
    case "/spatial-explorer":
      return { kind: "app", navId: "explore", assessTab: "record", researchTab: "methodology", canonicalPath: `/app/explore${rawSearch}`, needsReplace: pathname !== "/app/explore" || hadTrailing };

    case "/app/assess": {
      const t: AssessTab = tabParam === "predictions" || tabParam === "network" ? tabParam : "record";
      return { kind: "app", navId: "assess", assessTab: t, researchTab: "methodology", canonicalPath: `/app/assess${rawSearch}`, needsReplace: hadTrailing };
    }
    case "/app/buildings":
    case "/buildings":
      return { kind: "app", navId: "assess", assessTab: "record", researchTab: "methodology", canonicalPath: "/app/assess?tab=record", needsReplace: true };
    case "/app/spatial-network":
    case "/spatial-network":
      return { kind: "app", navId: "assess", assessTab: "network", researchTab: "methodology", canonicalPath: "/app/assess?tab=network", needsReplace: true };

    case "/app/damage-inspection":
      if (tabParam === "inspection") {
        return { kind: "app", navId: "prioritise", assessTab: "record", researchTab: "methodology", canonicalPath: "/app/prioritise", needsReplace: true };
      }
      return { kind: "app", navId: "assess", assessTab: "predictions", researchTab: "methodology", canonicalPath: "/app/assess?tab=predictions", needsReplace: true };
    case "/app/damage-intelligence":
    case "/damage-intelligence":
      return { kind: "app", navId: "assess", assessTab: "predictions", researchTab: "methodology", canonicalPath: "/app/assess?tab=predictions", needsReplace: true };

    case "/app/prioritise":
    case "/app/inspection-intelligence":
    case "/inspection-intelligence":
      return { kind: "app", navId: "prioritise", assessTab: "record", researchTab: "methodology", canonicalPath: "/app/prioritise", needsReplace: pathname !== "/app/prioritise" || hadTrailing };

    case "/app/simulate":
    case "/app/simulation-laboratory":
    case "/simulation-laboratory":
      return { kind: "app", navId: "simulate", assessTab: "record", researchTab: "methodology", canonicalPath: "/app/simulate", needsReplace: pathname !== "/app/simulate" || hadTrailing };

    case "/app/research": {
      const rt: ResearchTab =
        tabParam === "models" ||
        tabParam === "robustness" ||
        tabParam === "statistics" ||
        tabParam === "limitations"
          ? tabParam
          : "methodology";
      return { kind: "app", navId: "research", assessTab: "record", researchTab: rt, canonicalPath: `/app/research${rawSearch}`, needsReplace: hadTrailing };
    }
    case "/app/model-intelligence":
    case "/model-intelligence":
      return { kind: "app", navId: "research", assessTab: "record", researchTab: "models", canonicalPath: "/app/research?tab=models", needsReplace: true };
    case "/app/research-evidence":
    case "/research-evidence":
      return { kind: "app", navId: "research", assessTab: "record", researchTab: "statistics", canonicalPath: "/app/research?tab=statistics", needsReplace: true };

    case "/app/system":
    case "/app/control-centre":
    case "/control-centre":
      return { kind: "app", navId: "system", assessTab: "record", researchTab: "methodology", canonicalPath: "/app/system", needsReplace: pathname !== "/app/system" || hadTrailing };

    default:
      return { kind: "not-found", requestedPath: rawPathname || "/", canonicalPath: rawPathname || "/", needsReplace: false };
  }
}

export function buildAppPath(
  navId: PrimaryNavId,
  options?: { assessTab?: AssessTab; researchTab?: ResearchTab },
): string {
  if (navId === "assess" && options?.assessTab && options.assessTab !== "record") {
    return `/app/assess?tab=${options.assessTab}`;
  }
  if (navId === "research" && options?.researchTab && options.researchTab !== "methodology") {
    return `/app/research?tab=${options.researchTab}`;
  }
  return navId === "system" ? "/app/system" : `/app/${navId}`;
}
