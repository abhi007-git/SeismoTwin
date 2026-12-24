/**
 * Client-side export helpers for loaded SeismoTwin research outputs.
 * Never fabricates data: callers pass only live or reference-registry records.
 */

function triggerBlobDownload(filename: string, content: string, mime: string): void {
  const blob = new Blob([content], { type: mime });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  document.body.removeChild(anchor);
  URL.revokeObjectURL(url);
}

export function exportJsonFile(filename: string, payload: unknown): void {
  triggerBlobDownload(
    filename.endsWith(".json") ? filename : `${filename}.json`,
    JSON.stringify(payload, null, 2),
    "application/json;charset=utf-8",
  );
}

export function exportGeoJsonFile(filename: string, payload: unknown): void {
  triggerBlobDownload(
    filename.endsWith(".geojson") ? filename : `${filename}.geojson`,
    JSON.stringify(payload, null, 2),
    "application/geo+json;charset=utf-8",
  );
}

function escapeCsvCell(value: unknown): string {
  if (value === null || value === undefined) return "";
  const str = typeof value === "object" ? JSON.stringify(value) : String(value);
  if (/[",\n\r]/.test(str)) {
    return `"${str.replace(/"/g, '""')}"`;
  }
  return str;
}

export function exportCsvRows(
  filename: string,
  rows: Array<Record<string, unknown>>,
): boolean {
  if (!rows.length) return false;
  const headerSet = new Set<string>();
  rows.forEach((row) => {
    Object.keys(row).forEach((k) => headerSet.add(k));
  });
  const headers = Array.from(headerSet);
  const lines = [
    headers.map(escapeCsvCell).join(","),
    ...rows.map((row) => headers.map((h) => escapeCsvCell(row[h])).join(",")),
  ];
  triggerBlobDownload(
    filename.endsWith(".csv") ? filename : `${filename}.csv`,
    lines.join("\n"),
    "text/csv;charset=utf-8",
  );
  return true;
}

export function exportMarkdownReport(filename: string, markdown: string): void {
  triggerBlobDownload(
    filename.endsWith(".md") ? filename : `${filename}.md`,
    markdown,
    "text/markdown;charset=utf-8",
  );
}

export function exportCanvasPng(filename: string, canvas: HTMLCanvasElement | null): boolean {
  if (!canvas) return false;
  try {
    const dataUrl = canvas.toDataURL("image/png");
    const anchor = document.createElement("a");
    anchor.href = dataUrl;
    anchor.download = filename.endsWith(".png") ? filename : `${filename}.png`;
    document.body.appendChild(anchor);
    anchor.click();
    document.body.removeChild(anchor);
    return true;
  } catch {
    return false;
  }
}
