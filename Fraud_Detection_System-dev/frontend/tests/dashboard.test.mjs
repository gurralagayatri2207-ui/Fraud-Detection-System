import assert from "node:assert/strict";
import { test, after } from "node:test";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { createServer } from "vite";

const server = await createServer({ server: { middlewareMode: true, hmr: false }, optimizeDeps: { noDiscovery: true } });
after(() => server.close());
const { ErrorAnalysis } = await server.ssrLoadModule("/src/pages/Models.tsx");
const { hasRole, get } = await server.ssrLoadModule("/src/api.ts");

test("report renders returned cutoffs and errors", () => {
  const html = renderToStaticMarkup(createElement(ErrorAnalysis, { test: {
    threshold: 0.27, operating_points: [{ threshold: 0.27, precision: 0.44, recall: 0.8, f1: 0.57, alerts: 25 }],
    errors: [{ category: "market", rows: 190, fp: 14, fn: 3, missed_amount: 77.25 }]
  }}));
  for (const value of ["0.27000", "44.0%", "market", "77.25"]) assert.ok(html.includes(value));
});

test("legacy reports omit unavailable diagnostics", () => {
  assert.equal(renderToStaticMarkup(createElement(ErrorAnalysis, { test: {} })), "");
});

test("viewer cannot submit and server errors are visible", async t => {
  assert.equal(hasRole({ role: "viewer" }, "analyst"), false);
  assert.equal(hasRole({ role: "admin" }, "analyst"), true);
  t.mock.method(globalThis, "fetch", async () => Response.json({ detail: "Model unavailable" }, { status: 503 }));
  await assert.rejects(get("/models"), /Model unavailable/);
});
