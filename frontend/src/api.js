async function request(path, options = {}) {
  let response, body;
  try {
    response = await fetch("/api/v1/complaints" + path, options);
    body = await response.json();
  } catch {
    throw new Error(
      options.method === "POST"
        ? "Submission could not be confirmed. Check the connection before trying again."
        : "Could not connect to the tracking service.",
    );
  }
  if (!response.ok)
    throw new Error(body.error || "The service is unavailable.");
  return body;
}

export function submit(fields) {
  return request("", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(fields),
  });
}

export function track(value) {
  const reference = value.trim().toUpperCase();
  if (!/^CF-\d{8}-(?:[A-F0-9]{8}|[A-F0-9]{18})$/.test(reference))
    throw new Error("Check the full reference including CF and both dashes.");
  return request("/track/" + encodeURIComponent(reference), {
    cache: "no-store",
    signal: AbortSignal.timeout(15000),
  });
}
