import React, { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { X, Clock3 } from "lucide-react";
import { adminRequest, display, dateTime } from "./operationsApi";
import s from "./operations.module.css";

export default function CaseDialog({ row, data, onClose, onSaved }) {
  const ref = useRef(null);
  const [history, setHistory] = useState();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const base = "/api/admin/complaints/" + row.id;
  useEffect(() => {
    const dialog = ref.current;
    dialog.showModal();
    const controller = new AbortController();
    adminRequest(base + "/history", { signal: controller.signal })
      .then(setHistory)
      .catch((e) => {
        if (!controller.signal.aborted) setError(e.message);
      });
    return () => {
      controller.abort();
      dialog.close();
    };
  }, [base]);

  async function save(event, route = false) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setError("");
    try {
      const request = route
        ? { method: "POST", body: form }
        : { method: "PATCH", body: JSON.stringify(Object.fromEntries(form)) };
      request.headers = { "X-CSRF-Token": data.csrf };
      if (!route) request.headers["Content-Type"] = "application/json";
      const result = await adminRequest(
        route ? "/api/v1/team/cases/" + row.id : base + "/status",
        request,
      );
      onSaved(result.message);
    } catch (e) {
      setError(e.message);
      setBusy(false);
    }
  }

  const events =
    history &&
    [
      ...history.assignments.map((a) => ({
        at: a.assigned_at,
        by: a.assigned_by,
        text:
          "Assigned to " +
          a.agency +
          (a.assigned_to ? " · " + a.assigned_to : ""),
      })),
      ...history.status_history.map((h) => ({
        at: h.changed_at,
        by: h.changed_by,
        text: display(h.old_status) + " → " + display(h.new_status),
        note: h.note,
      })),
    ].sort((a, b) => Date.parse(b.at) - Date.parse(a.at));

  return (
    <dialog
      className={s.dialog}
      ref={ref}
      aria-labelledby="caseTitle"
      onCancel={(e) => {
        e.preventDefault();
        if (!busy) onClose();
      }}
    >
      <div className={s.row}>
        <span>{row.reference_number}</span>
        <button aria-label="Close request" disabled={busy} onClick={onClose}>
          <X size={18} />
        </button>
      </div>
      <h2 id="caseTitle">{display(row.complaint_type)}</h2>
      {history ? (
        <>
          <p>
            {[row.borough, history.location_type, history.descriptor]
              .filter(Boolean)
              .join(" · ")}
          </p>
          <p>{history.description || "No additional details."}</p>
          <div className={s.callout}>
            <b>Initial routing</b> ·{" "}
            {row.prediction_status === "human_review"
              ? "Flagged for human review"
              : row.recommended_agency || "No recommendation"}
            <small>
              {history.model_version} · Historical NYC 311 patterns. Staff
              decide the assignment.
            </small>
          </div>
          <h3>Department routing</h3>
          <p>
            Current assignment · {row.department || row.agency || "Unassigned"}{" "}
            {row.worker && " / " + row.worker}
          </p>
          {data.departments.some((d) => d.active) ? (
            <form onSubmit={(e) => save(e, true)}>
              <input type="hidden" name="action" value="route" />
              <label>
                Route to department
                <select required name="department" defaultValue="">
                  <option value="">Choose a department</option>
                  {data.departments
                    .filter((d) => d.active)
                    .map((d) => (
                      <option key={d.id} value={d.id}>
                        {d.code} · {d.name}
                      </option>
                    ))}
                </select>
              </label>
              <small>
                This replaces any individual staff assignment and preserves the
                history.
              </small>
              <button disabled={busy}>Route request</button>
            </form>
          ) : (
            <Link to="/team">Set up departments</Link>
          )}
          <h3>Update progress</h3>
          <form onSubmit={(e) => save(e)}>
            <label>
              Status
              <select name="status" defaultValue={history.current_status}>
                {data.status_options.map((status) => (
                  <option key={status} value={status}>
                    {display(status)}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Internal note (optional)
              <textarea name="note" rows="2" maxLength={4000} />
            </label>
            <button className={s.primary} disabled={busy}>
              Save update
            </button>
          </form>
        </>
      ) : (
        !error && <p role="status">Loading request…</p>
      )}
      {error && <p role="alert">{error}</p>}
      {events && (
        <>
          <h3>Activity history</h3>
          {events.map((e, i) => (
            <div className={s.event} key={i}>
              <b>{e.text}</b>
              <small>
                {e.by || "Actor not recorded"} · {dateTime(e.at)}
              </small>
              {e.note && <p>{e.note}</p>}
            </div>
          ))}
          <p>
            <Clock3 size={15} /> Submitted · {dateTime(row.created_at)}
          </p>
        </>
      )}
    </dialog>
  );
}
