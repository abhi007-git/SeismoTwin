export type PrimaryNavId =
  | "overview"
  | "explore"
  | "assess"
  | "prioritise"
  | "simulate"
  | "research"
  | "system";

export type AssessTab = "record" | "predictions" | "network";
export type ResearchTab = "methodology" | "models" | "robustness" | "statistics" | "limitations";
export type PublicRouteId = "home" | "methodology" | "study-regions" | "capabilities";

export interface NavItemDef {
  id: PrimaryNavId;
  label: string;
  path: string;
  description: string;
  secondary?: boolean;
}

export const PRIMARY_NAV: NavItemDef[] = [
  {
    id: "overview",
    label: "Overview",
    path: "/app/overview",
    description: "What SeismoTwin covers, key findings, and where to begin.",
  },
  {
    id: "explore",
    label: "Explore",
    path: "/app/explore",
    description: "Interactive map of Antakya, Jindires, and Nurdagi building footprints.",
  },
  {
    id: "assess",
    label: "Assess",
    path: "/app/assess",
    description: "Building records, model predictions, uncertainty, and spatial context.",
  },
  {
    id: "prioritise",
    label: "Prioritise",
    path: "/app/prioritise",
    description: "Guided inspection ranking strategies under budget and reliability rules.",
  },
  {
    id: "simulate",
    label: "Simulate",
    path: "/app/simulate",
    description: "Configure and run conditional disruption scenarios and compare policies.",
  },
  {
    id: "research",
    label: "Research",
    path: "/app/research",
    description: "Methodology, model evaluation, statistical tests, and limitations.",
  },
];

export const SYSTEM_NAV: NavItemDef = {
  id: "system",
  label: "System & Diagnostics",
  path: "/app/system",
  description: "API health probes, dataset inventory, and schema validation.",
  secondary: true,
};

export const ALL_NAV_ITEMS: NavItemDef[] = [...PRIMARY_NAV, SYSTEM_NAV];

export const PUBLIC_NAV: { id: PublicRouteId; label: string; path: string }[] = [
  { id: "home", label: "Home", path: "/" },
  { id: "methodology", label: "Methodology", path: "/methodology" },
  { id: "study-regions", label: "Study Regions", path: "/study-regions" },
  { id: "capabilities", label: "Capabilities", path: "/capabilities" },
];
