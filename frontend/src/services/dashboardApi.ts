import type {
  BuildingRecord,
  BuildingsResponse,
  DashboardData,
  HealthResponse,
  InspectionRankingsResponse,
  OverviewResponse,
  RegionGeoJsonCollection,
  RegionsResponse,
  SimulationArchiveResponse,
  StatisticalComparisonsResponse,
} from "../types/dashboard";

export const DEFAULT_REQUEST_TIMEOUT_MS = 15_000;
export const GEOJSON_REQUEST_TIMEOUT_MS = 30_000;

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
    const cleanPath = parsed.pathname === "/" ? "" : parsed.pathname.replace(/\/+$/, "");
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
  const raw = await fetchJson<BuildingsResponse | BuildingRecord[]>(
    `/api/v1/buildings${qs}`,
    signal,
  );
  if (Array.isArray(raw)) {
    return { items: raw, total: raw.length };
  }
  return {
    ...raw,
    items: Array.isArray(raw.items) ? raw.items : [],
  };
}

export async function fetchBuildingDetail(
  buildingId: string | number,
  signal?: AbortSignal,
): Promise<BuildingRecord> {
  return fetchJson<BuildingRecord>(
    `/api/v1/buildings/${encodeURIComponent(String(buildingId))}`,
    signal,
  );
}

export async function fetchInspectionRankings(
  params: {
    strategy?: string;
    region?: string;
    budget?: number;
  } = {},
  signal?: AbortSignal,
): Promise<InspectionRankingsResponse> {
  const qs = buildQuery(params);
  const raw = await fetchJson<InspectionRankingsResponse | Record<string, unknown>>(
    `/api/v1/inspection/rankings${qs}`,
    signal,
  );
  const candidateItems =
    (raw as { items?: unknown; rankings?: unknown }).items ??
    (raw as { rankings?: unknown }).rankings;
  return {
    strategy: (raw as InspectionRankingsResponse).strategy ?? params.strategy,
    region: (raw as InspectionRankingsResponse).region ?? params.region,
    budget: (raw as InspectionRankingsResponse).budget ?? params.budget,
    items: Array.isArray(candidateItems) ? candidateItems : [],
    total: (raw as InspectionRankingsResponse).total,
  };
}

export async function fetchSimulationsOverall(
  signal?: AbortSignal,
): Promise<SimulationArchiveResponse> {
  const raw = await fetchJson<SimulationArchiveResponse | Record<string, unknown>[]>(
    "/api/v1/simulations/overall",
    signal,
  );
  if (Array.isArray(raw)) return { dataset: "overall", items: raw };
  return {
    dataset: raw.dataset ?? "overall",
    items: Array.isArray(raw.items) ? raw.items : [],
    summary: raw.summary,
  };
}

export async function fetchSimulationsBestPolicy(
  signal?: AbortSignal,
): Promise<SimulationArchiveResponse> {
  const raw = await fetchJson<SimulationArchiveResponse | Record<string, unknown>[]>(
    "/api/v1/simulations/best-policy",
    signal,
  );
  if (Array.isArray(raw)) return { dataset: "best-policy", items: raw };
  return {
    dataset: raw.dataset ?? "best-policy",
    items: Array.isArray(raw.items) ? raw.items : [],
    summary: raw.summary,
  };
}

export async function fetchSimulationsScenarios(
  params: { scenario?: string; region?: string } = {},
  signal?: AbortSignal,
): Promise<SimulationArchiveResponse> {
  const qs = buildQuery(params);
  const raw = await fetchJson<SimulationArchiveResponse | Record<string, unknown>[]>(
    `/api/v1/simulations/scenarios${qs}`,
    signal,
  );
  if (Array.isArray(raw)) return { dataset: "scenarios", items: raw };
  return {
    dataset: raw.dataset ?? "scenarios",
    items: Array.isArray(raw.items) ? raw.items : [],
    summary: raw.summary,
  };
}

export async function fetchStatisticalComparisons(
  signal?: AbortSignal,
): Promise<StatisticalComparisonsResponse> {
  const raw = await fetchJson<StatisticalComparisonsResponse | Record<string, unknown>[]>(
    "/api/v1/statistics/comparisons",
    signal,
  );
  if (Array.isArray(raw)) return { items: raw, total: raw.length };
  const candidate =
    (raw as { items?: unknown; comparisons?: unknown }).items ??
    (raw as { comparisons?: unknown }).comparisons;
  return {
    items: Array.isArray(candidate) ? candidate : [],
    total: (raw as StatisticalComparisonsResponse).total,
  };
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
