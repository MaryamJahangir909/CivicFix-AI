import { Monitoring } from "./Routing";
import React, { useEffect, useState } from "react";
import {
  Activity,
  Download,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Clock3,
  Inbox,
  RefreshCw,
  Search,
} from "lucide-react";
import { ageGroups, elapsed, downloadReport } from "./report";
import Workspace from "./Workspace";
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

export default function Operations({ view = "Overview" }) {
  const [filters, setFilters] = useState(initial);
  const [term, setTerm] = useState("");
  const [selected, setSelected] = useState(null);
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [loading, setLoading] = useState(true);
  function change(fields) {
    setLoading(true);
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
    adminRequest(
      "/api/admin/operations?" +
        new URLSearchParams({
          ...filters,
          insights: view === "Insights" ? "1" : "0",
        }),
      {
        signal: controller.signal,
      },
    )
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
  }, [filters, view]);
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
    <Workspace data={data}>
      <div className={s.row}>
        <h1>
          {view === "Overview"
            ? "Service overview"
            : view === "Insights"
              ? "Service insights"
              : "Service requests"}
        </h1>
        <div className={s.tools}>
          {view === "Insights" && (
            <button
              className={s.primary}
              disabled={loading || !data.insights || !data.total}
              onClick={() => downloadReport(data, filters)}
            >
              <Download size={16} />
              Export CSV
            </button>
          )}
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
        {view === "Insights" && data.insights && (
          <>
            <div className={s.metrics}>
              <section>
                <Inbox />
                <span>Matching requests</span>
                <strong>{data.total}</strong>
                <small>Across all result pages</small>
              </section>
              <section>
                <Clock3 />
                <span>Open requests</span>
                <strong>
                  {Object.values(data.insights.age).reduce((a, b) => a + b, 0)}
                </strong>
                <small>{data.unassigned} without assignment</small>
              </section>
              <section>
                <Activity />
                <span>Flagged at intake</span>
                <strong>{data.review}</strong>
                <small>Includes closed requests</small>
              </section>
              <section>
                <CheckCircle2 />
                <span>Avg. time to resolve</span>
                <strong>{elapsed(data.insights.mean_seconds)}</strong>
                <small>
                  {data.insights.measured} of {data.statuses.resolved || 0}{" "}
                  resolved requests timed
                </small>
              </section>
            </div>
            <Monitoring routing={data.insights.routing} />
            <div className={s.charts}>
              <Bars
                title="Age of open requests"
                sub="Time since submission · excludes resolved and rejected"
                values={ageGroups(data.insights.age)}
              />
              <Bars
                title="Open workload"
                sub="Latest assignment for each open request"
                values={data.workload}
              />
              <Bars
                title="Request categories"
                sub="All matching submissions"
                values={data.insights.categories}
              />
              <StatusChart data={data} />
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
            <small>
              Resolution time runs from submission to the latest recorded
              resolution. The CSV contains filtered summaries only. Last
              refreshed {dateTime(data.insights.as_of)}.
            </small>
          </>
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
    </Workspace>
  );
}
