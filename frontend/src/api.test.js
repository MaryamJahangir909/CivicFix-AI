import assert from "node:assert/strict";
import test from "node:test";
import { submit, track } from "./api.js";

test("tracking normalizes both original and longer references", async (t) => {
  const fetch = t.mock.method(globalThis, "fetch", async (url) =>
    Response.json({ url }),
  );
  for (const suffix of ["1234ABCD", "1234ABCD1234ABCD12"]) {
    const ref = "CF-20261221-" + suffix;
    assert.equal(
      (await track(" " + ref.toLowerCase() + " ")).url,
      "/api/v1/complaints/track/" + ref,
    );
  }
  assert.throws(() => track("abc"), /reference/);
  assert.equal(fetch.mock.callCount(), 2);
  assert.equal(fetch.mock.calls[0].arguments[1].cache, "no-store");
});

test("submission sends JSON once even if the connection fails", async (t) => {
  const fields = { complaint_type: "ENCAMPMENT" };
  const fetch = t.mock.method(globalThis, "fetch", async () => {
    throw new Error();
  });
  await assert.rejects(submit(fields), /could not be confirmed/);
  assert.equal(fetch.mock.callCount(), 1);
  const [url, options] = fetch.mock.calls[0].arguments;
  assert.equal(url, "/api/v1/complaints");
  assert.equal(options.method, "POST");
  assert.deepEqual(JSON.parse(options.body), fields);
});

test("server validation messages reach the form", async (t) => {
  t.mock.method(globalThis, "fetch", async () =>
    Response.json({ error: "Category required" }, { status: 400 }),
  );
  await assert.rejects(submit({}), /Category required/);
});
