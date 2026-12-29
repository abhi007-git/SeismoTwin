/**
 * Real-data printable intelligence report generator (Save as PDF via browser print dialog).
 * Every report contains title, timestamp, identifiers, provenance, real tables/metrics,
 * methodology, uncertainty, interpretation, and explicit scientific limitations.
 */

export interface ReportSection {
  heading: string;
  paragraphs?: string[];
  kv?: Array<{ label: string; value: string }>;
  table?: {
    headers: string[];
    rows: Array<Array<string | number>>;
  };
  bars?: Array<{ label: string; value: number; display: string; tone?: "teal" | "amber" | "red" | "slate" }>;
}

export interface IntelligenceReportSpec {
  reportType: string;
  title: string;
  subtitle: string;
  subjectId: string;
  provenance: string;
  methodology: string;
  assumptions: string[];
  limitations: string[];
  sections: ReportSection[];
}

function escapeHtml(raw: unknown): string {
  return String(raw ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function toneColor(tone?: string): string {
  switch (tone) {
    case "teal":
      return "#0f766e";
    case "amber":
      return "#b45309";
    case "red":
      return "#b91c1c";
    default:
      return "#475569";
  }
}

export function buildReportHtml(spec: IntelligenceReportSpec): string {
  const generatedAt = new Date().toISOString().replace("T", " ").slice(0, 19) + " UTC";

  const sectionsHtml = spec.sections
    .map((sec) => {
      const paras = (sec.paragraphs ?? [])
        .map((p) => `<p>${escapeHtml(p)}</p>`)
        .join("");

      const kv = sec.kv && sec.kv.length
        ? `<div class="kv-grid">${sec.kv
            .map((item) => `<div class="kv-item"><span>${escapeHtml(item.label)}</span><strong>${escapeHtml(item.value)}</strong></div>`)
            .join("")}</div>`
        : "";

      let bars = "";
      if (sec.bars && sec.bars.length) {
        const maxAbs = Math.max(...sec.bars.map((b) => Math.abs(b.value)), 0.0001);
        bars = `<div class="bars">${sec.bars
          .map((b) => {
            const pct = Math.min(100, Math.round((Math.abs(b.value) / maxAbs) * 100));
            return `<div class="bar-row">
              <div class="bar-label">${escapeHtml(b.label)}</div>
              <div class="bar-track"><div class="bar-fill" style="width:${pct}%;background:${toneColor(b.tone)}"></div></div>
              <div class="bar-val">${escapeHtml(b.display)}</div>
            </div>`;
          })
          .join("")}</div>`;
      }

      const table = sec.table
        ? `<table><thead><tr>${sec.table.headers
            .map((h) => `<th>${escapeHtml(h)}</th>`)
            .join("")}</tr></thead><tbody>${sec.table.rows
            .map((r) => `<tr>${r.map((cell) => `<td>${escapeHtml(cell)}</td>`).join("")}</tr>`)
            .join("")}</tbody></table>`
        : "";

      return `<section><h2>${escapeHtml(sec.heading)}</h2>${paras}${kv}${bars}${table}</section>`;
    })
    .join("");

  return `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>${escapeHtml(spec.title)} — SeismoTwin</title>
<style>
  @page { size: A4; margin: 16mm 14mm; }
  * { box-sizing: border-box; }
  body { font-family: "Inter", "Segoe UI", system-ui, -apple-system, sans-serif; color: #0f172a; margin: 0; padding: 24px; line-height: 1.5; background: #fff; font-size: 12px; }
  .header { border-bottom: 2px solid #0f766e; padding-bottom: 12px; margin-bottom: 18px; display: flex; justify-content: space-between; align-items: flex-start; gap: 16px; }
  .brand { font-size: 10px; font-weight: 700; letter-spacing: 0.08em; text-transform: uppercase; color: #0f766e; }
  h1 { font-size: 20px; margin: 4px 0; color: #0f172a; letter-spacing: -0.02em; }
  .subtitle { margin: 0; color: #475569; font-size: 12px; }
  .meta { text-align: right; font-size: 10px; color: #475569; white-space: nowrap; }
  .meta strong { color: #0f172a; display: block; font-size: 11px; }
  h2 { font-size: 13px; margin: 18px 0 8px; padding-bottom: 4px; border-bottom: 1px solid #e2e8f0; color: #0f172a; }
  p { margin: 0 0 8px; color: #334155; }
  section { break-inside: avoid; margin-bottom: 10px; }
  .kv-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; margin-bottom: 10px; }
  .kv-item { border: 1px solid #e2e8f0; border-radius: 6px; padding: 8px 10px; background: #f8fafc; }
  .kv-item span { display: block; font-size: 10px; color: #64748b; }
  .kv-item strong { font-size: 13px; color: #0f172a; font-variant-numeric: tabular-nums; }
  table { width: 100%; border-collapse: collapse; margin: 8px 0; font-size: 10.5px; }
  th, td { text-align: left; padding: 6px 8px; border-bottom: 1px solid #e2e8f0; vertical-align: top; }
  th { background: #f1f5f9; font-weight: 600; color: #334155; }
  .bars { display: flex; flex-direction: column; gap: 6px; margin: 8px 0; }
  .bar-row { display: grid; grid-template-columns: 165px 1fr 78px; align-items: center; gap: 8px; font-size: 11px; }
  .bar-track { height: 10px; background: #e2e8f0; border-radius: 99px; overflow: hidden; }
  .bar-fill { height: 100%; border-radius: 99px; }
  .bar-val { text-align: right; font-variant-numeric: tabular-nums; font-family: ui-monospace, monospace; font-size: 10.5px; }
  .callout { background: #f8fafc; border-left: 3px solid #0f766e; padding: 9px 12px; margin: 12px 0; border-radius: 0 6px 6px 0; }
  .callout.warn { border-left-color: #b45309; background: #fffbeb; }
  ul { margin: 4px 0 8px 18px; padding: 0; color: #334155; }
  li { margin-bottom: 3px; }
  .footer { margin-top: 24px; padding-top: 8px; border-top: 1px solid #cbd5e1; font-size: 9.5px; color: #64748b; display: flex; justify-content: space-between; }
  .print-bar { background: #0f172a; color: #fff; padding: 10px 16px; display: flex; justify-content: space-between; align-items: center; margin: -24px -24px 20px; }
  .print-bar button { background: #14b8a6; color: #042f2e; border: none; border-radius: 6px; padding: 6px 14px; font-weight: 600; cursor: pointer; }
  @media print { .print-bar { display: none; } body { padding: 0; } }
</style>
</head>
<body>
  <div class="print-bar">
    <span><strong>SeismoTwin Intelligence Report</strong> — Use Print → Save as PDF to export.</span>
    <button onclick="window.print()">Print / Save PDF</button>
  </div>
  <div class="header">
    <div>
      <div class="brand">SeismoTwin · ${escapeHtml(spec.reportType)}</div>
      <h1>${escapeHtml(spec.title)}</h1>
      <p class="subtitle">${escapeHtml(spec.subtitle)}</p>
    </div>
    <div class="meta">
      <strong>${escapeHtml(spec.subjectId)}</strong>
      Generated ${escapeHtml(generatedAt)}
    </div>
  </div>

  ${sectionsHtml}

  <div class="callout">
    <strong>Provenance &amp; methodology</strong>
    <p style="margin:4px 0 0">${escapeHtml(spec.provenance)}</p>
    <p style="margin:4px 0 0">${escapeHtml(spec.methodology)}</p>
  </div>

  ${spec.assumptions.length ? `<section><h2>Assumptions</h2><ul>${spec.assumptions.map((a) => `<li>${escapeHtml(a)}</li>`).join("")}</ul></section>` : ""}

  <div class="callout warn">
    <strong>Scientific limitations &amp; responsible use</strong>
    <ul style="margin:4px 0 0 18px">${spec.limitations.map((l) => `<li>${escapeHtml(l)}</li>`).join("")}</ul>
  </div>

  <div class="footer">
    <span>SeismoTwin Earthquake Damage &amp; Inspection Research Platform</span>
    <span>Research decision support only — not structural engineering certification</span>
  </div>
</body>
</html>`;
}

export function openPrintableReport(spec: IntelligenceReportSpec): void {
  const html = buildReportHtml(spec);
  const popup = window.open("", "_blank", "noopener,noreferrer");
  if (popup) {
    popup.document.open();
    popup.document.write(html);
    popup.document.close();
    return;
  }
  // Fallback if popup blocked: download standalone printable HTML file
  const blob = new Blob([html], { type: "text/html;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `seismotwin_${spec.subjectId.toLowerCase().replace(/[^a-z0-9_-]+/g, "_")}_report.html`;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}
