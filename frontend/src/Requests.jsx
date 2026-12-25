import React, { useEffect, useRef, useState } from "react";
import { ArrowRight, CheckCircle2, RefreshCw, Search, ShieldCheck } from "lucide-react";
import { Link, useLocation } from "react-router-dom";
import { submit, track } from "./api";
import options from "./options.json";
import s from "./styles.module.css";

const label = (value) =>
  value
    .replaceAll("_", " ")
    .toLowerCase()
    .replace(/(^|[ /-])\w/g, (c) => c.toUpperCase());

function Field({ name, title, choices, ...props }) {
  return (
    <label>
      {title}
      {choices ? (
        <select name={name} {...props}>
          <option value="">Select {title.toLowerCase()}</option>
          {choices.map((c) => (
            <option key={c} value={c}>
              {label(c)}
            </option>
          ))}
        </select>
      ) : (
        <input name={name} {...props} />
      )}
    </label>
  );
}

function Page({ title, info, children }) {
  return (
    <section className={s.workspace}>
      <div className={s.wrap + " " + s.columns}>
        <aside>
          <div className={s.kicker}>Citizen services</div>
          <h1>{title}</h1>
          <p>{info}</p>
          <div className={s.notice}>
            <ShieldCheck />{" "}
            <span>
              This demo uses NYC categories. Use fictional information only. For
              emergencies, contact local emergency services.
            </span>
          </div>
        </aside>
        <div className={s.panel}>{children}</div>
      </div>
    </section>
  );
}

function useRequest(action) {
  const [state, setState] = useState({});
  async function run(input) {
    setState({ busy: true });
    try {
      setState({ result: await action(input) });
    } catch (error) {
      setState({ error: error.message });
    }
  }
  return { ...state, run, clear: () => setState({}) };
}

function Suggestion({ prediction }) {
  return (
    <div className={s.notice}>
      {prediction?.recommended_agency ? (
        <span>
          Initial agency suggestion <b>{prediction.recommended_agency}</b>.
          {prediction.reason === "unrecognized_descriptor"
            ? " The model did not recognize the descriptor. Staff should check the suggestion."
            : " Staff decide the assignment."}
        </span>
      ) : (
        <span>
          Human review required.{" "}
          {prediction?.message ||
            "A staff member will decide which team should handle this request."}
        </span>
      )}
    </div>
  );
}

export function Report() {
  const { result, run, error, busy } = useRequest(submit);
  return (
    <Page
      title={result ? "Request received" : "Report an issue"}
      info={
        result
          ? "Save your reference somewhere private. You’ll need it to check for updates."
          : "Tell us what happened and where. The model uses the structured fields to suggest an agency. Staff can read your additional details."
      }
    >
      {result ? (
        <section role="status">
          <CheckCircle2 size={40} color="#087567" />
          <h2>Your reference</h2>
          <strong className={s.ref}>{result.reference_number}</strong>
          <Suggestion prediction={result.prediction} />
          <Link
            to="/track"
            state={{ reference: result.reference_number }}
            className={s.button}
          >
            Track this request <ArrowRight />
          </Link>
        </section>
      ) : (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            run(Object.fromEntries(new FormData(e.currentTarget)));
          }}
        >
          <h2>Request details</h2>
          <Field
            title="Category"
            name="complaint_type"
            choices={options.categories}
            required
          />
          <Field
            title="Descriptor (optional)"
            name="descriptor"
            maxLength={255}
            placeholder="e.g. No heat"
          />
          <div className={s.pair}>
            <Field
              title="Borough"
              name="borough"
              choices={options.boroughs}
              required
            />
            <Field
              title="Location type"
              name="location_type"
              choices={options.locations}
              required
            />
          </div>
          <label>
            Additional details (optional)
            <textarea
              name="description"
              rows="4"
              maxLength={4000}
              placeholder="Describe the issue without names, contact details or exact addresses."
            />
          </label>
          {error && <p role="alert">{error}</p>}
          <button className={s.button} disabled={busy}>
            {busy ? "Submitting…" : "Submit request"} <ArrowRight />
          </button>
        </form>
      )}
    </Page>
  );
}

const progressNotes = {
  submitted: "Your request was received. No further status updates have been recorded yet.",
  under_review: "Staff are reviewing your request.",
  in_progress: "Staff have marked work on this request as underway.",
  resolved: "Staff have marked this request as resolved.",
  rejected: "Staff have marked this request as rejected.",
};

function IntakeDecision({ prediction }) {
  if (!prediction) return null;
  return (
    <div className={s.notice}>
      <ShieldCheck size={20} aria-hidden="true" />
      <div>
        <b>Routing at submission</b>
        <p>
          {prediction.recommended_agency
            ? `The model suggested ${prediction.recommended_agency}. Staff decide the assignment.`
            : "The request was flagged for staff review. No agency was suggested."}
        </p>
      </div>
    </div>
  );
}

export function Track() {
  const reference = useLocation().state?.reference || "";
  const previous = useRef(null);
  const { result, run, error, busy, clear } = useRequest(async (value) => {
    const record = await track(value);
    const last = previous.current;
    previous.current = record;
    const sameRequest = last?.reference_number === record.reference_number;
    const feedback = !sameRequest
      ? "Status checked"
      : last.status === record.status
        ? "Status unchanged"
        : "Status updated";
    return { ...record, feedback, checkedAt: new Date() };
  });
  useEffect(() => {
    if (reference) run(reference);
  }, [reference]);
  return (
    <Page
      title="Track a request"
      info="Enter the reference you received after submission. Anyone with this number can see the category and progress."
    >
      <form
        onSubmit={(e) => {
          e.preventDefault();
          run(e.currentTarget.elements.reference.value);
        }}
      >
        <Field
          title="Reference number"
          name="reference"
          defaultValue={reference}
          readOnly={busy}
          onChange={() => {
            previous.current = null;
            clear();
          }}
          placeholder="CF-YYYYMMDD-…"
          required
          autoComplete="off"
          spellCheck="false"
        />
        <button className={s.button} disabled={busy}>
          {result ? <RefreshCw aria-hidden="true" /> : <Search aria-hidden="true" />}
          {busy ? "Checking…" : result ? "Refresh status" : "Check status"}
        </button>
        {error && <p role="alert">{error}</p>}
      </form>
      <div aria-live="polite" aria-busy={Boolean(busy)}>
        {result && (
          <section className={s.result}>
            <div className={s.checked}>
              <CheckCircle2 size={17} aria-hidden="true" />
              {result.feedback} · {result.checkedAt.toLocaleTimeString()}
            </div>
            <div className={s.kicker}>{result.complaint_type}</div>
            <h2>Current status · {label(result.status)}</h2>
            <p>{progressNotes[result.status]}</p>
            <strong className={s.ref}>{result.reference_number}</strong>
            <h3>Progress history</h3>
            <ol>
              {[
                { status: "submitted", changed_at: result.created_at },
                ...result.status_history,
              ].map((item, i) => (
                <li key={i}>
                  {label(item.status)}{" "}
                  {item.changed_at && (
                    <time dateTime={item.changed_at}>
                      {new Date(item.changed_at).toLocaleString()}
                    </time>
                  )}
                </li>
              ))}
            </ol>
            <IntakeDecision prediction={result.prediction} />
          </section>
        )}
      </div>
    </Page>
  );
}
