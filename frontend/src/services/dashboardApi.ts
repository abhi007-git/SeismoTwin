import type {
  DashboardData,
  HealthResponse,
  OverviewResponse,
  RegionsResponse,
} from "../types/dashboard";

export const API_BASE =
  import.meta.env?.VITE_API_BASE_URL || "";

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

async function fetchJson<T>(path: string, signal?: AbortSignal): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    method: "GET",
    headers: { Accept: "application/json" },
    signal,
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
