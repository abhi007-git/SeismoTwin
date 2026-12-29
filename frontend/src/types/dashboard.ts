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
  mlp_predicted?: number | string;
  gcn_predicted?: number | string;
  mlp_prediction?: number | string;
  gcn_prediction?: number | string;
  mlp_confidence?: number;
  mlp_entropy?: number;
  gcn_confidence?: number;
  gcn_entropy?: number;
  uncertainty?: number;
  normalized_entropy?: number;
  uncertainty_normalized_entropy?: number;
  uncertainty_model_disagreement?: boolean;
  uncertainty_probability_mean_absolute_difference?: number;
  uncertainty_uncertainty_priority_score?: number;
  entropy?: number;
  spatial_degree?: number;
  inspection_spatial_degree?: number;
  inspection_score?: number;
  inspection_uncertainty_connectivity_score?: number;
  voi_evsi_unweighted_q75?: number;
  voi_evsi_spatial_weighted_q75?: number;
  disagreement?: boolean;
  latitude?: number;
  longitude?: number;
  dem_raw?: number;
  epicenter_raw?: number;
  fault_raw?: number;
  lithology_raw?: number;
  pgv_raw?: number;
  height_m?: number;
  floors?: number;
  footprint_area_m2?: number;
  neighbors?: Array<string | number>;
  class_probabilities?: {
    mlp?: Record<string, number | null>;
    gcn?: Record<string, number | null>;
  };
  qualification?: string;
  [key: string]: unknown;
}

export interface BuildingsResponse {
  items: BuildingRecord[];
  buildings?: BuildingRecord[];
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
  evsi_unweighted?: number;
  evsi_spatial_weighted?: number;
  latitude?: number;
  longitude?: number;
  damage_lev?: number | string;
  [key: string]: unknown;
}

export interface InspectionRankingsResponse {
  strategy?: string;
  allocation?: string;
  region?: string;
  budget?: number;
  budget_fraction?: number;
  reliability?: number;
  ranking_column?: string;
  requested_budget?: number;
  selected_total?: number;
  returned?: number;
  region_quotas?: Record<string, number> | null;
  qualification?: string;
  items: InspectionRankingRecord[];
  rankings?: InspectionRankingRecord[];
  total?: number;
}

export interface SimulationSummaryRecord {
  policy?: string;
  strategy?: string;
  scenario?: string;
  allocation?: string;
  region?: string;
  infectious_duration?: number;
  containment_success_probability?: number;
  budget_fraction?: number;
  mean_loss?: number;
  mean_score?: number;
  mean_relative_reduction?: number;
  mean_absolute_reduction?: number;
  mean_affected_buildings?: number;
  ci_low?: number;
  ci_high?: number;
  runs?: number;
  n_runs?: number;
  [key: string]: unknown;
}

export interface SimulationArchiveResponse {
  dataset?: string;
  count?: number;
  items: SimulationSummaryRecord[];
  results?: SimulationSummaryRecord[];
  summary?: Record<string, unknown>;
  qualification?: string;
}

export interface StatisticalComparisonRecord {
  comparison?: string;
  comparison_id?: string;
  metric?: string;
  infectious_duration?: number;
  containment_success_probability?: number;
  allocation?: string;
  budget_fraction?: number;
  reference_strategy?: string;
  competitor_strategy?: string;
  mean_paired_difference?: number;
  bootstrap_standard_error?: number;
  simultaneous_ci95_lower?: number;
  simultaneous_ci95_upper?: number;
  positive_paired_difference_fraction?: number;
  max_t_critical_value?: number;
  bootstrap_replicates?: number;
  family_size?: number;
  familywise_confidence_level?: number;
  simultaneous_interval_above_zero?: boolean;
  simultaneous_interval_below_zero?: boolean;
  simultaneous_interval_includes_zero?: boolean;
  paired_runs?: number;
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
  count?: number;
  items: StatisticalComparisonRecord[];
  results?: StatisticalComparisonRecord[];
  total?: number;
  interpretation?: string;
}

export interface GraphSummaryResponse {
  radius_m: number;
  node_count: number;
  undirected_edges: number;
  directed_edges: number;
  mean_degree: number;
  median_degree: number;
  max_degree: number;
  isolated_nodes: number;
  cross_region_edges: number;
  degree_histogram: Array<{ bucket: string; min: number; max: number; count: number }>;
  regional_statistics: Array<Record<string, unknown>>;
  qualification: string;
}

export interface GraphNeighborNode {
  building_id: string;
  region: string;
  hop: number;
  degree: number;
  damage_lev: number | null;
  mlp_predicted: number | null;
  gcn_predicted: number | null;
  uncertainty: number | null;
  latitude: number | null;
  longitude: number | null;
}

export interface GraphNeighborEdge {
  source: string;
  target: string;
  distance_m: number;
  hop: number;
}

export interface GraphNeighborsResponse {
  center_building_id: string;
  center_degree: number;
  hops: number;
  nodes: GraphNeighborNode[];
  edges: GraphNeighborEdge[];
}

export interface ModelRegistryEntry {
  id: "mlp" | "gcn" | string;
  name: string;
  architecture: string;
  graph_edges_used: boolean;
  graph_radius_m?: number;
  checkpoints_count: number;
  checkpoints: string[];
  ablation_variants?: Record<string, number>;
}

export interface ModelRegistryResponse {
  feature_order: string[];
  models: ModelRegistryEntry[];
  mlp_pooled: Array<Record<string, unknown>>;
  gcn_folds: Array<Record<string, unknown>>;
  gcn_ablation: Array<Record<string, unknown>>;
}

export interface PredictRequestPayload {
  model_type: "mlp" | "gcn";
  region: "antakya" | "jindires" | "nurdagi";
  fold: number;
  loss_method?: string;
  building_id?: string;
  features?: Record<string, number>;
}

export interface PredictResponse {
  model_type: string;
  checkpoint: string;
  region_checkpoint: string;
  fold: number;
  loss_method: string;
  source_mode: string;
  building_id: string | null;
  subgraph_nodes: number;
  observed_damage_lev: number | null;
  predicted_class: number;
  confidence: number;
  entropy: number;
  normalized_entropy: number;
  probabilities: Record<string, number>;
  input_features: Record<string, number>;
  provenance: string;
}

export interface SimulationJobPayload {
  strategy: string;
  allocation?: "global" | "region_stratified";
  budget_fraction?: number;
  reliability?: 60 | 75 | 90;
  containment_success_probability?: number;
  infectious_duration?: number;
  seed_fraction?: number;
  transmission_probability?: number;
  runs?: number;
  max_steps?: number;
  region?: "antakya" | "jindires" | "nurdagi" | null;
  seed?: number;
}

export interface SimulationJobRecord {
  job_id: string;
  status: "queued" | "running" | "completed" | "failed" | "cancelled";
  progress: number;
  completed_runs: number;
  total_runs: number;
  created_at: number;
  started_at: number | null;
  finished_at: number | null;
  cancel_requested: boolean;
  params: Record<string, unknown>;
  logs: string[];
  result: {
    budget_buildings: number;
    seed_count: number;
    mean_affected_buildings: number;
    mean_baseline_affected_buildings: number;
    mean_absolute_reduction: number;
    mean_relative_reduction: number;
    std_relative_reduction: number;
    positive_reduction_fraction: number;
    truncation_fraction: number;
    runs: Array<Record<string, unknown>>;
    qualification: string;
  } | null;
  error: string | null;
}

export interface EvidenceSummaryResponse {
  external_validation: {
    record_level: Array<Record<string, unknown>>;
    building_level: Array<Record<string, unknown>>;
  };
  gcn_loss_ablation: Array<Record<string, unknown>>;
  uncertainty_audit: Record<string, unknown>;
  regional_uncertainty: Array<Record<string, unknown>>;
  graph_statistics: Array<Record<string, unknown>>;
  audit_verification: {
    checks_passed: number;
    checks_failed: number;
    horizon_truncated_runs: number;
    total_corrected_runs: number;
  };
}

export interface DatasetsSummaryResponse {
  datasets: Array<{
    id: string;
    name: string;
    format: string;
    rows: number;
    columns?: number;
    size_bytes?: number;
    status: string;
    path: string;
  }>;
  supported_upload_formats: string[];
  max_upload_bytes: number;
}

export interface DatasetInspectResponse {
  filename: string;
  format: string;
  valid: boolean;
  rows: number;
  column_count: number;
  crs: string | null;
  geometry_summary: {
    types: Record<string, number>;
    invalid_geometries: number;
  } | null;
  columns: Array<{ name: string; dtype: string; missing: number }>;
  preview: Array<Record<string, unknown>>;
  note: string;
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

// --- v3 Enhancements: Explainability, Strategy Comparison, Robustness ---

export interface FeatureContribution {
  feature: string;
  label: string;
  unit: string;
  plain_description: string;
  raw_value: number;
  training_mean: number;
  training_std: number;
  z_score: number;
  delta_prob_vs_mean: number;
  input_x_gradient: number;
  gradient_logit: number;
  sensitivity_plus_1sd: number;
  sensitivity_minus_1sd: number;
}

export interface BuildingExplanationResponse {
  building_id: string;
  region: string;
  checkpoint: string;
  fold: number;
  method: string;
  scope: string;
  observed_damage_lev: number | null;
  predicted_class: number;
  predicted_probability: number;
  probabilities: Record<string, number>;
  contributions: FeatureContribution[];
  prioritization_context: {
    normalized_entropy: number | null;
    entropy_percentile: number | null;
    spatial_degree: number | null;
    degree_percentile: number | null;
    model_disagreement: boolean;
    global_voi_spatial_rank_q75: number | null;
    evsi_spatial_weighted_q75: number | null;
  };
  plain_language_rationale: string[];
  warnings: string[];
}

export interface StrategyComparisonSummary {
  strategy: string;
  ranking_column: string;
  selected_count: number;
  unique_count: number;
  mean_normalized_entropy: number | null;
  mean_spatial_degree: number | null;
  mean_evsi_unweighted: number | null;
  mean_evsi_spatial_weighted: number | null;
  disagreement_count: number;
  coverage_fraction: number;
  damage_class_counts: Record<string, number>;
  regional_breakdown: Record<string, number>;
}

export interface StrategyComparisonResponse {
  constraints: {
    region: string;
    population_count: number;
    allocation: "global" | "region_stratified";
    budget_fraction: number;
    requested_budget: number;
    reliability: 60 | 75 | 90;
    region_quotas: Record<string, number> | null;
  };
  strategies: string[];
  summaries: StrategyComparisonSummary[];
  overlap_matrix: number[][];
  jaccard_matrix: number[][];
  consensus_buildings: Array<{
    building_id: string;
    region: string;
    damage_lev: number | null;
    selected_by_count: number;
    selected_by: string[];
    normalized_entropy: number | null;
    spatial_degree: number | null;
    evsi_spatial_weighted: number | null;
    disagreement: boolean;
  }>;
  qualification: string;
}

export interface RobustnessBlock {
  label: string;
  source_file: string;
  status: string;
  row_count: number;
  rows: Array<Record<string, unknown>>;
  note: string;
}

export interface RobustnessExperimentsResponse {
  feature_ablation: RobustnessBlock;
  gcn_loss_ablation: RobustnessBlock;
  voi_budget_stability: RobustnessBlock;
  voi_reliability_stability: RobustnessBlock;
  voi_strategy_overlap: RobustnessBlock;
  gcn_fold_variation: RobustnessBlock;
  external_validation: RobustnessBlock;
}
