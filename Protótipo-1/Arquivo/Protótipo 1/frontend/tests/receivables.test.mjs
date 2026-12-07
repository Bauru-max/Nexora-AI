import assert from "node:assert/strict";
import { registerHooks } from "node:module";
import { test } from "node:test";
import { formatMoney, parseAmount, searchKey } from "../src/services/receivables.ts";

// Resolve the extensionless import that Next handles when it loads the proxy.
const hook = registerHooks({
  resolve(specifier, context, nextResolve) {
    const extension = specifier.endsWith("/services/browser-origin") ? ".ts" : "";
    return nextResolve(specifier + extension, context);
  },
});
const { GET, POST } = await import("../src/app/api/receivables/[[...parts]]/route.ts");
hook.deregister();

const port = process.env.NEXORA_FRONTEND_PORT ?? "3001";
const host = `127.0.0.1:${port}`;
const origin = `http://${host}`;
const opportunity = "b7946039-b9b1-5420-8425-cccf45a68c85";
const context = (...parts) => ({ params: Promise.resolve({ parts }) });

function request(path, { method = "GET", headers, body } = {}) {
  // Exercise the Next internal/public hostname mismatch corrected in Day 4.
  return new Request(`http://localhost:${port}/api/receivables${path}`, {
    method, headers: { host, origin, "content-type": "application/json", ...headers }, body,
  });
}

test("receivables display and amount filters preserve cents beyond the JavaScript safe integer", () => {
  assert.match(formatMoney("9007199254740993", "BRL"), /^R\$\s90\.071\.992\.547\.409,93$/);
  assert.match(formatMoney("-1", "USD"), /^-US\$\s0,01$/);
  assert.equal(parseAmount("90071992547409,93"), 9007199254740993n);
  assert.equal(parseAmount("14.2"), 1420n);
  assert.equal(parseAmount("1.234,56"), null);
  assert.equal(parseAmount("-0,01"), null);
});

test("receivables search matches customer names without typing their accents", () => {
  assert.equal(searchKey("  Álamos Comércio  "), "alamos comercio");
});

test("the proxy only sends a date-scoped read and does not cache the report", async (t) => {
  const fetch = t.mock.method(globalThis, "fetch", async (url, options) => {
    assert.equal(url.pathname, "/api/v1/internal/receivables");
    assert.equal(url.searchParams.get("reference_date"), "2026-12-07");
    assert.equal(options.cache, "no-store");
    assert.equal(options.method, "GET");
    return Response.json({ reference_date: "2026-12-07" });
  });
  const response = await GET(request("?reference_date=2026-12-07"), context());
  assert.equal(response.status, 200);
  assert.equal(response.headers.get("cache-control"), "no-store");
  assert.equal(fetch.mock.callCount(), 1);
});

test("the proxy forwards the same-origin JSON analysis and status operations", async (t) => {
  const fetch = t.mock.method(globalThis, "fetch", async (url, options) => {
    assert.equal(options.method, "POST");
    assert.equal(options.headers["Content-Type"], "application/json");
    if (url.pathname.endsWith("/run")) {
      assert.equal(options.body, "{}");
      assert.equal(url.searchParams.get("reference_date"), "2026-12-07");
    } else {
      assert.equal(url.pathname, `/api/v1/internal/receivables/${opportunity}/status`);
      assert.deepEqual(JSON.parse(options.body), { status: "tracking", note: "Revisão local", expected_version: 0 });
    }
    return Response.json({});
  });
  const run = request("/run?reference_date=2026-12-07", { method: "POST", body: "{}" });
  const update = request(`/${opportunity}/status`, {
    method: "POST", body: JSON.stringify({ status: "tracking", note: "Revisão local", expected_version: 0 }),
  });
  assert.equal((await POST(run, context("run"))).status, 200);
  assert.equal((await POST(update, context(opportunity, "status"))).status, 200);
  assert.equal(fetch.mock.callCount(), 2);
});

test("reads and writes with forged scope or origin stop at the proxy", async (t) => {
  const fetch = t.mock.method(globalThis, "fetch", async () => Response.json({}));
  assert.equal((await GET(request("", { headers: { host: "example.test" } }), context())).status, 403);
  assert.equal((await GET(request("?company_id=1"), context())).status, 400);
  assert.equal((await GET(request("?reference_date=2026-12-07&reference_date=2026-12-08"), context())).status, 400);
  assert.equal((await POST(request("/run", {
    method: "POST", headers: { origin: `http://localhost:${port}` }, body: "{}",
  }), context("run"))).status, 403);
  assert.equal((await POST(request("/run", {
    method: "POST", headers: { "sec-fetch-site": "cross-site" }, body: "{}",
  }), context("run"))).status, 403);
  assert.equal(fetch.mock.callCount(), 0);
});

test("mutations enforce JSON objects and measure the request size in bytes", async (t) => {
  const fetch = t.mock.method(globalThis, "fetch", async () => Response.json({}));
  const update = (body, headers) => POST(request(`/${opportunity}/status`, { method: "POST", body, headers }), context(opportunity, "status"));
  assert.equal((await update("{}", { "content-type": "application/jsonp" })).status, 415);
  assert.equal((await update("{")).status, 400);
  assert.equal((await update("[]")).status, 400);
  assert.equal((await update(JSON.stringify({ note: "á".repeat(2100) }))).status, 413);
  assert.equal(fetch.mock.callCount(), 0);
});
