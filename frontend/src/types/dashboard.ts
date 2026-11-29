export type PageId =
  | "overview"
  | "spatial-explorer"
  | "damage-intelligence"
  | "inspection-intelligence"
  | "simulation-laboratory"
  | "research-evidence";

export type ThemeMode = "dark" | "light";

export interface NavItemConfig {
  id: PageId;
  label: string;
  section: "INTELLIGENCE" | "DECISION SUPPORT" | "EVIDENCE";
  description: string;
}

export interface HealthResponse {
  status: string;
  project: string;
  building_count: number;
  simulation_datasets: Record<string, number>;
  statistical_comparisons: number;
}

export interface ClassMetric {
  damage_class: number;
  precision: number;
  recall: number;
  f1: number;
  support: number;
}

export interface ModelMetrics {
  model: string;
  sample_count: number;
  accuracy: number;
  balanced_accuracy: number;
  macro_f1: number;
  class_metrics: ClassMetric[];
  confusion_matrix?: number[][];
  confusion_matrix_labels?: number[];
}

export interface UncertaintySummary {
  mean_normalized_entropy: number;
  model_disagreement_count: number;
}

export interface OverviewResponse {
  project: string;
  building_count: number;
  region_count: number;
  regions: Record<string, number>;
  damage_class_distribution: Record<string, number>;
  model_metrics: {
    mlp: ModelMetrics;
    gcn: ModelMetrics;
  };
  uncertainty: UncertaintySummary;
  research_qualification: string;
}

export interface RegionSummary {
  region: string;
  building_count: number;
  damage_distribution: Record<string, number>;
}

export interface RegionsResponse {
  regions: RegionSummary[];
}

export interface DashboardData {
  health: HealthResponse;
  overview: OverviewResponse;
  regions: RegionsResponse;
  fetchedAt: string;
}

export type PanelSnapSlot =
  | "top-left"
  | "top-right"
  | "bottom-left"
  | "bottom-right";

export type OverviewPanelId =
  | "telemetry-regional"
  | "damage-uncertainty"
  | "model-evidence"
  | "research-provenance";

export interface FloatingPanelState {
  snap: PanelSnapSlot;
  minimized: boolean;
  x: number;
  y: number;
}

export type PanelLayoutMap = Record<OverviewPanelId, FloatingPanelState>;

export type InspectorTarget =
  | {
      kind: "region";
      regionName: string;
      regionSummary: RegionSummary | null;
      totalBuildings: number | null;
    }
  | {
      kind: "model-evidence";
      mlp: ModelMetrics;
      gcn: ModelMetrics;
    }
  | {
      kind: "qualification";
      uncertainty: UncertaintySummary | undefined;
      researchQualification: string | undefined;
      buildingCount: number | null;
      health: HealthResponse | null;
    };
