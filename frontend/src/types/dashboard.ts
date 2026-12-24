export type CanonicalObservatoryPageId =
  | "overview"
  | "spatial-explorer"
  | "buildings"
  | "spatial-network"
  | "damage-inspection"
  | "simulation-laboratory"
  | "model-intelligence"
  | "research-evidence"
  | "control-centre";

export type LegacyPageId =
  | "damage-intelligence"
  | "inspection-intelligence";

export type PageId = CanonicalObservatoryPageId | LegacyPageId;

export type DamageInspectionTab = "damage" | "inspection";

export type StudyRegionFilter = "all" | "antakya" | "jindires" | "nurdagi";

export type PublicRouteId =
  | "portal-home"
  | "methodology"
  | "study-regions"
  | "capabilities";

export type ThemeMode = "dark" | "light";

export interface NavItemConfig {
  id: CanonicalObservatoryPageId;
  label: string;
  section: "INTELLIGENCE" | "DECISION SUPPORT" | "EVIDENCE" | "SYSTEM";
  description: string;
}

export interface PublicNavItemConfig {
  id: PublicRouteId;
  label: string;
  path: string;
  kicker: string;
  description: string;
}

export type ResolvedRoute =
  | {
      kind: "public";
      routeId: PublicRouteId;
      canonicalPath: string;
      needsReplace: boolean;
    }
  | {
      kind: "observatory";
      pageId: CanonicalObservatoryPageId;
      damageInspectionTab: DamageInspectionTab;
      canonicalPath: string;
      needsReplace: boolean;
    }
  | {
      kind: "not-found";
      requestedPath: string;
      canonicalPath: string;
      needsReplace: boolean;
    };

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

export interface GeoJsonFeatureProperties {
  building_id?: string | number;
  region?: string;
  damage_lev?: number | string;
  damage_class?: number | string;
  predicted_class?: number | string;
  gcn_pred?: number | string;
  mlp_pred?: number | string;
  normalized_entropy?: number;
  entropy?: number;
  spatial_degree?: number;
  [key: string]: unknown;
}

export interface GeoJsonGeometry {
  type: "Point" | "MultiPoint" | "LineString" | "MultiLineString" | "Polygon" | "MultiPolygon";
  coordinates: unknown;
}

export interface GeoJsonFeature {
  type: "Feature";
  geometry: GeoJsonGeometry | null;
  properties: GeoJsonFeatureProperties | null;
}

export interface RegionGeoJsonCollection {
  type: "FeatureCollection";
  features: GeoJsonFeature[];
  region?: string;
  total?: number;
}

export interface BuildingRecord {
  building_id: string | number;
  region?: string;
  damage_lev?: number | string;
  damage_class?: number | string;
  mlp_prediction?: number | string;
  gcn_prediction?: number | string;
  normalized_entropy?: number;
  entropy?: number;
  spatial_degree?: number;
  disagreement?: boolean;
  latitude?: number;
  longitude?: number;
  height_m?: number;
  floors?: number;
  footprint_area_m2?: number;
  neighbors?: Array<string | number>;
  [key: string]: unknown;
}

export interface BuildingsResponse {
  items: BuildingRecord[];
  total?: number;
  offset?: number;
  limit?: number;
}

export interface InspectionRankingRecord {
  rank?: number;
  building_id: string | number;
  region?: string;
  strategy?: string;
  score?: number;
  priority_score?: number;
  normalized_entropy?: number;
  spatial_degree?: number;
  damage_lev?: number | string;
  [key: string]: unknown;
}

export interface InspectionRankingsResponse {
  strategy?: string;
  region?: string;
  budget?: number;
  items: InspectionRankingRecord[];
  total?: number;
}

export interface SimulationSummaryRecord {
  policy?: string;
  strategy?: string;
  scenario?: string;
  region?: string;
  mean_loss?: number;
  mean_score?: number;
  ci_low?: number;
  ci_high?: number;
  runs?: number;
  n_runs?: number;
  [key: string]: unknown;
}

export interface SimulationArchiveResponse {
  dataset?: string;
  items: SimulationSummaryRecord[];
  summary?: Record<string, unknown>;
}

export interface StatisticalComparisonRecord {
  comparison?: string;
  metric?: string;
  model_a?: string;
  model_b?: string;
  statistic?: number;
  p_value?: number;
  adjusted_p_value?: number;
  effect_size?: number;
  significant?: boolean;
  [key: string]: unknown;
}

export interface StatisticalComparisonsResponse {
  items: StatisticalComparisonRecord[];
  total?: number;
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

export interface StoredPanelLayoutV2 {
  version: number;
  layout: PanelLayoutMap;
  focusOrder: OverviewPanelId[];
}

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

export interface EndpointProbeResult {
  endpoint: string;
  label: string;
  status: number | null;
  ok: boolean;
  latencyMs: number;
  detail: string;
}
