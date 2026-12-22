import React, { useEffect, useState } from "react";
import {
  Building2,
  Check,
  ChevronRight,
  ChevronLeft,
  CirclePlus,
  Inbox,
  MapPin,
  RefreshCw,
  Search,
  UsersRound,
  X,
} from "lucide-react";
import Workspace from "./Workspace";
import { adminRequest, display, dateTime } from "./operationsApi";
import s from "./operations.module.css";
import t from "./team.module.css";

const endpoint = "/api/v1/team";
const initial = { page: 1, q: "", status: "" };

function Directory({ data, save, busy }) {
  const [editing, setEditing] = useState(false);
  const manager = data.role === "department_admin";
  const entries = manager ? data.employees : data.departments;
  return (
    <section className={t.directory}>
      <div className={s.row}>
        <h2>
          {manager ? <UsersRound /> : <Building2 />}
          {manager ? "Staff directory" : "Department directory"}{" "}
          <span>{entries.length}</span>
        </h2>
        {!manager && (
          <button aria-expanded={editing} onClick={() => setEditing(!editing)}>
            {editing ? <X /> : <CirclePlus />}
            {editing ? "Cancel" : "New department"}
          </button>
        )}
      </div>
      {editing && (
        <form
          className={t.create}
          onSubmit={async (e) => {
            e.preventDefault();
            if (await save("/departments", e.currentTarget)) setEditing(false);
          }}
        >
          <label>
            Code
            <input
              name="code"
              required
              maxLength={50}
              pattern="[A-Za-z][A-Za-z0-9_\-]{1,49}"
              title="Start with a letter and use 2–50 letters, digits, underscores or hyphens"
              placeholder="OPS"
            />
          </label>
          <label>
            Department name
            <input
              name="name"
              required
              maxLength={150}
              placeholder="Civic operations"
            />
          </label>
          <button disabled={busy} className={s.primary}>
            Create department
          </button>
        </form>
      )}
      <div className={t.tags}>
        {entries.map((person) => (
          <span key={person.id}>
            {manager ? (
              <>
                <b>{person.username.slice(0, 1).toUpperCase()}</b>
                {person.username}
              </>
            ) : (
              <>
                <b>{person.code}</b>
                {person.name}
                {!person.active ? " (inactive)" : ""}
              </>
            )}
          </span>
        ))}
        {!entries.length && (
          <small>
            {manager
              ? "No enabled staff accounts. Ask your administrator to enroll staff."
              : "Create a department to start routing requests."}
          </small>
        )}
      </div>
    </section>
  );
}

function Details({ item, data, busy, save, back }) {
  const system = data.role === "system_admin";
  const manager = data.role === "department_admin";
  const options = system
    ? data.departments.filter((d) => d.active)
    : data.employees;
  const owner = options.find(
    (o) => o.id === (system ? item.department_id : item.staff_id),
  );
  const action = system ? "route" : "delegate";
  const id = "case-" + item.id;
  const submit = (e) => {
    e.preventDefault();
    save("/cases/" + item.id, e.currentTarget);
  };
  return (
    <section className={t.detail} aria-labelledby={id}>
      <button onClick={back} className={t.back}>
        <ChevronLeft />
        Back to queue
      </button>
      <div className={s.row}>
        <span className={t.reference}>{item.reference_number}</span>
        <span className={t.pill} data-status={item.status}>
          {display(item.status)}
        </span>
      </div>
      <h2 id={id}>{display(item.complaint_type)}</h2>
      <small>Submitted {dateTime(item.created_at)}</small>
      <p className={t.location}>
        <MapPin size={17} />
        {[item.borough, item.location_type]
          .filter(Boolean)
          .map(display)
          .join(" · ") || "Location unavailable"}
      </p>
      {item.descriptor && <b>{item.descriptor}</b>}
      <p className={t.description}>
        {item.description || "No further details provided."}
      </p>
      {(system || manager) && (
        <div className={t.section}>
          <h3>{system ? "Department routing" : "Staff assignment"}</h3>
          <p>
            {system ? "Department" : "Staff member"} ·{" "}
            <b>
              {owner?.name ||
                owner?.username ||
                (system
                  ? "No active department"
                  : "No active staff assignment")}
            </b>
          </p>
          {!!options.length && (
            <form onSubmit={submit}>
              <input type="hidden" name="action" value={action} />
              <label>
                {system ? "Route to department" : "Assign to staff"}
                <select
                  name={system ? "department" : "member"}
                  required
                  defaultValue=""
                >
                  <option value="">
                    Select {system ? "a department" : "a staff member"}
                  </option>
                  {options.map((o) => (
                    <option value={o.id} key={o.id}>
                      {system ? o.code + " · " + o.name : o.username}
                    </option>
                  ))}
                </select>
              </label>
              {system && item.staff_id && (
                <small>
                  Routing again removes the current staff assignment.
                </small>
              )}
              <button disabled={busy} className={s.primary}>
                {system ? "Route request" : "Assign request"}
                <ChevronRight />
              </button>
            </form>
          )}
        </div>
      )}
      {!system && (
        <form className={t.section} onSubmit={submit}>
          <input type="hidden" name="action" value="status" />
          <label>
            Update progress
            <select name="status" required defaultValue="">
              <option value="">Select a new status</option>
              {data.statuses
                .filter((k) => k !== item.status)
                .map((k) => (
                  <option key={k} value={k}>
                    {display(k)}
                  </option>
                ))}
            </select>
          </label>
          <small>Residents can see status changes on the tracking page.</small>
          <button disabled={busy} className={s.primary}>
            Update status
            <Check />
          </button>
        </form>
      )}
    </section>
  );
}

export default function Team() {
  const [data, setData] = useState(null);
  const [filters, setFilters] = useState(initial);
  const [selected, setSelected] = useState(null);
  const [term, setTerm] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const busy = loading || saving;
  const system = data?.role === "system_admin";
  const staff = data?.role === "staff";
  const title = system
    ? "Departments"
    : staff
      ? "My requests"
      : "Department queue";
  const [detail, setDetail] = useState(false);
  useEffect(() => {
    if (detail && window.matchMedia("(max-width: 810px)").matches) {
      const back = document.querySelector("." + t.back);
      back?.focus({ preventScroll: true });
      back?.scrollIntoView({ block: "center" });
    }
  }, [detail, selected]);
  useEffect(() => {
    document.title = title + " | Civnava";
  }, [title]);
  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    adminRequest(endpoint + "?" + new URLSearchParams(filters), {
      signal: controller.signal,
    })
      .then((next) => {
        if (controller.signal.aborted) return;
        setData(next);
        if (!next.requests.some((item) => item.id === selected))
          setDetail(false);
      })
      .catch((e) => {
        if (!controller.signal.aborted) {
          setData(null);
          setError(e.message);
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [filters]);
  useEffect(() => {
    const restore = (e) => {
      if (e.persisted) window.location.reload();
    };
    window.addEventListener("pageshow", restore);
    return () => window.removeEventListener("pageshow", restore);
  }, []);
  function change(next) {
    setError("");
    setNotice("");
    setDetail(false);
    setSelected(null);
    setFilters({ ...filters, page: 1, ...next });
  }
  async function save(path, form) {
    if (busy) return false;
    setError("");
    setNotice("");
    setSaving(true);
    try {
      const result = await adminRequest(endpoint + path, {
        method: "POST",
        body: new FormData(form),
        headers: { "X-CSRF-Token": data.csrf },
      });
      setNotice(result.message);
      setFilters({ ...filters });
      return true;
    } catch (e) {
      setError(e.message);
      setFilters({ ...filters });
      return false;
    } finally {
      setSaving(false);
    }
  }
  if (!data)
    return (
      <div className={s.app}>
        <div className={s.card}>
          {error ? (
            <>
              <p role="alert">{error}</p>
              <a href="/team">Try again</a>
            </>
          ) : (
            <p role="status">Loading workspace…</p>
          )}
        </div>
      </div>
    );
  const active =
    data.requests.find((item) => item.id === selected) || data.requests[0];
  const pages = Math.max(1, Math.ceil(data.total / data.page_size));
  return (
    <Workspace data={data}>
      <div className={s.row}>
        <div>
          <small>{data.department || "Service administration"}</small>
          <h1>{title}</h1>
        </div>
        <button disabled={busy} onClick={() => change({ page: data.page })}>
          <RefreshCw size={16} />
          Refresh
        </button>
      </div>
      {!staff && <Directory data={data} save={save} busy={busy} />}
      {notice && (
        <p role="status" className={t.feedback}>
          {notice}
        </p>
      )}
      {error && (
        <p role="alert" className={t.feedback}>
          {error}
        </p>
      )}
      <div className={t.split} data-detail={detail} aria-busy={busy}>
        <section className={t.list}>
          <h2>
            {system
              ? "Route requests"
              : staff
                ? "Assigned to me"
                : "Team requests"}
          </h2>
          <form
            className={t.search}
            onSubmit={(e) => {
              e.preventDefault();
              change({ q: term.trim() });
            }}
          >
            <input
              aria-label="Search queue"
              value={term}
              onChange={(e) => setTerm(e.target.value)}
              maxLength={150}
              placeholder="Reference or category"
            />
            <button aria-label="Search">
              <Search size={18} />
            </button>
            {filters.q && (
              <button
                type="button"
                aria-label="Clear search"
                onClick={() => {
                  setTerm("");
                  change({ q: "" });
                }}
              >
                <X size={18} />
              </button>
            )}
          </form>
          <div className={s.queues}>
            {[
              ["", "All"],
              ["open", "Open"],
              ...(!staff
                ? [["waiting", system ? "No team" : "Unassigned"]]
                : []),
              ["closed", "Closed"],
            ].map(([k, name]) => (
              <button
                key={k}
                aria-pressed={filters.status === k}
                disabled={busy}
                onClick={() => change({ status: k })}
              >
                {name} {data.counts[k || "all"]}
              </button>
            ))}
          </div>
          {!data.requests.length && (
            <div className={t.empty}>
              <Inbox />
              <h3>
                {staff && !filters.status && !filters.q
                  ? "No requests assigned yet"
                  : "No matching requests"}
              </h3>
              <p>
                {staff && !filters.q && !filters.status
                  ? "New assignments will appear here when you refresh."
                  : "Try another filter or clear your search."}
              </p>
            </div>
          )}
          {data.requests.map((item) => (
            <button
              key={item.id}
              className={t.item}
              disabled={busy}
              aria-pressed={active?.id === item.id}
              onClick={() => {
                setSelected(item.id);
                setDetail(true);
                setNotice("");
                setError("");
              }}
            >
              <span>
                <b>{display(item.complaint_type)}</b>
                <small>{item.reference_number}</small>
                <span className={t.pill} data-status={item.status}>
                  {display(item.status)}
                </span>
                {!staff && (
                  <small>
                    {system
                      ? data.departments.find(
                          (d) => d.id === item.department_id,
                        )?.code || "No department"
                      : data.employees.find((m) => m.id === item.staff_id)
                          ?.username || "No active assignee"}
                  </small>
                )}
              </span>
              <ChevronRight />
            </button>
          ))}
          {pages > 1 && (
            <div className={s.pages}>
              <button
                disabled={busy || data.page <= 1}
                aria-label="Previous page"
                onClick={() => change({ page: data.page - 1 })}
              >
                <ChevronLeft />
              </button>
              {data.page} of {pages}
              <button
                disabled={busy || data.page >= pages}
                aria-label="Next page"
                onClick={() => change({ page: data.page + 1 })}
              >
                <ChevronRight />
              </button>
            </div>
          )}
        </section>
        {active ? (
          <Details
            key={[
              active.id,
              active.status,
              active.department_id,
              active.staff_id,
            ].join(":")}
            data={data}
            item={active}
            busy={busy}
            save={save}
            back={() => setDetail(false)}
          />
        ) : (
          <div className={t.placeholder}>
            <Inbox size={36} />
            <p>Select a request to view its details.</p>
          </div>
        )}
      </div>
    </Workspace>
  );
}
