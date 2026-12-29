import type {
  BuildingExplanationResponse,
  BuildingRecord,
  BuildingsResponse,
  DashboardData,
  DatasetInspectResponse,
  DatasetsSummaryResponse,
  EvidenceSummaryResponse,
  GraphNeighborsResponse,
  GraphSummaryResponse,
  HealthResponse,
  InspectionRankingRecord,
  InspectionRankingsResponse,
  ModelRegistryResponse,
  OverviewResponse,
  PredictRequestPayload,
  PredictResponse,
  RegionGeoJsonCollection,
  RegionsResponse,
  RobustnessExperimentsResponse,
  SimulationArchiveResponse,
  SimulationJobPayload,
  SimulationJobRecord,
  SimulationSummaryRecord,
  StatisticalComparisonRecord,
  StatisticalComparisonsResponse,
  StrategyComparisonResponse,
} from "../types/dashboard";

export const DEFAULT_REQUEST_TIMEOUT_MS = 15_000;
export const GEOJSON_REQUEST_TIMEOUT_MS = 30_000;
export const POST_REQUEST_TIMEOUT_MS = 30_000;

export const STRATEGY_API_ALIASES: Record<string, string> = {
  random: "random",
  uncertainty: "highest_uncertainty",
  highest_uncertainty: "highest_uncertainty",
  spatial_degree: "highest_spatial_degree",
  highest_spatial_degree: "highest_spatial_degree",
  uncertainty_connectivity: "uncertainty_x_connectivity",
  uncertainty_x_connectivity: "uncertainty_x_connectivity",
  voi_unweighted: "voi_unweighted",
  voi_spatial: "voi_spatial_weighted",
  voi_spatial_weighted: "voi_spatial_weighted",
};

export function normalizeInspectionStrategy(strategy?: string): string | undefined {
  if (!strategy) return undefined;
  const key = strategy.trim().toLowerCase();
  return STRATEGY_API_ALIASES[key] ?? key;
}

function normalizeBuildingRecord(raw: BuildingRecord): BuildingRecord {
  const mlpPred = raw.mlp_predicted ?? raw.mlp_prediction;
  const gcnPred = raw.gcn_predicted ?? raw.gcn_prediction;
  const entropy =
    raw.normalized_entropy ??
    raw.uncertainty_normalized_entropy ??
    raw.uncertainty;
  const spatialDegree = raw.spatial_degree ?? raw.inspection_spatial_degree;
  const disagreement =
    raw.disagreement ??
    (typeof raw.uncertainty_model_disagreement === "boolean"
      ? raw.uncertainty_model_disagreement
      : mlpPred !== undefined && gcnPred !== undefined
        ? String(mlpPred) !== String(gcnPred)
        : undefined);

  return {
    ...raw,
    mlp_predicted: mlpPred,
    gcn_predicted: gcnPred,
    mlp_prediction: mlpPred,
    gcn_prediction: gcnPred,
    normalized_entropy: typeof entropy === "number" ? entropy : raw.normalized_entropy,
    spatial_degree: typeof spatialDegree === "number" ? spatialDegree : raw.spatial_degree,
    disagreement,
  };
}

/**
 * Validates and normalizes an API base URL (empty string means same-origin /api/v1).
 * Rejects non-HTTP(S) schemes and embedded credentials, and strips trailing slashes.
 */
export function normalizeApiBaseUrl(raw?: string | null): string {
  const trimmed = (raw ?? "").trim();
  if (!trimmed) return "";

  try {
    const parsed = new URL(trimmed);
    if (parsed.protocol !== "http:" && parsed.protocol !== "https:") {
      return "";
    }
    if (parsed.username || parsed.password) {
      return "";
    }
    let cleanPath = parsed.pathname === "/" ? "" : parsed.pathname.replace(/\/+$/, "");
    // Avoid double-prefixing /api/v1/api/v1/* if users paste the full API prefix
    cleanPath = cleanPath.replace(/\/api(?:\/v1)?$/i, "");
    return `${parsed.origin}${cleanPath}`;
  } catch {
    return "";
  }
}

export function buildApiUrl(path: string, base: string = API_BASE): string {
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  return `${base}${normalizedPath}`;
}

export const API_BASE = normalizeApiBaseUrl(import.meta.env?.VITE_API_BASE_URL);

export class DashboardApiError extends Error {
  readonly status: number;
  readonly detail: string;

  constructor(status: number, detail: string, message?: string) {
    super(message ?? detail);
    this.name = "DashboardApiError";
    this.status = status;
    this.detail = detail;
  }
}

export function isUnconfigured503Error(
  status: number | null | undefined,
  message: string | undefined,
): boolean {
  return status === 503 && /FASTAPI_BACKEND_URL/i.test(message ?? "");
}

function buildQuery(params: Record<string, string | number | boolean | undefined | null>): string {
  const sp = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && String(value).trim() !== "") {
      sp.set(key, String(value));
    }
  });
  const encoded = sp.toString();
  return encoded ? `?${encoded}` : "";
}

function createTimeoutController(
  timeoutMs: number,
  externalSignal?: AbortSignal,
): { signal: AbortSignal; didTimeout: () => boolean; cleanup: () => void } {
  const controller = new AbortController();
  let timedOut = false;

  const timer = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, timeoutMs);

  const onExternalAbort = () => {
    controller.abort();
  };

  if (externalSignal) {
    if (externalSignal.aborted) {
      controller.abort();
    } else {
      externalSignal.addEventListener("abort", onExternalAbort, { once: true });
    }
  }

  return {
    signal: controller.signal,
    didTimeout: () => timedOut,
    cleanup: () => {
      clearTimeout(timer);
      externalSignal?.removeEventListener("abort", onExternalAbort);
    },
  };
}

async function fetchJson<T>(
  path: string,
  signal?: AbortSignal,
  timeoutMs = DEFAULT_REQUEST_TIMEOUT_MS,
): Promise<T> {
  const url = buildApiUrl(path);
  const timeout = createTimeoutController(timeoutMs, signal);

  try {
    const response = await fetch(url, {
      method: "GET",
      headers: { Accept: "application/json" },
      signal: timeout.signal,
    });

    if (!response.ok) {
      let detail = response.statusText || "Request failed";
      try {
        const payload = (await response.json()) as { detail?: unknown };
        if (typeof payload.detail === "string" && payload.detail.trim() !== "") {
          detail = payload.detail;
        }
      } catch {
        // Ignore non-JSON error body
      }

      throw new DashboardApiError(
        response.status,
        detail,
        `API ${response.status}: ${detail}`,
      );
    }

    const contentType = response.headers.get("content-type") ?? "";
    if (!/json/i.test(contentType)) {
      const preview = (await response.text()).slice(0, 120).trim();
      throw new DashboardApiError(
        502,
        preview.startsWith("<")
          ? "Received HTML instead of JSON from /api/v1. Set VITE_API_BASE_URL (or FASTAPI_BACKEND_URL) to your running FastAPI server."
          : `Expected JSON from ${url} but received ${contentType || "unknown content type"}.`,
      );
    }

    return (await response.json()) as T;
  } catch (err) {
    if (err instanceof DashboardApiError) throw err;
    if (timeout.didTimeout()) {
      throw new DashboardApiError(
        504,
        `Request timed out after ${timeoutMs}ms.`,
        `API 504: Request timed out after ${timeoutMs}ms.`,
      );
    }
    throw err;
  } finally {
    timeout.cleanup();
  }
}

async function postJson<T>(
  path: string,
  body: unknown,
  signal?: AbortSignal,
  timeoutMs = POST_REQUEST_TIMEOUT_MS,
): Promise<T> {
  const url = buildApiUrl(path);
  const timeout = createTimeoutController(timeoutMs, signal);

  try {
    const response = await fetch(url, {
      method: "POST",
      headers: {
        Accept: "application/json",
        "Content-Type": "application/json",
      },
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: timeout.signal,
    });

    if (!response.ok) {
      let detail = response.statusText || "Request failed";
      try {
        const payload = (await response.json()) as { detail?: unknown };
        if (typeof payload.detail === "string" && payload.detail.trim() !== "") {
          detail = payload.detail;
        } else if (Array.isArray(payload.detail)) {
          detail = payload.detail
            .map((item) =>
              typeof item === "object" && item && "msg" in item
                ? String((item as { msg: unknown }).msg)
                : String(item),
            )
            .join("; ");
        }
      } catch {
        // Ignore non-JSON error body
      }

      throw new DashboardApiError(
        response.status,
        detail,
        `API ${response.status}: ${detail}`,
      );
    }

    const contentType = response.headers.get("content-type") ?? "";
    if (!/json/i.test(contentType)) {
      const preview = (await response.text()).slice(0, 120).trim();
      throw new DashboardApiError(
        502,
        preview.startsWith("<")
          ? "Received HTML instead of JSON from /api/v1. Set VITE_API_BASE_URL (or FASTAPI_BACKEND_URL) to your running FastAPI server."
          : `Expected JSON from ${url} but received ${contentType || "unknown content type"}.`,
      );
    }

    return (await response.json()) as T;
  } catch (err) {
    if (err instanceof DashboardApiError) throw err;
    if (timeout.didTimeout()) {
      throw new DashboardApiError(
        504,
        `Request timed out after ${timeoutMs}ms.`,
        `API 504: Request timed out after ${timeoutMs}ms.`,
      );
    }
    throw err;
  } finally {
    timeout.cleanup();
  }
}

export async function probeApiEndpoint(
  endpoint: string,
  label: string,
  timeoutMs = DEFAULT_REQUEST_TIMEOUT_MS,
  signal?: AbortSignal,
): Promise<{
  endpoint: string;
  label: string;
  status: number | null;
  ok: boolean;
  latencyMs: number;
  detail: string;
}> {
  const start = performance.now();
  const timeout = createTimeoutController(timeoutMs, signal);

  try {
    const res = await fetch(buildApiUrl(endpoint), {
      method: "GET",
      headers: { Accept: "application/json" },
      signal: timeout.signal,
    });
    const latencyMs = Math.round(performance.now() - start);
    let detail = res.statusText || (res.ok ? "OK" : "Error");
    if (!res.ok) {
      try {
        const payload = (await res.json()) as { detail?: unknown };
        if (typeof payload.detail === "string" && payload.detail.trim() !== "") {
          detail = payload.detail;
        }
      } catch {
        // Keep HTTP status text
      }
    }
    return {
      endpoint,
      label,
      status: res.status,
      ok: res.ok,
      latencyMs,
      detail,
    };
  } catch (err) {
    const latencyMs = Math.round(performance.now() - start);
    return {
      endpoint,
      label,
      status: timeout.didTimeout() ? 504 : null,
      ok: false,
      latencyMs,
      detail: timeout.didTimeout()
        ? `Timed out after ${timeoutMs}ms.`
        : err instanceof Error
          ? err.message
          : "Network error",
    };
  } finally {
    timeout.cleanup();
  }
}

export async function fetchDashboardData(
  signal?: AbortSignal,
): Promise<DashboardData> {
  const [health, overview, regions] = await Promise.all([
    fetchJson<HealthResponse>("/api/v1/health", signal),
    fetchJson<OverviewResponse>("/api/v1/overview", signal),
    fetchJson<RegionsResponse>("/api/v1/regions", signal),
  ]);

  return {
    health,
    overview,
    regions,
    fetchedAt: new Date().toISOString(),
  };
}

export async function fetchRegionGeoJson(
  region: string,
  signal?: AbortSignal,
): Promise<RegionGeoJsonCollection> {
  return fetchJson<RegionGeoJsonCollection>(
    `/api/v1/regions/${encodeURIComponent(region.toLowerCase())}/geojson`,
    signal,
    GEOJSON_REQUEST_TIMEOUT_MS,
  );
}

export async function fetchBuildings(
  params: {
    region?: string;
    damage_class?: string | number;
    disagreement?: boolean;
    limit?: number;
    offset?: number;
  } = {},
  signal?: AbortSignal,
): Promise<BuildingsResponse> {
  const qs = buildQuery(params);
  const raw = await fetchJson<
    (BuildingsResponse & { buildings?: BuildingRecord[] }) | BuildingRecord[]
  >(`/api/v1/buildings${qs}`, signal);
  if (Array.isArray(raw)) {
    const normalized = raw.map(normalizeBuildingRecord);
    return { items: normalized, buildings: normalized, total: normalized.length };
  }
  const list = Array.isArray(raw.buildings)
    ? raw.buildings
    : Array.isArray(raw.items)
      ? raw.items
      : [];
  const normalized = list.map(normalizeBuildingRecord);
  return {
    ...raw,
    items: normalized,
    buildings: normalized,
    total: raw.total ?? normalized.length,
  };
}

export async function fetchBuildingDetail(
  buildingId: string | number,
  signal?: AbortSignal,
): Promise<BuildingRecord> {
  const raw = await fetchJson<
    | BuildingRecord
    | {
        building?: BuildingRecord;
        class_probabilities?: BuildingRecord["class_probabilities"];
        qualification?: string;
      }
  >(`/api/v1/buildings/${encodeURIComponent(String(buildingId))}`, signal);

  if (raw && typeof raw === "object" && "building" in raw && raw.building) {
    const wrapped = raw as {
      building: BuildingRecord;
      class_probabilities?: BuildingRecord["class_probabilities"];
      qualification?: string;
    };
    return normalizeBuildingRecord({
      ...wrapped.building,
      class_probabilities: wrapped.class_probabilities,
      qualification: wrapped.qualification,
    });
  }
  return normalizeBuildingRecord(raw as BuildingRecord);
}

export async function fetchInspectionRankings(
  params: {
    strategy?: string;
    allocation?: "global" | "region_stratified";
    budget_fraction?: number;
    reliability?: 60 | 75 | 90;
    region?: string;
    budget?: number;
    limit?: number;
  } = {},
  signal?: AbortSignal,
): Promise<InspectionRankingsResponse> {
  const canonicalStrategy = normalizeInspectionStrategy(params.strategy);
  // Backend expects budget_fraction in (0, 0.10] and limit in [1, 1000]
  const resolvedLimit =
    params.limit ?? (typeof params.budget === "number" ? Math.min(Math.max(params.budget, 1), 1000) : undefined);
  const queryParams = {
    strategy: canonicalStrategy,
    allocation: params.allocation,
    budget_fraction: params.budget_fraction,
    reliability: params.reliability,
    region: params.region,
    limit: resolvedLimit,
  };
  const qs = buildQuery(queryParams);
  const raw = await fetchJson<InspectionRankingsResponse | Record<string, unknown>>(
    `/api/v1/inspection/rankings${qs}`,
    signal,
  );
  const typed = raw as InspectionRankingsResponse & {
    rankings?: InspectionRankingRecord[];
    items?: InspectionRankingRecord[];
  };
  const candidateItems = Array.isArray(typed.rankings)
    ? typed.rankings
    : Array.isArray(typed.items)
      ? typed.items
      : [];
  const normalizedItems: InspectionRankingRecord[] = candidateItems.map((item) => ({
    ...item,
    priority_score:
      item.priority_score ??
      item.score ??
      item.evsi_spatial_weighted ??
      item.evsi_unweighted,
  }));
  return {
    ...typed,
    strategy: typed.strategy ?? canonicalStrategy,
    region: typed.region ?? params.region,
    budget: typed.budget ?? typed.requested_budget ?? params.budget,
    items: normalizedItems,
    rankings: normalizedItems,
    total: typed.total ?? typed.selected_total ?? normalizedItems.length,
  };
}

function normalizeSimulationResponse(
  raw: SimulationArchiveResponse | SimulationSummaryRecord[],
  datasetName: string,
): SimulationArchiveResponse {
  if (Array.isArray(raw)) {
    return { dataset: datasetName, count: raw.length, items: raw, results: raw };
  }
  const rows = Array.isArray(raw.results)
    ? raw.results
    : Array.isArray(raw.items)
      ? raw.items
      : [];
  const normalizedRows: SimulationSummaryRecord[] = rows.map((row) => ({
    ...row,
    mean_score:
      typeof row.mean_score === "number"
        ? row.mean_score
        : typeof row.mean_relative_reduction === "number"
          ? row.mean_relative_reduction
          : row.mean_loss,
  }));
  return {
    ...raw,
    dataset: raw.dataset ?? datasetName,
    count: raw.count ?? normalizedRows.length,
    items: normalizedRows,
    results: normalizedRows,
    summary: raw.summary,
  };
}

function splitParamsAndSignal<T extends Record<string, string | number | boolean | undefined | null>>(
  paramsOrSignal: T | AbortSignal | undefined,
  maybeSignal: AbortSignal | undefined,
): { params: Partial<T>; signal: AbortSignal | undefined } {
  if (typeof AbortSignal !== "undefined" && paramsOrSignal instanceof AbortSignal) {
    return { params: {}, signal: paramsOrSignal };
  }
  return {
    params: (paramsOrSignal ?? {}) as Partial<T>,
    signal: maybeSignal,
  };
}

export async function fetchSimulationsOverall(
  paramsOrSignal?:
    | {
        infectious_duration?: number;
        containment_success_probability?: number;
        strategy?: string;
        allocation?: string;
        budget_fraction?: number;
      }
    | AbortSignal,
  maybeSignal?: AbortSignal,
): Promise<SimulationArchiveResponse> {
  const { params, signal } = splitParamsAndSignal(paramsOrSignal, maybeSignal);
  const qs = buildQuery(params);
  const raw = await fetchJson<SimulationArchiveResponse | SimulationSummaryRecord[]>(
    `/api/v1/simulations/overall${qs}`,
    signal,
  );
  return normalizeSimulationResponse(raw, "overall");
}

export async function fetchSimulationsBestPolicy(
  paramsOrSignal?:
    | {
        infectious_duration?: number;
        containment_success_probability?: number;
        allocation?: string;
        budget_fraction?: number;
      }
    | AbortSignal,
  maybeSignal?: AbortSignal,
): Promise<SimulationArchiveResponse> {
  const { params, signal } = splitParamsAndSignal(paramsOrSignal, maybeSignal);
  const qs = buildQuery(params);
  const raw = await fetchJson<SimulationArchiveResponse | SimulationSummaryRecord[]>(
    `/api/v1/simulations/best-policy${qs}`,
    signal,
  );
  return normalizeSimulationResponse(raw, "best-policy");
}

export async function fetchSimulationsScenarios(
  params: {
    infectious_duration?: number;
    containment_success_probability?: number;
    strategy?: string;
    allocation?: string;
    budget_fraction?: number;
    scenario?: string;
    region?: string;
  } = {},
  signal?: AbortSignal,
): Promise<SimulationArchiveResponse> {
  const qs = buildQuery({
    infectious_duration: params.infectious_duration,
    containment_success_probability: params.containment_success_probability,
    strategy: params.strategy ?? normalizeInspectionStrategy(params.scenario),
    allocation: params.allocation,
    budget_fraction: params.budget_fraction,
  });
  const raw = await fetchJson<SimulationArchiveResponse | SimulationSummaryRecord[]>(
    `/api/v1/simulations/scenarios${qs}`,
    signal,
  );
  return normalizeSimulationResponse(raw, "scenarios");
}

export async function fetchStatisticalComparisons(
  paramsOrSignal?:
    | {
        infectious_duration?: number;
        metric?: string;
        containment_success_probability?: number;
        allocation?: string;
        budget_fraction?: number;
      }
    | AbortSignal,
  maybeSignal?: AbortSignal,
): Promise<StatisticalComparisonsResponse> {
  const { params, signal } = splitParamsAndSignal(paramsOrSignal, maybeSignal);
  const qs = buildQuery(params);
  const raw = await fetchJson<StatisticalComparisonsResponse | StatisticalComparisonRecord[]>(
    `/api/v1/statistics/comparisons${qs}`,
    signal,
  );
  if (Array.isArray(raw)) {
    return { count: raw.length, items: raw, results: raw, total: raw.length };
  }
  const typed = raw as StatisticalComparisonsResponse & {
    comparisons?: StatisticalComparisonRecord[];
  };
  const candidate = Array.isArray(typed.results)
    ? typed.results
    : Array.isArray(typed.items)
      ? typed.items
      : Array.isArray(typed.comparisons)
        ? typed.comparisons
        : [];
  return {
    ...typed,
    count: typed.count ?? candidate.length,
    items: candidate,
    results: candidate,
    total: typed.total ?? typed.count ?? candidate.length,
  };
}

// --- Observatory Extensions (src/api/observatory_routes.py) ---

export async function fetchBuildingsViewport(
  params: {
    region?: string;
    min_lon?: number;
    max_lon?: number;
    min_lat?: number;
    max_lat?: number;
    limit?: number;
  } = {},
  signal?: AbortSignal,
): Promise<{ total: number; returned: number; buildings: BuildingRecord[] }> {
  const qs = buildQuery(params);
  const raw = await fetchJson<{
    total: number;
    returned: number;
    buildings: BuildingRecord[];
  }>(`/api/v1/buildings/viewport${qs}`, signal);
  return {
    ...raw,
    buildings: Array.isArray(raw.buildings)
      ? raw.buildings.map(normalizeBuildingRecord)
      : [],
  };
}

export async function fetchGraphSummary(
  signal?: AbortSignal,
): Promise<GraphSummaryResponse> {
  return fetchJson<GraphSummaryResponse>("/api/v1/graph/summary", signal);
}

export async function fetchBuildingNeighbors(
  buildingId: string | number,
  params: { hops?: number; limit?: number } = {},
  signal?: AbortSignal,
): Promise<GraphNeighborsResponse> {
  const qs = buildQuery(params);
  return fetchJson<GraphNeighborsResponse>(
    `/api/v1/graph/building/${encodeURIComponent(String(buildingId))}/neighbors${qs}`,
    signal,
  );
}

export async function fetchGraphEdges(
  params: {
    region: string;
    min_lon?: number;
    max_lon?: number;
    min_lat?: number;
    max_lat?: number;
    limit?: number;
  },
  signal?: AbortSignal,
): Promise<{
  region: string;
  count: number;
  truncated?: boolean;
  edges: Array<{
    source: string;
    target: string;
    distance_m: number;
    coordinates: [[number, number], [number, number]];
  }>;
}> {
  const qs = buildQuery(params);
  return fetchJson(`/api/v1/graph/edges${qs}`, signal);
}

export async function fetchModelRegistry(
  signal?: AbortSignal,
): Promise<ModelRegistryResponse> {
  return fetchJson<ModelRegistryResponse>("/api/v1/models/registry", signal);
}

export async function predictWithModel(
  payload: PredictRequestPayload,
  signal?: AbortSignal,
): Promise<PredictResponse> {
  return postJson<PredictResponse>("/api/v1/models/predict", payload, signal, 60_000);
}

export async function explainBuildingPrediction(
  payload: { building_id: string; fold?: number; region?: string },
  signal?: AbortSignal,
): Promise<BuildingExplanationResponse> {
  return postJson<BuildingExplanationResponse>(
    "/api/v1/models/explain",
    payload,
    signal,
    60_000,
  );
}

export async function compareInspectionStrategies(
  payload: {
    strategies: string[];
    allocation: "global" | "region_stratified";
    budget_fraction: number;
    reliability: 60 | 75 | 90;
    region?: string;
  },
  signal?: AbortSignal,
): Promise<StrategyComparisonResponse> {
  return postJson<StrategyComparisonResponse>(
    "/api/v1/inspection/compare",
    payload,
    signal,
  );
}

export async function fetchRobustnessExperiments(
  signal?: AbortSignal,
): Promise<RobustnessExperimentsResponse> {
  return fetchJson<RobustnessExperimentsResponse>("/api/v1/experiments/robustness", signal);
}

export async function createSimulationJob(
  payload: SimulationJobPayload,
  signal?: AbortSignal,
): Promise<SimulationJobRecord> {
  return postJson<SimulationJobRecord>("/api/v1/jobs/simulations", payload, signal);
}

export async function fetchSimulationJobs(
  signal?: AbortSignal,
): Promise<{ jobs: SimulationJobRecord[] }> {
  return fetchJson<{ jobs: SimulationJobRecord[] }>("/api/v1/jobs", signal);
}

export async function fetchSimulationJob(
  jobId: string,
  signal?: AbortSignal,
): Promise<SimulationJobRecord> {
  return fetchJson<SimulationJobRecord>(
    `/api/v1/jobs/${encodeURIComponent(jobId)}`,
    signal,
  );
}

export async function cancelSimulationJob(
  jobId: string,
  signal?: AbortSignal,
): Promise<SimulationJobRecord> {
  return postJson<SimulationJobRecord>(
    `/api/v1/jobs/${encodeURIComponent(jobId)}/cancel`,
    {},
    signal,
  );
}

export async function fetchEvidenceSummary(
  signal?: AbortSignal,
): Promise<EvidenceSummaryResponse> {
  return fetchJson<EvidenceSummaryResponse>("/api/v1/evidence/summary", signal);
}

export async function fetchDatasetsSummary(
  signal?: AbortSignal,
): Promise<DatasetsSummaryResponse> {
  return fetchJson<DatasetsSummaryResponse>("/api/v1/datasets/summary", signal);
}

export async function inspectUploadedDataset(
  payload: { filename: string; format: "csv" | "geojson"; content: string },
  signal?: AbortSignal,
): Promise<DatasetInspectResponse> {
  return postJson<DatasetInspectResponse>(
    "/api/v1/datasets/inspect-upload",
    payload,
    signal,
  );
}

export function isApiHealthy(health: HealthResponse | null): boolean {
  if (!health) return false;
  return health.status === "healthy";
}

export function formatRegionName(region: string): string {
  const normalized = region.trim().toLowerCase();
  if (!normalized) return "Unknown";
  return normalized.charAt(0).toUpperCase() + normalized.slice(1);
}

export function formatCount(value: number | null | undefined): string {
  if (typeof value !== "number" || !Number.isFinite(value)) return "—";
  return new Intl.NumberFormat("en-US").format(value);
}

export function formatPercent(
  value: number | null | undefined,
  decimals = 1,
): string {
  if (typeof value !== "number" || !Number.isFinite(value)) return "—";
  return `${(value * 100).toFixed(decimals)}%`;
}

export function formatDecimal(
  value: number | null | undefined,
  decimals = 3,
): string {
  if (typeof value !== "number" || !Number.isFinite(value)) return "—";
  return value.toFixed(decimals);
}
