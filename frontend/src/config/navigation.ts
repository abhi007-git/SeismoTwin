import type { NavItemConfig } from "../types/dashboard";

export const NAV_ITEMS: NavItemConfig[] = [
  {
    id: "overview",
    label: "Overview",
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
    id: "damage-intelligence",
    label: "Damage Intelligence",
    section: "INTELLIGENCE",
    description:
      "Examine class-level precision/recall behaviour, confusion matrices, and predictive uncertainty.",
  },
  {
    id: "inspection-intelligence",
    label: "Inspection Intelligence",
    section: "DECISION SUPPORT",
    description:
      "Compare uncertainty, spatial degree, and value-of-information inspection prioritisation strategies.",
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
