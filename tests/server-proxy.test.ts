import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import http from "node:http";
import net from "node:net";
import test from "node:test";

async function startProxyServer(envOverrides: Record<string, string>) {
  const port = 3100 + Math.floor(Math.random() * 500);
  const child = spawn("./node_modules/.bin/tsx", ["server.ts"], {
    env: {
      ...process.env,
      PORT: String(port),
      NODE_ENV: "production",
      ...envOverrides,
    },
    stdio: ["ignore", "pipe", "pipe"],
  });

  await new Promise<void>((resolve, reject) => {
    const timeout = setTimeout(
      () => reject(new Error(`Server on port ${port} failed to start`)),
      10_000,
    );
    child.stdout.on("data", (chunk) => {
      if (chunk.toString().includes("listening")) {
        clearTimeout(timeout);
        resolve();
      }
    });
    child.stderr.on("data", (chunk) => {
      const text = chunk.toString();
      if (text.includes("Failed to start")) {
        clearTimeout(timeout);
        reject(new Error(text));
      }
    });
  });

  return {
    baseUrl: `http://127.0.0.1:${port}`,
    stop: async () => {
      child.kill("SIGTERM");
      await new Promise<void>((resolve) => {
        child.once("exit", () => resolve());
        setTimeout(resolve, 1500);
      });
    },
  };
}

test("proxy handles normal 200 responses, base-path preservation, encoding rejection, redirects, timeouts, and mid-body cancellation", async () => {
  let preHeaderAborts = 0;
  let midBodyAborts = 0;
  let notifyMidBodyChunkWritten: (() => void) | null = null;
  let notifyMidBodyClosed: (() => void) | null = null;
  let midBodyAbortAt = 0;

  const upstream = http.createServer((req, res) => {
    if (req.url === "/subpath/api/v1/buildings?region=antakya&limit=10") {
      res.writeHead(200, {
        "Content-Type": "application/json; charset=utf-8",
        "Cache-Control": "public, max-age=60",
        "X-Upstream-Internal": "strip-me",
      });
      res.end(JSON.stringify({ ok: true, url: req.url }));
      return;
    }

    if (req.url === "/subpath/api/v1") {
      res.writeHead(200, { "Content-Type": "application/json" });
      res.end(JSON.stringify({ service: "fastapi-root" }));
      return;
    }

    if (req.url === "/subpath/api/v1/redirect") {
      res.writeHead(302, { Location: "https://evil.example/" });
      res.end();
      return;
    }

    if (req.url === "/subpath/api/v1/slow-headers") {
      res.on("close", () => {
        if (!res.writableEnded) preHeaderAborts += 1;
      });
      const timer = setTimeout(() => {
        if (!res.writableEnded) {
          res.writeHead(200, { "Content-Type": "application/json" });
          res.end('{"late":true}');
        }
      }, 2500);
      res.on("close", () => clearTimeout(timer));
      return;
    }

    if (req.url === "/subpath/api/v1/mid-body-abort") {
      res.writeHead(200, { "Content-Type": "application/json" });
      res.write('{"partial":', () => {
        notifyMidBodyChunkWritten?.();
      });
      res.on("close", () => {
        if (!res.writableEnded) {
          midBodyAborts += 1;
          midBodyAbortAt = Date.now();
          notifyMidBodyClosed?.();
        }
      });
      const timer = setTimeout(() => {
        if (!res.writableEnded) {
          res.end("true}");
        }
      }, 2500);
      res.on("close", () => clearTimeout(timer));
      return;
    }

    res.writeHead(404, { "Content-Type": "application/json" });
    res.end(JSON.stringify({ detail: "not found" }));
  });

  await new Promise<void>((resolve) => upstream.listen(0, "127.0.0.1", resolve));
  const addr = upstream.address() as net.AddressInfo;

  const proxy = await startProxyServer({
    FASTAPI_BACKEND_URL: `http://127.0.0.1:${addr.port}/subpath/`,
    FASTAPI_PROXY_TIMEOUT_MS: "1000",
  });

  try {
    // Normal 200 with base path, query preservation, and header allowlisting
    const okRes = await fetch(
      `${proxy.baseUrl}/api/v1/buildings?region=antakya&limit=10`,
    );
    assert.equal(okRes.status, 200);
    assert.equal(okRes.headers.get("x-upstream-internal"), null);
    assert.equal(okRes.headers.get("cache-control"), "public, max-age=60");
    assert.deepEqual(await okRes.json(), {
      ok: true,
      url: "/subpath/api/v1/buildings?region=antakya&limit=10",
    });

    // /api/v1/ normalizes cleanly to /subpath/api/v1
    const rootRes = await fetch(`${proxy.baseUrl}/api/v1/`);
    assert.equal(rootRes.status, 200);
    assert.deepEqual(await rootRes.json(), { service: "fastapi-root" });

    // Security rejections
    const badSemicolon = await fetch(`${proxy.baseUrl}/api/v1/buildings;matrix=1`);
    assert.equal(badSemicolon.status, 400);

    const badDoubleEncoded = await fetch(
      `${proxy.baseUrl}/api/v1/%252e%252e/overview`,
    );
    assert.equal(badDoubleEncoded.status, 400);

    const badSegment = await fetch(`${proxy.baseUrl}/api/v10/health`);
    assert.equal(badSegment.status, 404);

    const badMethod = await fetch(`${proxy.baseUrl}/api/v1/health`, {
      method: "POST",
    });
    assert.equal(badMethod.status, 405);
    assert.equal(badMethod.headers.get("allow"), "GET");

    // 3xx redirect blocked
    const redirectRes = await fetch(`${proxy.baseUrl}/api/v1/redirect`);
    assert.equal(redirectRes.status, 502);

    // Timeout returns 504 independently
    const timeoutStart = Date.now();
    const timeoutRes = await fetch(`${proxy.baseUrl}/api/v1/slow-headers`);
    assert.equal(timeoutRes.status, 504);
    assert.ok(Date.now() - timeoutStart >= 900);

    // Pre-header client abort
    const beforePreHeader = preHeaderAborts;
    await new Promise<void>((resolve) => {
      const req = http.get(`${proxy.baseUrl}/api/v1/slow-headers`);
      req.on("error", () => resolve());
      setTimeout(() => {
        req.destroy();
        resolve();
      }, 150);
    });
    await new Promise((r) => setTimeout(r, 200));
    assert.ok(preHeaderAborts > beforePreHeader);

    // Mid-body client abort while upstream 200 body is genuinely streaming (before 1000ms timeout)
    const beforeMidBody = midBodyAborts;
    midBodyAbortAt = 0;
    let receivedProxyResponse = false;

    const midBodyChunkWritten = new Promise<void>((resolve) => {
      notifyMidBodyChunkWritten = resolve;
    });
    const midBodyUpstreamClosed = new Promise<void>((resolve) => {
      notifyMidBodyClosed = resolve;
    });

    const midBodyStart = Date.now();
    const midBodyReq = http.get(`${proxy.baseUrl}/api/v1/mid-body-abort`, () => {
      receivedProxyResponse = true;
    });
    midBodyReq.on("error", () => {});

    await midBodyChunkWritten;
    await new Promise((r) => setTimeout(r, 50));
    midBodyReq.destroy();
    await midBodyUpstreamClosed;

    assert.equal(midBodyAborts, beforeMidBody + 1);
    assert.equal(receivedProxyResponse, false);
    assert.ok(
      midBodyAbortAt - midBodyStart < 600,
      `Expected client abort before 1000ms timeout, elapsed=${midBodyAbortAt - midBodyStart}ms`,
    );

    // Proxy stays healthy for subsequent normal 200 requests after aborts
    const afterRes = await fetch(`${proxy.baseUrl}/api/v1/`);
    assert.equal(afterRes.status, 200);
  } finally {
    await proxy.stop();
    upstream.close();
  }
});

test("invalid startup FASTAPI_BACKEND_URL resolves at startup to 503 unconfigured", async () => {
  const proxy = await startProxyServer({
    FASTAPI_BACKEND_URL: "ftp://invalid-scheme.example.com",
  });

  try {
    const res = await fetch(`${proxy.baseUrl}/api/v1/health`);
    assert.equal(res.status, 503);
    const body = (await res.json()) as { status: string };
    assert.equal(body.status, "unconfigured");
  } finally {
    await proxy.stop();
  }
});
