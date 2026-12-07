import assert from "node:assert/strict";
import { test } from "node:test";
import { allowsBrowserMutation } from "../src/services/browser-origin.ts";

const loopback = "127.0.0.1:3001";
const localhost = "localhost:3001";

test("Chrome loopback upload passes independently of the Next.js internal URL", () => {
  const request = new Request("http://localhost:3001/api/import-files/preview", {
    method: "POST", headers: { host: loopback, origin: `http://${loopback}`, "sec-fetch-site": "same-origin" },
  });
  assert.equal(allowsBrowserMutation(request.headers, "3001"), true);
});

test("localhost and same-host Referer fallback are allowed", () => {
  assert.equal(allowsBrowserMutation(new Headers({ host: localhost, origin: `http://${localhost}` }), "3001"), true);
  assert.equal(allowsBrowserMutation(new Headers({ host: loopback, referer: `http://${loopback}/?x=1` }), "3001"), true);
});

for (const [label, extra] of Object.entries({
  "external site": { origin: "https://example.invalid" },
  "mismatched loopback alias": { origin: `http://${localhost}` },
  "other port": { origin: "http://127.0.0.1:3000" },
  "opaque origin": { origin: "null", referer: `http://${loopback}/` },
  "cross-site metadata": { origin: `http://${loopback}`, "sec-fetch-site": "cross-site" },
  "missing origin and referrer": {},
  "spoofed host": { host: "example.invalid:3001", origin: "http://example.invalid:3001" },
  "forwarded host override": { origin: "https://example.invalid", "x-forwarded-host": "example.invalid" },
  "malformed referrer": { referer: "invalid" },
})) {
  test(`rejects ${label}`, () => {
    assert.equal(allowsBrowserMutation(new Headers({ host: loopback, ...extra }), "3001"), false);
  });
}
