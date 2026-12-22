import React, { useEffect, useState } from "react";
import {
  Activity,
  ArrowUpRight,
  BarChart3,
  Building2,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  ClipboardList,
  Clock3,
  Inbox,
  LayoutDashboard,
  LogOut,
  RefreshCw,
  Search,
  ShieldCheck,
  Users,
} from "lucide-react";
import CaseDialog from "./CaseDialog";
import { adminRequest, dateTime, display } from "./operationsApi";
import s from "./operations.module.css";

const initial = {
  days: "all",
  page: 1,
  status: "",
  category: "",
  department: "",
  queue: "",
  q: "",
};
const colors = {
  submitted: "#5385ba",
  under_review: "#ce8538",
  in_progress: "#0c857a",
  resolved: "#47629b",
  rejected: "#b15f63",
};

function Bars({ title, sub, values }) {
  const max = Math.max(1, ...Object.values(values));
  return (
    <section className={s.card}>
      <h2>{title}</h2>
      <small>{sub}</small>
      <div className={s.bars}>
        {Object.entries(values).map(([key, n]) => (
          <div key={key}>
            <span>{key}</span>
            <div>
              <i style={{ width: (100 * n) / max + "%" }} />
            </div>
            <b>{n}</b>
          </div>
        ))}
        {!Object.keys(values).length && <p>No matching requests.</p>}
      </div>
    </section>
  );
}

function StatusChart({ data }) {
  const groups = data.status_options.map((key) => [
    key,
    data.statuses[key] || 0,
  ]);
  let offset = 0;
  const segments = groups.map(([key, n]) => {
    const start = offset;
    offset += (100 * n) / (data.total || 1);
    return colors[key] + " " + start + "% " + offset + "%";
  });
  return (
    <section className={s.card}>
      <h2>Status distribution</h2>
      <small>Current status of matching requests</small>
      <div className={s.chart}>
        <div
          className={s.donut}
          aria-hidden="true"
          style={{
            background: data.total
              ? "conic-gradient(" + segments.join(",") + ")"
              : "#e2ebea",
          }}
        >
          <strong>{data.total}</strong>
        </div>
        <div>
          {groups.map(([key, n]) => (
            <div key={key}>
              <i style={{ background: colors[key] }} />
              {display(key)}
              <b>{n}</b>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}

function Summary({ data }) {
  const { statuses: c, total } = data;
  const metrics = [
    [Inbox, "Total requests", total],
    [Clock3, "Pending", (c.submitted || 0) + (c.under_review || 0)],
    [Activity, "In progress", c.in_progress || 0],
    [CheckCircle2, "Resolved", c.resolved || 0],
  ];
  return (
    <div className={s.metrics}>
      {metrics.map(([Icon, name, n]) => (
        <section key={name}>
          <Icon size={20} />
          <span>{name}</span>
          <strong>{n}</strong>
        </section>
      ))}
    </div>
  );
}

export default function Operations() {
  const [view, setView] = useState("Overview");
  const [filters, setFilters] = useState(initial);
  const [term, setTerm] = useState("");
  const [selected, setSelected] = useState(null);
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [loading, setLoading] = useState(true);
  function change(fields) {
    setNotice("");
    setFilters((old) => ({ ...old, page: 1, ...fields }));
  }
  useEffect(() => {
    document.title = "Operations | Civnava";
    const refresh = () => {
      if (!document.hidden) {
        setSelected(null);
        setFilters((old) => ({ ...old }));
      }
    };
    const restore = (event) => {
      if (event.persisted) refresh();
    };
    window.addEventListener("pageshow", restore);
    return () => window.removeEventListener("pageshow", restore);
  }, []);
  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError("");
    adminRequest("/api/admin/operations?" + new URLSearchParams(filters), {
      signal: controller.signal,
    })
      .then((result) => {
        if (!controller.signal.aborted) setData(result);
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
  if (!data)
    return (
      <div className={s.app}>
        <section className={s.card}>
          {error ? (
            <>
              <p role="alert">{error}</p>
              <a href="/login?portal=react">Sign in</a> ·{" "}
              <a href="/team">Department workspace</a>
            </>
          ) : (
            <p role="status">Loading operations…</p>
          )}
        </section>
      </div>
    );
  const pages = Math.max(1, Math.ceil(data.total / data.page_size));
  function pick(key) {
    return {
      value: filters[key],
      onChange: (e) => change({ [key]: e.target.value }),
    };
  }
  return (
    <div className={s.app}>
      <aside>
        <a href="/" className={s.brand}>
          <img width="38" height="38" src="/civnava.svg" alt="" />
          Civnava
        </a>
        <div className={s.eyebrow}>Operations</div>
        <nav aria-label="Workspace">
          {[
            [LayoutDashboard, "Overview"],
            [ClipboardList, "Requests"],
            [BarChart3, "Insights"],
          ].map(([Icon, name]) => (
            <button
              key={name}
              aria-pressed={view === name}
              onClick={() => setView(name)}
            >
              <Icon />
              {name}
            </button>
          ))}
          <a href="/team">
            <Building2 />
            Departments
            <ArrowUpRight />
          </a>
        </nav>
        <div className={s.bottom}>
          <a href="/admin">
            <Users />
            Classic dashboard
          </a>
          <form method="post" action="/logout?portal=react">
            <input type="hidden" name="csrf" value={data.csrf} />
            <button>
              <LogOut />
              Sign out
            </button>
          </form>
        </div>
      </aside>
      <main>
        <header className={s.row}>
          <span>
            <ShieldCheck size={17} /> System administrator
          </span>
          <b>{data.username}</b>
        </header>
        <div className={s.body}>
          <div className={s.row}>
            <h1>
              {view === "Overview"
                ? "Service overview"
                : view === "Insights"
                  ? "Service insights"
                  : "Service requests"}
            </h1>
            <div className={s.tools}>
              <select aria-label="Submission period" {...pick("days")}>
                <option value="all">All dates</option>
                {[7, 30, 90].map((n) => (
                  <option key={n} value={n}>
                    Last {n} days
                  </option>
                ))}
              </select>
              <button
                disabled={loading}
                onClick={() => change({ page: filters.page })}
              >
                <RefreshCw size={16} />
                Refresh
              </button>
            </div>
          </div>
          <div className={s.filters}>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                change({ q: term.trim() });
              }}
            >
              <input
                aria-label="Search requests"
                value={term}
                maxLength={150}
                onChange={(e) => setTerm(e.target.value)}
                placeholder="Reference or category"
              />
              <button aria-label="Search">
                <Search size={17} />
              </button>
            </form>
            <select aria-label="Status filter" {...pick("status")}>
              <option value="">All statuses</option>
              {data.status_options.map((k) => (
                <option key={k} value={k}>
                  {display(k)}
                </option>
              ))}
            </select>
            <select aria-label="Department filter" {...pick("department")}>
              <option value="">All departments</option>
              {data.departments.map((d) => (
                <option key={d.id} value={d.code}>
                  {d.code}
                </option>
              ))}
            </select>
            <select aria-label="Category filter" {...pick("category")}>
              <option value="">All categories</option>
              {data.categories.map((k) => (
                <option key={k} value={k}>
                  {display(k)}
                </option>
              ))}
            </select>
            <button
              onClick={() => {
                setTerm("");
                change(initial);
              }}
            >
              Reset
            </button>
          </div>
          <div className={s.queues}>
            {Object.entries({
              "": "All requests",
              pending: "Pending",
              review: "Flagged at intake",
              unassigned: "Unassigned open",
            }).map(([k, v]) => (
              <button
                key={k}
                aria-pressed={filters.queue === k}
                onClick={() => change({ queue: k })}
              >
                {v}
              </button>
            ))}
          </div>
          {filters.q && <p>Search results for “{filters.q}”</p>}
          <div role="status">{loading ? "Updating…" : notice}</div>
          <div aria-busy={loading}>
            {view !== "Requests" && (
              <>
                <Summary data={data} />
                <div className={s.info}>
                  <span>
                    <b>{data.review}</b> flagged for human review at intake,
                    including closed cases
                  </span>
                  <span>
                    <b>{data.unassigned}</b> open without assignment
                  </span>
                </div>
                <div className={s.charts}>
                  <StatusChart data={data} />
                  <Bars
                    title="Open workload"
                    sub="Latest assignment · excludes resolved and rejected"
                    values={data.workload}
                  />
                </div>
              </>
            )}
            {view === "Insights" && (
              <div className={s.charts}>
                <Bars
                  title="Monthly submissions"
                  sub="Latest six months with matching submissions · UTC"
                  values={Object.fromEntries(
                    data.months.map((m) => [m.month, m.count]),
                  )}
                />
                <Bars
                  title="Boroughs"
                  sub="Recorded at submission"
                  values={data.boroughs}
                />
              </div>
            )}
            <section className={s.card}>
              <div className={s.row}>
                <h2>Request register</h2>
                <small>{data.total} matching · newest first</small>
              </div>
              <div className={s.scroll}>
                <table>
                  <thead>
                    <tr>
                      {["Request", "Submitted", "Assignment", "Status", ""].map(
                        (t) => (
                          <th key={t}>{t}</th>
                        ),
                      )}
                    </tr>
                  </thead>
                  <tbody>
                    {data.requests.map((row) => (
                      <tr key={row.id}>
                        <td>
                          <b>{display(row.complaint_type)}</b>
                          <small>{row.reference_number}</small>
                        </td>
                        <td>
                          {dateTime(row.created_at)}
                          <small>{row.borough}</small>
                        </td>
                        <td>
                          {row.department || row.agency || "Unassigned"}
                          <small>
                            {row.worker ||
                              (row.prediction_status === "human_review"
                                ? "Flagged at intake"
                                : "")}
                          </small>
                        </td>
                        <td>
                          <span className={s.badge}>
                            <i style={{ background: colors[row.status] }} />
                            {display(row.status)}
                          </span>
                        </td>
                        <td>
                          <button
                            disabled={loading}
                            aria-label={"Open " + row.reference_number}
                            onClick={() => setSelected(row)}
                          >
                            Open
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {!data.requests.length && <p>No requests match these filters.</p>}
              <div className={s.pages}>
                <button
                  aria-label="Previous page"
                  disabled={loading || data.page === 1}
                  onClick={() => change({ page: data.page - 1 })}
                >
                  <ChevronLeft />
                </button>
                Page {data.page} of {pages}
                <button
                  aria-label="Next page"
                  disabled={loading || data.page >= pages}
                  onClick={() => change({ page: data.page + 1 })}
                >
                  <ChevronRight />
                </button>
              </div>
            </section>
          </div>
        </div>
      </main>
      {selected && (
        <CaseDialog
          data={data}
          row={selected}
          onClose={() => setSelected(null)}
          onSaved={(message) => {
            setSelected(null);
            change({});
            setNotice(message);
          }}
        />
      )}
    </div>
  );
}
