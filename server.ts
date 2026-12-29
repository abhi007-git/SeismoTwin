import fs from "node:fs";
import { createRequire } from "node:module";
import path from "node:path";
import { pathToFileURL } from "node:url";
import express from "express";
import type { Request, Response } from "express";

const PORT =
  process.env.NODE_ENV === "production"
    ? Number(process.env.PORT) || 3000
    : 3000;
const HOST = "0.0.0.0";
const ROOT_DIR = import.meta.dirname;
const FRONTEND_DIR = path.resolve(ROOT_DIR, "frontend");
const FRONTEND_DIST_DIR = path.resolve(FRONTEND_DIR, "dist");

const DEFAULT_PROXY_TIMEOUT_MS = 15_000;
const DEFAULT_GEOJSON_TIMEOUT_MS = 30_000;
const DEFAULT_POST_TIMEOUT_MS = 30_000;
const MIN_PROXY_TIMEOUT_MS = 1_000;
const MAX_PROXY_TIMEOUT_MS = 120_000;
const DEFAULT_POST_MAX_BYTES = 64 * 1024;
const INSPECT_UPLOAD_MAX_BYTES = 10 * 1024 * 1024; // Matches observatory_service.py limit

// Blocks single-, double-, and multiply-encoded dots, slashes, backslashes, and null bytes.
const FORBIDDEN_ENCODED_PATTERN = /%(?:2e|2f|5c|00|25)/i;
const GEOJSON_ROUTE_PATTERN = /^\/api\/v1\/regions\/[^/]+\/geojson$/;

interface AllowedPostRule {
  pattern: RegExp;
  maxBytes: number;
  timeoutMs: number;
}

// Explicit allowlist of POST routes actually implemented in src/api/observatory_routes.py
const ALLOWED_POST_ROUTES: AllowedPostRule[] = [
  {
    pattern: /^\/api\/v1\/models\/predict$/,
    maxBytes: DEFAULT_POST_MAX_BYTES,
    timeoutMs: 60_000,
  },
  {
    pattern: /^\/api\/v1\/models\/explain$/,
    maxBytes: DEFAULT_POST_MAX_BYTES,
    timeoutMs: 60_000,
  },
  {
    pattern: /^\/api\/v1\/inspection\/compare$/,
    maxBytes: DEFAULT_POST_MAX_BYTES,
    timeoutMs: DEFAULT_POST_TIMEOUT_MS,
  },
  {
    pattern: /^\/api\/v1\/jobs\/simulations$/,
    maxBytes: DEFAULT_POST_MAX_BYTES,
    timeoutMs: DEFAULT_POST_TIMEOUT_MS,
  },
  {
    pattern: /^\/api\/v1\/jobs\/sim-[a-f0-9]+\/cancel$/,
    maxBytes: DEFAULT_POST_MAX_BYTES,
    timeoutMs: DEFAULT_PROXY_TIMEOUT_MS,
  },
  {
    pattern: /^\/api\/v1\/datasets\/inspect-upload$/,
    maxBytes: INSPECT_UPLOAD_MAX_BYTES,
    timeoutMs: DEFAULT_POST_TIMEOUT_MS,
  },
];

function matchAllowedPostRoute(normalizedApiPath: string): AllowedPostRule | null {
  for (const rule of ALLOWED_POST_ROUTES) {
    if (rule.pattern.test(normalizedApiPath)) {
      return rule;
    }
  }
  return null;
}

async function readRequestBodyWithLimit(
  req: Request,
  maxBytes: number,
): Promise<{ kind: "ok"; body: Buffer } | { kind: "too-large" }> {
  const contentLengthHeader = req.get("content-length");
  if (contentLengthHeader) {
    const declared = Number(contentLengthHeader);
    if (Number.isFinite(declared) && declared > maxBytes) {
      return { kind: "too-large" };
    }
  }

  return new Promise((resolve, reject) => {
    const chunks: Buffer[] = [];
    let total = 0;
    let settled = false;

    const cleanup = () => {
      req.off("data", onData);
      req.off("end", onEnd);
      req.off("error", onError);
    };

    const onData = (chunk: Buffer | string) => {
      if (settled) return;
      const buf = Buffer.isBuffer(chunk) ? chunk : Buffer.from(chunk);
      total += buf.length;
      if (total > maxBytes) {
        settled = true;
        cleanup();
        req.resume();
        resolve({ kind: "too-large" });
        return;
      }
      chunks.push(buf);
    };

    const onEnd = () => {
      if (settled) return;
      settled = true;
      cleanup();
      resolve({ kind: "ok", body: Buffer.concat(chunks) });
    };

    const onError = (err: Error) => {
      if (settled) return;
      settled = true;
      cleanup();
      reject(err);
    };

    req.on("data", onData);
    req.on("end", onEnd);
    req.on("error", onError);
  });
}

interface UpstreamConfig {
  origin: string;
  basePath: string;
}

type PathValidationResult =
  | { kind: "ok"; normalizedApiPath: string; rawSearch: string }
  | { kind: "invalid" }
  | { kind: "not-found" };

function parseUpstreamConfig(): UpstreamConfig | null {
  const explicit = process.env.FASTAPI_BACKEND_URL?.trim();
  const raw =
    explicit !== undefined && explicit !== ""
      ? explicit
      : process.env.NODE_ENV !== "production"
        ? "http://127.0.0.1:8000"
        : "";
  if (!raw) return null;

  try {
    const parsed = new URL(raw);
    if (parsed.protocol !== "http:" && parsed.protocol !== "https:") {
      return null;
    }
    if (!parsed.hostname) {
      return null;
    }
    const basePath =
      parsed.pathname === "/" ? "" : parsed.pathname.replace(/\/+$/, "");
    return {
      origin: parsed.origin,
      basePath,
    };
  } catch {
    return null;
  }
}

function resolveConfiguredTimeoutMs(): number | null {
  const raw = process.env.FASTAPI_PROXY_TIMEOUT_MS?.trim();
  if (!raw) return null;
  const parsed = Number(raw);
  if (
    !Number.isFinite(parsed) ||
    !Number.isInteger(parsed) ||
    parsed < MIN_PROXY_TIMEOUT_MS ||
    parsed > MAX_PROXY_TIMEOUT_MS
  ) {
    return null;
  }
  return parsed;
}

function resolveRequestTimeoutMs(
  normalizedApiPath: string,
  configuredTimeoutMs: number | null,
): number {
  if (GEOJSON_ROUTE_PATTERN.test(normalizedApiPath)) {
    return Math.max(
      configuredTimeoutMs ?? DEFAULT_GEOJSON_TIMEOUT_MS,
      DEFAULT_GEOJSON_TIMEOUT_MS,
    );
  }
  return configuredTimeoutMs ?? DEFAULT_PROXY_TIMEOUT_MS;
}

function hasUnsafePathCharacters(value: string): boolean {
  return /[\\\0@#;]/.test(value) || value.includes("//");
}

function hasDotSegment(value: string): boolean {
  return value.split("/").some((segment) => segment === "." || segment === "..");
}

function validateAndNormalizeApiPath(originalUrl: string): PathValidationResult {
  const queryIndex = originalUrl.indexOf("?");
  const rawPath = queryIndex === -1 ? originalUrl : originalUrl.slice(0, queryIndex);
  const rawSearch = queryIndex === -1 ? "" : originalUrl.slice(queryIndex);

  if (rawSearch.includes("\0") || /%00/i.test(rawSearch) || rawSearch.includes("#")) {
    return { kind: "invalid" };
  }

  if (
    FORBIDDEN_ENCODED_PATTERN.test(rawPath) ||
    hasUnsafePathCharacters(rawPath) ||
    hasDotSegment(rawPath)
  ) {
    return { kind: "invalid" };
  }

  let decodedPath: string;
  try {
    decodedPath = decodeURIComponent(rawPath);
  } catch {
    return { kind: "invalid" };
  }

  if (
    FORBIDDEN_ENCODED_PATTERN.test(decodedPath) ||
    hasUnsafePathCharacters(decodedPath) ||
    hasDotSegment(decodedPath)
  ) {
    return { kind: "invalid" };
  }

  const isRawApiV1 = rawPath === "/api/v1" || rawPath.startsWith("/api/v1/");
  const isDecodedApiV1 =
    decodedPath === "/api/v1" || decodedPath.startsWith("/api/v1/");

  if (!isRawApiV1 || !isDecodedApiV1) {
    return { kind: "not-found" };
  }

  const normalizedApiPath = rawPath === "/api/v1/" ? "/api/v1" : rawPath;
  return {
    kind: "ok",
    normalizedApiPath,
    rawSearch,
  };
}

async function handleApiProxy(
  req: Request,
  res: Response,
  upstream: UpstreamConfig | null,
  configuredTimeoutMs: number | null,
): Promise<void> {
  const pathCheck = validateAndNormalizeApiPath(req.originalUrl);

  if (pathCheck.kind === "invalid") {
    res.setHeader("Cache-Control", "no-store");
    res.status(400).json({
      status: "bad_request",
      detail: "Invalid API request path.",
    });
    return;
  }

  if (pathCheck.kind === "not-found") {
    res.setHeader("Cache-Control", "no-store");
    res.status(404).json({
      status: "not_found",
      detail: "API endpoint not found.",
    });
    return;
  }

  const postRule = matchAllowedPostRoute(pathCheck.normalizedApiPath);
  const isPostRoute = postRule !== null;

  if (req.method === "GET" && isPostRoute) {
    res.setHeader("Allow", "POST");
    res.setHeader("Cache-Control", "no-store");
    res.status(405).json({
      status: "method_not_allowed",
      detail: "This endpoint accepts POST requests only.",
    });
    return;
  }

  if (req.method !== "GET" && !(req.method === "POST" && isPostRoute)) {
    res.setHeader("Allow", isPostRoute ? "POST" : "GET");
    res.setHeader("Cache-Control", "no-store");
    res.status(405).json({
      status: "method_not_allowed",
      detail: isPostRoute
        ? "Only POST requests are permitted on this endpoint."
        : "Only GET requests are permitted on this /api/v1 endpoint.",
    });
    return;
  }

  let requestBody: Buffer | undefined;
  let forwardContentType: string | undefined;

  if (req.method === "POST" && postRule) {
    const rawContentType = req.get("content-type")?.trim();
    const baseContentType = rawContentType?.split(";")[0]?.trim().toLowerCase();
    if (baseContentType && baseContentType !== "application/json") {
      res.setHeader("Cache-Control", "no-store");
      res.status(415).json({
        status: "unsupported_media_type",
        detail: "Only application/json request bodies are permitted.",
      });
      return;
    }
    forwardContentType = "application/json";

    let bodyResult: { kind: "ok"; body: Buffer } | { kind: "too-large" };
    try {
      bodyResult = await readRequestBodyWithLimit(req, postRule.maxBytes);
    } catch {
      res.setHeader("Cache-Control", "no-store");
      res.status(400).json({
        status: "bad_request",
        detail: "Unable to read request body.",
      });
      return;
    }

    if (bodyResult.kind === "too-large") {
      res.setHeader("Cache-Control", "no-store");
      res.status(413).json({
        status: "payload_too_large",
        detail: `Request body exceeds the ${postRule.maxBytes}-byte limit for this endpoint.`,
      });
      return;
    }

    requestBody = bodyResult.body;
  }

  if (!upstream) {
    res.setHeader("Cache-Control", "no-store");
    res.status(503).json({
      status: "unconfigured",
      detail:
        "FastAPI research backend is not configured. Set FASTAPI_BACKEND_URL on the server.",
    });
    return;
  }

  const expectedApiPrefix = `${upstream.basePath}/api/v1`;
  const targetUrl = new URL(upstream.origin);
  targetUrl.pathname = `${upstream.basePath}${pathCheck.normalizedApiPath}`;
  targetUrl.search = pathCheck.rawSearch;

  if (
    targetUrl.origin !== upstream.origin ||
    (targetUrl.pathname !== expectedApiPrefix &&
      !targetUrl.pathname.startsWith(`${expectedApiPrefix}/`))
  ) {
    res.setHeader("Cache-Control", "no-store");
    res.status(400).json({
      status: "bad_request",
      detail: "Invalid API target resolution.",
    });
    return;
  }

  const timeoutMs =
    req.method === "POST" && postRule
      ? configuredTimeoutMs ?? postRule.timeoutMs
      : resolveRequestTimeoutMs(pathCheck.normalizedApiPath, configuredTimeoutMs);

  const controller = new AbortController();
  let timedOut = false;
  let clientAborted = false;

  const timeoutId = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, timeoutMs);

  const handleResponseClose = () => {
    if (!res.writableEnded) {
      clientAborted = true;
      controller.abort();
    }
  };

  res.on("close", handleResponseClose);

  try {
    const acceptHeader = req.get("accept") || "application/json";
    const upstreamHeaders: Record<string, string> = {
      Accept: acceptHeader,
    };
    if (forwardContentType) {
      upstreamHeaders["Content-Type"] = forwardContentType;
    }

    const upstreamRes = await fetch(targetUrl, {
      method: req.method,
      headers: upstreamHeaders,
      body: requestBody && requestBody.length > 0 ? new Uint8Array(requestBody) : undefined,
      redirect: "manual",
      signal: controller.signal,
    });

    if (clientAborted || res.writableEnded) {
      return;
    }

    if (upstreamRes.status >= 300 && upstreamRes.status < 400) {
      res.setHeader("Cache-Control", "no-store");
      res.status(502).json({
        status: "bad_gateway",
        detail: "Upstream FastAPI backend returned an unexpected redirect.",
      });
      return;
    }

    const bodyBuffer = Buffer.from(await upstreamRes.arrayBuffer());

    if (clientAborted || res.writableEnded) {
      return;
    }

    const contentType = upstreamRes.headers.get("content-type");
    if (contentType) {
      res.setHeader("Content-Type", contentType);
    }

    const cacheControl = upstreamRes.headers.get("cache-control");
    res.setHeader("Cache-Control", cacheControl || "no-store");

    res.status(upstreamRes.status).send(bodyBuffer);
  } catch {
    if (clientAborted || res.writableEnded) {
      return;
    }

    res.setHeader("Cache-Control", "no-store");
    if (timedOut) {
      res.status(504).json({
        status: "gateway_timeout",
        detail: `Upstream FastAPI request timed out after ${timeoutMs}ms.`,
      });
      return;
    }

    res.status(502).json({
      status: "bad_gateway",
      detail: "Unable to reach the configured FastAPI backend.",
    });
  } finally {
    clearTimeout(timeoutId);
    res.off("close", handleResponseClose);
  }
}

async function createApp() {
  const app = express();
  const upstreamConfig = parseUpstreamConfig();
  const configuredTimeoutMs = resolveConfiguredTimeoutMs();

  if (upstreamConfig) {
    console.log(
      `FastAPI proxy target configured: ${upstreamConfig.origin}${upstreamConfig.basePath}/api/v1`,
    );
  } else {
    console.warn(
      "FastAPI proxy target unconfigured (FASTAPI_BACKEND_URL missing or invalid); /api/v1/* will return 503.",
    );
  }

  app.use("/api", (req: Request, res: Response) => {
    void handleApiProxy(req, res, upstreamConfig, configuredTimeoutMs);
  });

  if (process.env.NODE_ENV === "production" && fs.existsSync(FRONTEND_DIST_DIR)) {
    app.use(express.static(FRONTEND_DIST_DIR));
    app.use((req: Request, res: Response, next) => {
      if (
        req.method !== "GET" ||
        req.path === "/api" ||
        req.path.startsWith("/api/")
      ) {
        return next();
      }
      res.sendFile(path.resolve(FRONTEND_DIST_DIR, "index.html"));
    });
  } else {
    const frontendRequire = createRequire(
      path.resolve(FRONTEND_DIR, "package.json"),
    );
    const viteEntry = frontendRequire.resolve("vite");
    const viteModule = (await import(pathToFileURL(viteEntry).href)) as {
      createServer: (config: Record<string, unknown>) => Promise<{
        middlewares: express.RequestHandler;
      }>;
    };
    const vite = await viteModule.createServer({
      configFile: path.resolve(FRONTEND_DIR, "vite.config.ts"),
      root: FRONTEND_DIR,
      server: {
        middlewareMode: true,
        hmr: false,
      },
      appType: "spa",
    });
    app.use(vite.middlewares);
  }

  app.listen(PORT, HOST, () => {
    console.log(`SeismoTwin server listening on http://${HOST}:${PORT}`);
  });
}

createApp().catch((err) => {
  console.error("Failed to start SeismoTwin server:", err);
  process.exit(1);
});
