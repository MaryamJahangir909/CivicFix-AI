import assert from "node:assert/strict";
import test from "node:test";
import { elapsed, reportCsv } from "./report.js";

test("missing durations differ from quick resolutions", () => {
  assert.equal(elapsed(null), "—");
  assert.equal(elapsed(0), "<1 min");
  assert.equal(elapsed(7200), "2 h");
});
test("report exports aggregates only, quoting labels and neutralizing formulas", () => {
  const csv = reportCsv(
    {
      insights: {
        categories: { " =SUM(1,2)": 2 },
        age: { older: 1 },
        measured: 0,
        mean_seconds: null,
      },
      requests: [{ worker: "private-user", reference_number: "private-ref" }],
      total: 2,
      statuses: { submitted: 1 },
      workload: {},
      boroughs: { 'A"B': 2 },
      months: [],
      csrf: "private-token",
    },
    { q: "private-ref" },
  );
  assert.doesNotMatch(csv, /private/);
  assert.ok(csv.includes('"Category","\' =SUM(1,2)","2"'));
  assert.ok(csv.includes('"Borough","A""B","2"'));
  assert.ok(csv.includes('"Open age","30+ days","1"'));
});
