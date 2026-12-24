import type { NavItemConfig, PublicNavItemConfig } from "../types/dashboard";

export const NAV_ITEMS: NavItemConfig[] = [
  {
    id: "overview",
    label: "Observatory",
    section: "INTELLIGENCE",
    description:
      "Regional coverage, damage distribution, model status, spatial graph overview, and provenance snapshot.",
  },
  {
    id: "spatial-explorer",
    label: "Earth Explorer",
    section: "INTELLIGENCE",
    description:
      "Interactive MapLibre GL exploration of EPSG:4326 study-region centroids, footprints, layers, and building lookup.",
  },
  {
    id: "buildings",
    label: "Building Intelligence",
    section: "INTELLIGENCE",
    description:
      "Inspect individual buildings with an interactive 3D structural twin, damage class modes, uncertainty, and provenance.",
  },
  {
    id: "spatial-network",
    label: "Spatial Network",
    section: "INTELLIGENCE",
    description:
      "Explore spatial proximity graph topology, degree distributions, isolated buildings, and ego-network neighbourhoods.",
  },
  {
    id: "damage-inspection",
    label: "Inspection Intelligence",
    section: "DECISION SUPPORT",
    description:
      "Compare prioritization strategies, budgets, thresholds, and deterministic replay strictly following ranked API output.",
  },
  {
    id: "simulation-laboratory",
    label: "Simulation Laboratory",
    section: "DECISION SUPPORT",
    description:
      "Configure hypothetical scenario parameters and inspect archived disruption policy evaluations.",
  },
  {
    id: "model-intelligence",
    label: "Model Intelligence",
    section: "EVIDENCE",
    description:
      "Compare MLP and GCN validation metrics, class-wise precision/recall/F1, confusion matrices, and uncertainty.",
  },
  {
    id: "research-evidence",
    label: "Research Evidence",
    section: "EVIDENCE",
    description:
      "Archival reading dossier covering dataset provenance, methodology, paired statistical tests, and limitations.",
  },
  {
    id: "control-centre",
    label: "Control Centre",
    section: "SYSTEM",
    description:
      "Backend endpoint health probes, client-side CSV/GeoJSON schema validation, proxy boundaries, and data exports.",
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
    kicker: "PLATFORM ARCHITECTURE · NINE WORKSPACES",
    description:
      "Interactive 3D building twin, geospatial mapping, spatial graph topology, inspection prioritization, and statistical evidence.",
  },
];
