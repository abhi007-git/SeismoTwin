import assert from "node:assert/strict";
import test from "node:test";
import {
  buildApiUrl,
  formatCount,
  formatDecimal,
  formatPercent,
  formatRegionName,
  isApiHealthy,
  isUnconfigured503Error,
  normalizeApiBaseUrl,
  probeApiEndpoint,
} from "../src/services/dashboardApi.ts";

test("normalizeApiBaseUrl strips trailing slashes and enforces safe HTTP(S) origins", () => {
  assert.equal(normalizeApiBaseUrl(undefined), "");
  assert.equal(normalizeApiBaseUrl(""), "");
  assert.equal(normalizeApiBaseUrl("   "), "");
  assert.equal(
    normalizeApiBaseUrl("https://seismotwin-api.onrender.com/"),
    "https://seismotwin-api.onrender.com",
  );
  assert.equal(
    normalizeApiBaseUrl("https://api.example.org/seismotwin///"),
    "https://api.example.org/seismotwin",
  );
  assert.equal(
    normalizeApiBaseUrl("http://127.0.0.1:8000/"),
    "http://127.0.0.1:8000",
  );
  // Strip accidental trailing /api or /api/v1 to avoid double-prefixing /api/v1/api/v1/*
  assert.equal(
    normalizeApiBaseUrl("https://seismotwin-api.onrender.com/api/v1"),
    "https://seismotwin-api.onrender.com",
  );
  assert.equal(
    normalizeApiBaseUrl("https://seismotwin-api.onrender.com/api/v1/"),
    "https://seismotwin-api.onrender.com",
  );
  assert.equal(
    normalizeApiBaseUrl("https://seismotwin-api.onrender.com/api"),
    "https://seismotwin-api.onrender.com",
  );
  assert.equal(
    normalizeApiBaseUrl("https://api.example.org/seismotwin/api/v1/"),
    "https://api.example.org/seismotwin",
  );
  // Reject unsafe schemes, credentials, and malformed URLs
  assert.equal(normalizeApiBaseUrl("javascript:alert(1)"), "");
  assert.equal(normalizeApiBaseUrl("ftp://example.org"), "");
  assert.equal(normalizeApiBaseUrl("https://user:pass@example.org"), "");
  assert.equal(normalizeApiBaseUrl("not-a-url"), "");
});

test("buildApiUrl joins base URLs and API paths cleanly without double slashes", () => {
  assert.equal(buildApiUrl("/api/v1/health", ""), "/api/v1/health");
  assert.equal(buildApiUrl("api/v1/health", ""), "/api/v1/health");
  assert.equal(
    buildApiUrl("/api/v1/overview", "https://seismotwin-api.onrender.com"),
    "https://seismotwin-api.onrender.com/api/v1/overview",
  );
});

test("isUnconfigured503Error and isApiHealthy reflect exact backend contract", () => {
  assert.equal(
    isUnconfigured503Error(503, "Set FASTAPI_BACKEND_URL on the server."),
    true,
  );
  assert.equal(isUnconfigured503Error(502, "FASTAPI_BACKEND_URL"), false);
  assert.equal(isUnconfigured503Error(503, "Database warming up"), false);
  assert.equal(isApiHealthy(null), false);
  assert.equal(isApiHealthy({ status: "degraded" }), false);
  assert.equal(isApiHealthy({ status: "healthy" }), true);
});

test("probeApiEndpoint surfaces timeout as HTTP 504 cleanly", async () => {
  const originalFetch = globalThis.fetch;
  globalThis.fetch = ((_input: RequestInfo | URL, init?: RequestInit) =>
    new Promise<Response>((_resolve, reject) => {
      init?.signal?.addEventListener("abort", () => {
        reject(new DOMException("Aborted", "AbortError"));
      });
    })) as typeof fetch;

  try {
    const result = await probeApiEndpoint("/api/v1/health", "Backend Health", 25);
    assert.equal(result.ok, false);
    assert.equal(result.status, 504);
    assert.match(result.detail, /Timed out after 25ms/i);
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("formatting helpers guard missing or non-finite values", () => {
  assert.equal(formatRegionName("antakya"), "Antakya");
  assert.equal(formatRegionName("   "), "Unknown");
  assert.equal(formatCount(30122), "30,122");
  assert.equal(formatCount(Number.NaN), "—");
  assert.equal(formatPercent(0.842, 1), "84.2%");
  assert.equal(formatPercent(undefined), "—");
  assert.equal(formatDecimal(0.12345, 3), "0.123");
  assert.equal(formatDecimal(null), "—");
});
