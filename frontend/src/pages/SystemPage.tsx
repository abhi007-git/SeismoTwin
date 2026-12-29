import { useCallback, useEffect, useRef, useState } from "react";
import { Download, FileCheck2, RefreshCw, ShieldCheck } from "lucide-react";
import {
  API_BASE,
  DashboardApiError,
  fetchDatasetsSummary,
  inspectUploadedDataset,
  probeApiEndpoint,
} from "../services/dashboardApi";
import type {
  DatasetInspectResponse,
  DatasetsSummaryResponse,
  EndpointProbeResult,
} from "../types/dashboard";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { PageHeader } from "../components/ui/PageHeader";
import { StatusPill } from "../components/ui/StatusPill";
import { exportJsonFile } from "../utils/exports";

const PROBES = [
  { endpoint: "/api/v1/health", label: "Backend health" },
  { endpoint: "/api/v1/overview", label: "Overview telemetry" },
  { endpoint: "/api/v1/regions", label: "Regions roster" },
  { endpoint: "/api/v1/buildings?limit=1", label: "Buildings list" },
  { endpoint: "/api/v1/inspection/rankings?strategy=highest_uncertainty&budget_fraction=0.05&limit=5", label: "Inspection rankings" },
  { endpoint: "/api/v1/simulations/overall", label: "Simulation archive" },
  { endpoint: "/api/v1/statistics/comparisons", label: "Statistical comparisons" },
  { endpoint: "/api/v1/graph/summary", label: "50m spatial graph summary" },
  { endpoint: "/api/v1/models/registry", label: "Model registry" },
  { endpoint: "/api/v1/evidence/summary", label: "Evidence summary" },
  { endpoint: "/api/v1/datasets/summary", label: "Dataset registry" },
];

export function SystemPage() {
  const [probes, setProbes] = useState<EndpointProbeResult[]>([]);
  const [probing, setProbing] = useState(false);
  const [datasets, setDatasets] = useState<DatasetsSummaryResponse | null>(null);

  const [filename, setFilename] = useState("sample.csv");
  const [format, setFormat] = useState<"csv" | "geojson">("csv");
  const [content, setContent] = useState("");
  const [audit, setAudit] = useState<DatasetInspectResponse | null>(null);
  const [auditLoading, setAuditLoading] = useState(false);
  const [auditErr, setAuditErr] = useState<{ code: number | null; message: string } | null>(null);

  const runProbes = useCallback(async () => {
    setProbing(true);
    const out: EndpointProbeResult[] = [];
    for (const p of PROBES) {
      out.push(await probeApiEndpoint(p.endpoint, p.label));
    }
    setProbes(out);
    try {
      setDatasets(await fetchDatasetsSummary());
    } catch {
      // Ignore if backend offline
    }
    setProbing(false);
  }, []);

  const autoInitRef = useRef(false);
  useEffect(() => {
    if (autoInitRef.current) return;
    autoInitRef.current = true;
    void runProbes();
  }, [runProbes]);

  const handleAuditUpload = useCallback(async () => {
    if (!content.trim()) return;
    setAuditLoading(true);
    setAuditErr(null);
    setAudit(null);
    try {
      setAudit(await inspectUploadedDataset({ filename, format, content }));
    } catch (e) {
      if (e instanceof DashboardApiError) setAuditErr({ code: e.status, message: e.detail });
      else setAuditErr({ code: null, message: e instanceof Error ? e.message : "Inspection failed." });
    } finally {
      setAuditLoading(false);
    }
  }, [filename, format, content]);

  const handlePickFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0];
    if (!f) return;
    if (f.size > 5 * 1024 * 1024) {
      setAuditErr({ code: 413, message: "File exceeds 5 MB browser preview limit." });
      return;
    }
    setFilename(f.name);
    setFormat(f.name.toLowerCase().endsWith(".json") || f.name.toLowerCase().endsWith(".geojson") ? "geojson" : "csv");
    setContent((await f.text()).slice(0, 500_000));
  };

  return (
    <div className="sx-stack">
      <PageHeader
        breadcrumb="Utility / System & Diagnostics"
        title="System & diagnostics"
        description="Secondary engineering utility to probe live API endpoints, inspect loaded research datasets, and validate CSV/GeoJSON schemas in memory without modifying repository files."
        actions={
          <button type="button" className="sx-btn sx-btn-primary" disabled={probing} onClick={() => void runProbes()}>
            <RefreshCw size={14} className={probing ? "spin" : ""} />
            <span>{probing ? "Probing…" : "Probe all endpoints"}</span>
          </button>
        }
      />

      <div className="sx-notice">
        <ShieldCheck size={16} />
        <span>
          <strong>Proxy boundary:</strong> Active API target is{" "}
          <code>{API_BASE || "same-origin /api/v1 (via server.ts)"}</code>.{" "}
          <code>server.ts</code> allows GET requests and only 4 explicitly allowlisted POST routes (<code>/models/predict</code>, <code>/jobs/simulations</code>, <code>/jobs/&#123;id&#125;/cancel</code>, <code>/datasets/inspect-upload</code>).
        </span>
      </div>

      <section className="sx-card sx-stack" style={{ gap: 14 }}>
        <div className="sx-card-head" style={{ marginBottom: 0 }}>
          <h2 className="sx-card-title">API endpoint health probes</h2>
          <button type="button" className="sx-btn" disabled={probes.length === 0} onClick={() => exportJsonFile("seismotwin_probes.json", probes)}>
            <Download size={14} />
            <span>Export JSON</span>
          </button>
        </div>
        <div className="sx-table-wrap">
          <table className="sx-table">
            <thead>
              <tr><th>Check</th><th>Endpoint</th><th>Status</th><th>Latency</th><th>Detail</th></tr>
            </thead>
            <tbody>
              {probes.length > 0 ? (
                probes.map((p) => (
                  <tr key={p.endpoint}>
                    <td><strong>{p.label}</strong></td>
                    <td style={{ maxWidth: 280 }}><code style={{ overflowWrap: "anywhere", wordBreak: "break-word" }}>{p.endpoint}</code></td>
                    <td style={{ whiteSpace: "nowrap" }}><StatusPill tone={p.ok ? "ok" : "warn"} label={String(p.status ?? "ERR")} /></td>
                    <td className="sx-mono" style={{ whiteSpace: "nowrap" }}>{p.latencyMs} ms</td>
                    <td style={{ whiteSpace: "nowrap" }}>{p.detail}</td>
                  </tr>
                ))
              ) : (
                <tr>
                  <td colSpan={5} style={{ textAlign: "center", color: "var(--st-text-muted)", padding: 20 }}>
                    Click Probe all endpoints to run live health checks.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>

      {datasets && (
        <section className="sx-card sx-stack" style={{ gap: 12 }}>
          <h2 className="sx-card-title">Backend dataset registry</h2>
          <div className="sx-table-wrap">
            <table className="sx-table">
              <thead>
                <tr><th>Dataset</th><th>Format</th><th>Rows</th><th>Status</th></tr>
              </thead>
              <tbody>
                {datasets.datasets.map((d) => (
                  <tr key={d.id}>
                    <td><strong>{d.name}</strong></td>
                    <td>{d.format}</td>
                    <td className="sx-mono">{d.rows.toLocaleString()}</td>
                    <td><StatusPill tone={d.status === "loaded" || d.status === "available" ? "ok" : "warn"} label={d.status} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      <section className="sx-card sx-stack" style={{ gap: 14 }}>
        <div>
          <h2 className="sx-card-title">In-memory CSV / GeoJSON schema audit</h2>
          <p className="sx-card-desc">Uploads are validated in memory via <code>POST /api/v1/datasets/inspect-upload</code>; repository research files are never modified.</p>
        </div>
        <div className="sx-filter-bar" style={{ padding: 0, border: "none", background: "transparent" }}>
          <label className="sx-field">
            Format
            <select className="sx-select" value={format} onChange={(e) => setFormat(e.target.value as "csv" | "geojson")}>
              <option value="csv">CSV</option>
              <option value="geojson">GeoJSON</option>
            </select>
          </label>
          <label className="sx-field">
            Pick local file (≤5 MB)
            <input type="file" accept=".csv,.json,.geojson" onChange={(e) => void handlePickFile(e)} />
          </label>
          <button type="button" className="sx-btn sx-btn-primary" style={{ marginLeft: "auto" }} disabled={auditLoading || !content.trim()} onClick={() => void handleAuditUpload()}>
            <FileCheck2 size={14} />
            <span>{auditLoading ? "Validating…" : "Validate on backend"}</span>
          </button>
        </div>
        <textarea
          className="sx-textarea"
          placeholder="Paste CSV or GeoJSON FeatureCollection content here…"
          value={content}
          onChange={(e) => setContent(e.target.value)}
        />
        {auditErr && <ErrorBanner statusCode={auditErr.code} message={auditErr.message} />}
        {audit && (
          <div className="sx-kv-grid">
            <div className="sx-kv-item"><span>Valid?</span><strong>{audit.valid ? "Yes" : "Issues detected"}</strong></div>
            <div className="sx-kv-item"><span>Rows / features</span><strong>{audit.rows}</strong></div>
            <div className="sx-kv-item"><span>Columns</span><strong>{audit.column_count}</strong></div>
            <div className="sx-kv-item"><span>CRS</span><strong>{audit.crs ?? "Tabular (no CRS)"}</strong></div>
          </div>
        )}
      </section>
    </div>
  );
}
