export function ageGroups(age) {
  return {
    "Under 24 hours": age.today ?? 0,
    "1–6 days": age.week ?? 0,
    "7–29 days": age.month ?? 0,
    "30+ days": age.older ?? 0,
    ...(age.unknown ? { "Unknown age": age.unknown } : {}),
  };
}

export function elapsed(seconds) {
  if (seconds == null) return "—";
  if (seconds < 60) return "<1 min";
  if (seconds < 3600) return Math.floor(seconds / 60) + " min";
  if (seconds < 86400) return +(seconds / 3600).toFixed(1) + " h";
  return +(seconds / 86400).toFixed(1) + " d";
}

// Quote delimiters and prevent user-controlled labels becoming spreadsheet formulas.
function cell(value) {
  const text = String(value ?? "");
  const safe = /^[\s\u0000-\u001f]*[=+@\-＝＋＠－]/u.test(text)
    ? "'" + text
    : text;
  return '"' + safe.replaceAll('"', '""') + '"';
}

export function reportCsv(data, filters) {
  const stats = data.insights;
  const group = (name, entries) =>
    Object.entries(entries).map(([key, n]) => [name, key, n]);
  const rows = [
    ["Section", "Metric", "Value"],
    ["Report", "Generated UTC", stats.as_of],
    ...["days", "status", "category", "department", "queue"].map((key) => [
      "Filter",
      key,
      filters[key] || "all",
    ]),
    ["Filter", "Search applied", filters.q ? "yes" : "no"],
    ["Summary", "Matching requests", data.total],
    ["Summary", "Flagged at intake", data.review],
    ["Summary", "Unassigned open", data.unassigned],
    ["Resolution", "Resolved requests with valid timing", stats.measured],
    ["Resolution", "Mean seconds to latest resolution", stats.mean_seconds],
    ...group("Review reason", stats.routing?.review_reasons ?? {}),
    ...(stats.routing?.versions ?? []).flatMap(({model_version, ...counts}) =>
      group("Routing · " + (model_version || "Version not recorded"), counts)),
    ...group("Status", data.statuses),
    ...group("Open age", ageGroups(stats.age)),
    ...group("Open workload", data.workload),
    ...group("Category", stats.categories),
    ...group("Borough", data.boroughs),
    ...data.months.map((m) => [
      "Submissions (latest six active months UTC)",
      m.month,
      m.count,
    ]),
  ];
  return rows.map((row) => row.map(cell).join(",")).join("\r\n") + "\r\n";
}

export function downloadReport(data, filters) {
  const blob = new Blob(["\uFEFF", reportCsv(data, filters)], {
    type: "text/csv;charset=utf-8",
  });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download =
    "civnava-insights-" + data.insights.as_of.slice(0, 10) + ".csv";
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 30000);
}
