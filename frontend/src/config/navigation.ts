import type { NavItemConfig, PublicNavItemConfig } from "../types/dashboard";

export const NAV_ITEMS: NavItemConfig[] = [
  {
    id: "overview",
    label: "Observatory Hub",
    section: "INTELLIGENCE",
    description:
      "Post-earthquake regional inventory, damage label distribution, and out-of-fold spatial validation telemetry.",
  },
  {
    id: "spatial-explorer",
    label: "Spatial Explorer",
    section: "INTELLIGENCE",
    description:
      "Inspect verified building footprints, regional boundaries, and spatial graph attributes across study regions.",
  },
  {
    id: "damage-inspection",
    label: "Damage & Inspection",
    section: "DECISION SUPPORT",
    description:
      "Examine class-level precision/recall behaviour, predictive uncertainty, and value-of-information inspection prioritisation.",
  },
  {
    id: "simulation-laboratory",
    label: "Simulation Laboratory",
    section: "DECISION SUPPORT",
    description:
      "Explore recorded spatial disruption and containment experiments under alternative hypothetical assumptions.",
  },
  {
    id: "research-evidence",
    label: "Research & Evidence",
    section: "EVIDENCE",
    description:
      "Review dataset provenance, methodological assumptions, statistical tests, and interpretation boundaries.",
  },
];

export const PUBLIC_NAV_ITEMS: PublicNavItemConfig[] = [
  {
    id: "portal-home",
    label: "Portal Home",
    path: "/",
    kicker: "SEISMOTWIN · PUBLIC SCIENTIFIC PORTAL",
    description:
      "Research overview, motivation, and scope boundaries for earthquake building damage intelligence across Antakya, Jindires, and Nurdagi.",
  },
  {
    id: "methodology",
    label: "Methodology",
    path: "/methodology",
    kicker: "SCIENTIFIC METHODOLOGY · VALIDATION & ASSUMPTIONS",
    description:
      "Spatially blocked validation without boundary buffers, label provenance boundaries, and conditional simulation design.",
  },
  {
    id: "study-regions",
    label: "Study Regions",
    path: "/study-regions",
    kicker: "REGIONAL COHORTS · ANTAKYA · JINDIRES · NURDAGI",
    description:
      "Regional seismic inventory coverage, class imbalance structure, and spatial proximity graph topology across the three study sites.",
  },
  {
    id: "capabilities",
    label: "Capabilities",
    path: "/capabilities",
    kicker: "PLATFORM ARCHITECTURE · EXPLORER & SIMULATION",
    description:
      "Interactive spatial inspection, MLP vs. GCN diagnostic comparison, VOI inspection prioritisation, and statistical comparison modules.",
  },
];
