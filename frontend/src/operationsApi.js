export async function adminRequest(url, options = {}) {
  const response = await fetch(url, {
    ...options,
    cache: "no-store",
    headers: { Accept: "application/json", ...options.headers },
  });
  if (response.status === 401) {
    window.location.replace("/login?portal=react");
    throw new Error("Sign in again to continue.");
  }
  const data = await response.json().catch(() => null);
  if (!data || typeof data !== "object")
    throw new Error("Workspace unavailable. Check the connection and reload.");
  if (!response.ok)
    throw new Error(
      data.error || "Request failed. Reload and check your access.",
    );
  return data;
}

export const display = (value) =>
  value
    ?.replaceAll("_", " ")
    .toLowerCase()
    .replace(/(^|[ /-])\w/g, (c) => c.toUpperCase()) || "—";
export const dateTime = (value) =>
  value
    ? new Date(value).toLocaleString(undefined, {
        dateStyle: "medium",
        timeStyle: "short",
      })
    : "Date unavailable";
