import assert from "node:assert/strict";
import test from "node:test";
import { adminRequest, display } from "./operationsApi.js";

test("admin changes carry the CSRF header and never cache the response", async (t) => {
  const fetch = t.mock.method(globalThis, "fetch", async () =>
    Response.json({ message: "Saved" }),
  );
  const result = await adminRequest("/api/admin/complaints/1/status", {
    method: "PATCH",
    headers: { "X-CSRF-Token": "fixture" },
  });
  assert.equal(result.message, "Saved");
  const [, options] = fetch.mock.calls[0].arguments;
  assert.equal(options.cache, "no-store");
  assert.equal(options.headers.Accept, "application/json");
  assert.equal(options.headers["X-CSRF-Token"], "fixture");
});

test("permission errors stay visible to the administrator", async (t) => {
  t.mock.method(globalThis, "fetch", async () =>
    Response.json({ error: "System administrator required." }, { status: 403 }),
  );
  await assert.rejects(
    adminRequest("/api/admin/operations"),
    /System administrator required/,
  );
  assert.equal(display("in_progress"), "In Progress");
});

test("a proxy error page cannot be mistaken for a saved assignment", async (t) => {
  t.mock.method(globalThis, "fetch", async () => new Response("<html></html>"));
  await assert.rejects(
    adminRequest("/api/v1/team/cases/1", { method: "POST" }),
    /Workspace unavailable/,
  );
});
