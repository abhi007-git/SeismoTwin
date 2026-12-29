import { useCallback, useState } from "react";
import {
  Download,
  FileCheck2,
  RefreshCw,
  ShieldAlert,
  SlidersHorizontal,
} from "lucide-react";
import { API_BASE, probeApiEndpoint } from "../services/dashboardApi";
import { VERIFIED_REGIONS } from "../config/regions";
import type { DashboardData, EndpointProbeResult } from "../types/dashboard";
import { exportJsonFile } from "../utils/exports";

const PROBE_ENDPOINTS: { endpoint: string; label: string }[] = [
  { endpoint: "/api/v1/health", label: "Backend Health" },
  { endpoint: "/api/v1/overview", label: "Overview Telemetry" },
  { endpoint: "/api/v1/regions", label: "Regional Roster" },
  { endpoint: "/api/v1/buildings?limit=1", label: "Building Records" },
  { endpoint: "/api/v1/inspection/rankings?strategy=highest_uncertainty&budget_fraction=0.05&limit=5", label: "Inspection Rankings" },
  { endpoint: "/api/v1/simulations/overall", label: "Simulation Archive" },
  { endpoint: "/api/v1/statistics/comparisons", label: "Statistical Comparisons" },
  { endpoint: "/api/v1/graph/summary", label: "50m Spatial Graph Summary" },
  { endpoint: "/api/v1/models/registry", label: "Model Registry (MLP/GCN)" },
  { endpoint: "/api/v1/evidence/summary", label: "Research Evidence Summary" },
  { endpoint: "/api/v1/datasets/summary", label: "Dataset Registry" },
];

interface ValidationResult {
  kind: "csv" | "geojson" | "json" | "unknown";
  valid: boolean;
  summary: string;
  details: string[];
}

function validateUploadedText(text: string): ValidationResult {
  const trimmed = text.trim();
  if (!trimmed) {
    return { kind: "unknown", valid: false, summary: "Input is empty.", details: [] };
  }

  // Try JSON / GeoJSON first
  if (trimmed.startsWith("{") || trimmed.startsWith("[")) {
    try {
      const parsed: unknown = JSON.parse(trimmed);
      if (
        parsed &&
        typeof parsed === "object" &&
        !Array.isArray(parsed) &&
        (parsed as { type?: unknown }).type === "FeatureCollection"
      ) {
        const fc = parsed as { features?: unknown };
        const features = Array.isArray(fc.features) ? fc.features : [];
        const withGeom = features.filter(
          (f) => f && typeof f === "object" && "geometry" in f && Boolean((f as { geometry?: unknown }).geometry),
        ).length;
        return {
          kind: "geojson",
          valid: features.length > 0 && withGeom === features.length,
          summary: `GeoJSON FeatureCollection with ${features.length} feature(s).`,
          details: [
            `Features with geometry: ${withGeom} / ${features.length}`,
            "Note: Client-side validation only. Server-side uploads require a writable FastAPI endpoint.",
          ],
        };
      }
      return {
        kind: "json",
        valid: true,
        summary: Array.isArray(parsed)
          ? `Valid JSON array with ${parsed.length} item(s).`
          : `Valid JSON object with ${Object.keys(parsed as object).length} top-level key(s).`,
        details: ["Syntax verified locally in browser."],
      };
    } catch (err) {
      return {
        kind: "json",
        valid: false,
        summary: "Malformed JSON / GeoJSON.",
        details: [err instanceof Error ? err.message : "Parse error"],
      };
    }
  }

  // Fallback CSV check
  const lines = trimmed.split(/\r?\n/).filter((l) => l.trim().length > 0);
  if (lines.length >= 2) {
    const headers = lines[0].split(",").map((h) => h.trim());
    const expectedKeys = ["building_id", "region", "damage_lev", "damage_class"];
    const foundKeys = expectedKeys.filter((k) => headers.includes(k));
    return {
      kind: "csv",
      valid: headers.length > 1,
      summary: `CSV with ${headers.length} column(s) and ${lines.length - 1} data row(s).`,
      details: [
        `Columns: ${headers.slice(0, 10).join(", ")}${headers.length > 10 ? "…" : ""}`,
        foundKeys.length > 0
          ? `Matched SeismoTwin keys: ${foundKeys.join(", ")}`
          : "No standard SeismoTwin keys (building_id, region, damage_lev) detected.",
      ],
    };
  }

  return {
    kind: "unknown",
    valid: false,
    summary: "Unrecognized format. Provide CSV, JSON, or GeoJSON.",
    details: [],
  };
}

export interface ControlCentreProps {
  data: DashboardData | null;
  apiOnline: boolean;
  apiStatusCode?: number | null;
  onRefresh: () => void;
}

export function ControlCentre({
  data,
  apiOnline,
  apiStatusCode = null,
  onRefresh,
}: ControlCentreProps) {
  const [probes, setProbes] = useState<EndpointProbeResult[]>([]);
  const [probing, setProbing] = useState(false);

  const [sampleText, setSampleText] = useState("");
  const [validation, setValidation] = useState<ValidationResult | null>(null);

  const handleRunProbes = useCallback(async () => {
    setProbing(true);
    const results: EndpointProbeResult[] = [];
    for (const item of PROBE_ENDPOINTS) {
      results.push(await probeApiEndpoint(item.endpoint, item.label));
    }
    setProbes(results);
    setProbing(false);
  }, []);

  const handleFilePick = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const MAX_CLIENT_FILE_BYTES = 5 * 1024 * 1024;
    if (file.size > MAX_CLIENT_FILE_BYTES) {
      setValidation({
        kind: "unknown",
        valid: false,
        summary: `File exceeds the 5 MB client-side preview limit (${(file.size / (1024 * 1024)).toFixed(1)} MB).`,
        details: ["Validate larger datasets directly on the Python backend before ingestion."],
      });
      return;
    }
    const text = await file.text();
    const slice = text.slice(0, 120_000);
    setSampleText(slice);
    setValidation(validateUploadedText(slice));
  };

  return (
    <div className="st-module">
      <header className="st-module-header">
        <div>
          <div className="st-meta-line">
            <span>WORKSPACE 09</span>
            <span className="st-meta-sep">·</span>
            <span>DIAGNOSTICS &amp; VALIDATION</span>
            <span className="st-meta-sep">·</span>
            <span>GET-ONLY PROXY</span>
          </div>
          <h1 className="st-module-title">Research Control Centre</h1>
          <p className="st-module-desc">
            Inspect live API proxy diagnostics, run client-side CSV/GeoJSON
            schema validation, and export loaded telemetry snapshots. Server
            writes, model retraining, and file ingestion remain safely blocked
            behind the read-only proxy until connected to an authorized FastAPI
            backend.
          </p>
        </div>

        <div className="st-module-actions">
          <span className={`st-inline-status ${apiOnline ? "is-online" : "is-warn"}`}>
            {apiOnline
              ? "● Proxy Connected"
              : apiStatusCode === 503
                ? "▲ 503 Backend Unconfigured"
                : "▲ Backend Offline"}
          </span>
          <button type="button" className="st-btn-ghost" onClick={onRefresh}>
            <RefreshCw size={14} aria-hidden="true" />
            <span>Refresh App</span>
          </button>
          <button
            type="button"
            className="st-btn-primary"
            disabled={probing}
            onClick={() => void handleRunProbes()}
          >
            <SlidersHorizontal size={14} aria-hidden="true" />
            <span>{probing ? "Probing…" : "Probe All Endpoints"}</span>
          </button>
        </div>
      </header>

      <div className="st-disclaimer">
        <ShieldAlert size={16} aria-hidden="true" />
        <span>
          <strong>Allowlisted proxy security boundary:</strong> <code>server.ts</code>{" "}
          forwards <code>GET /api/v1/*</code> and only the 4 explicitly allowlisted{" "}
          <code>POST</code> endpoints (<code>/models/predict</code>,{" "}
          <code>/jobs/simulations</code>, <code>/jobs/&#123;id&#125;/cancel</code>,{" "}
          <code>/datasets/inspect-upload</code>) to <code>FASTAPI_BACKEND_URL</code>.
          All other mutating requests return HTTP 405.
        </span>
      </div>

      <div className="st-card">
        <div className="st-card-head">
          <div>
            <h2 className="st-card-title">API Endpoint Diagnostics</h2>
            <p className="st-card-sub">
              Origin target: <code>{API_BASE || "same-origin /api/v1 (via Express proxy)"}</code>
            </p>
          </div>
          <button
            type="button"
            className="st-btn-ghost"
            disabled={probes.length === 0}
            onClick={() => exportJsonFile("seismotwin_endpoint_probes.json", probes)}
          >
            <Download size={14} aria-hidden="true" />
            <span>Export JSON</span>
          </button>
        </div>

        <div className="st-table-wrap">
          <table className="st-table">
            <thead>
              <tr>
                <th>Label</th>
                <th>Endpoint</th>
                <th>HTTP Status</th>
                <th>Latency</th>
                <th>Response Detail</th>
              </tr>
            </thead>
            <tbody>
              {probes.length > 0 ? (
                probes.map((p) => (
                  <tr key={p.endpoint}>
                    <td><strong>{p.label}</strong></td>
                    <td><code>{p.endpoint}</code></td>
                    <td>
                      <span className={`st-inline-status ${p.ok ? "is-online" : "is-warn"}`}>
                        {p.status ?? "ERR"}
                      </span>
                    </td>
                    <td>{p.latencyMs} ms</td>
                    <td style={{ maxWidth: 360 }}>{p.detail}</td>
                  </tr>
                ))
              ) : (
                <tr>
                  <td colSpan={5} style={{ color: "var(--st-text-muted)", textAlign: "center", padding: 20 }}>
                    Click &ldquo;Probe All Endpoints&rdquo; to execute real GET checks against the server proxy.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      <div className="st-grid-2">
        <div className="st-card">
          <div className="st-card-head">
            <div>
              <h2 className="st-card-title">Client-Side Schema Validator</h2>
              <p className="st-card-sub">
                Validate CSV, JSON, or GeoJSON locally before backend ingestion
              </p>
            </div>
            <FileCheck2 size={16} aria-hidden="true" />
          </div>

          <input
            type="file"
            accept=".csv,.json,.geojson,text/csv,application/json"
            onChange={(e) => void handleFilePick(e)}
            aria-label="Choose CSV or GeoJSON file to validate locally"
            style={{ fontSize: "0.8rem", color: "var(--st-text-secondary)" }}
          />

          <textarea
            className="st-textarea"
            value={sampleText}
            onChange={(e) => setSampleText(e.target.value)}
            placeholder="Paste CSV or GeoJSON snippet here to validate structure locally…"
            aria-label="CSV or GeoJSON content"
          />

          <div style={{ display: "flex", gap: 8 }}>
            <button
              type="button"
              className="st-btn-primary"
              onClick={() => setValidation(validateUploadedText(sampleText))}
            >
              Validate Locally
            </button>
            <button
              type="button"
              className="st-btn-ghost"
              onClick={() => {
                setSampleText("");
                setValidation(null);
              }}
            >
              Clear
            </button>
          </div>

          {validation && (
            <div className="st-card-subtle">
              <strong style={{ color: validation.valid ? "var(--st-accent-teal)" : "var(--st-accent-amber)", fontSize: "0.84rem" }}>
                {validation.valid ? "✓ Valid" : "▲ Needs Review"} · {validation.summary}
              </strong>
              {validation.details.map((d, idx) => (
                <small key={idx} style={{ color: "var(--st-text-secondary)", fontSize: "0.78rem" }}>
                  {d}
                </small>
              ))}
            </div>
          )}
        </div>

        <div className="st-card">
          <h2 className="st-card-title">Snapshot &amp; Registry Exports</h2>
          <p className="st-card-sub">
            Export loaded backend telemetry or the verified EPSG:4326 reference registry.
          </p>

          <div style={{ display: "flex", flexDirection: "column", gap: 10, paddingTop: 4 }}>
            <button
              type="button"
              className="st-btn-ghost"
              style={{ justifyContent: "space-between" }}
              onClick={() =>
                exportJsonFile("seismotwin_reference_regions.json", {
                  source: "frontend/src/config/regions.ts",
                  crs: "EPSG:4326",
                  regions: Object.values(VERIFIED_REGIONS),
                })
              }
            >
              <span>Reference Region Registry (JSON)</span>
              <Download size={14} aria-hidden="true" />
            </button>

            <button
              type="button"
              className="st-btn-ghost"
              style={{ justifyContent: "space-between" }}
              disabled={!data}
              onClick={() => exportJsonFile("seismotwin_live_snapshot.json", data)}
            >
              <span>Live API Telemetry Snapshot (JSON)</span>
              <Download size={14} aria-hidden="true" />
            </button>
          </div>

          <hr className="st-divider" />

          <div className="st-kv-grid">
            <div className="st-kv-item">
              <span>Backend Proxy</span>
              <strong>GET-Only</strong>
            </div>
            <div className="st-kv-item">
              <span>Env Variable</span>
              <strong>FASTAPI_BACKEND_URL</strong>
            </div>
            <div className="st-kv-item">
              <span>Container Backend</span>
              <strong>External Service</strong>
            </div>
            <div className="st-kv-item">
              <span>Live Snapshot Loaded</span>
              <strong>{data ? "Yes" : "No"}</strong>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

export default ControlCentre;
