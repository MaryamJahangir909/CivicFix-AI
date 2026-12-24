import React from "react";
import { Activity, ShieldCheck } from "lucide-react";
import s from "./routing.module.css";

const explanations = {
  sensitive_category: "Encampment reports always go to staff because historical assignments varied.",
  missing_location: "A borough or location type was missing or unspecified.",
  unknown_location: "The borough or location type was outside the model’s vocabulary.",
  unknown_category: "The model did not recognize this category.",
  model_unavailable: "The routing service was unavailable. Staff need to choose the destination.",
  low_confidence: "The score fell below the cutoff. The system withheld the agency suggestion.",
  unrecognized_descriptor: "The descriptor was unfamiliar. Check the suggestion against the report.",
  model_suggestion: "The model suggested an agency based on historical NYC 311 assignments.",
};
const reasons = {
  low_confidence: "Below score cutoff",
  model_unavailable: "Service unavailable",
  sensitive_category: "Sensitive category",
  unknown_category: "Unrecognized category",
  unknown_location: "Unsupported location",
  missing_location: "Missing location",
  not_recorded: "Reason not recorded",
};

export function Decision({ history }) {
  const decision = history.routing;
  const review = decision?.status === "human_review";
  const scored = decision?.score != null && decision.threshold != null;
  return (
    <section className={s.decision} aria-label="AI routing at intake">
      <div className={s.title}><ShieldCheck size={17} /> AI routing at intake</div>
      <strong className={review ? s.review : undefined}>
        {review ? "Flagged for human review" : decision?.agency
          ? "Suggested agency · " + decision.agency : "No suggestion recorded"}
      </strong>
      <p>{explanations[decision?.reason] || "No reason was recorded for this request."}</p>
      {scored && (
        <>
          <dl className={s.score}>
            <div><dt>Raw model score</dt><dd>{Number((decision.score * 100).toFixed(4))}%</dd></div>
            <div><dt>Cutoff at intake</dt><dd>{Number((decision.threshold * 100).toFixed(4))}%</dd></div>
          </dl>
          <small>The score is uncalibrated. It does not measure the chance that the agency is correct.</small>
        </>
      )}
      <p>Staff decide the assignment. The model uses category, descriptor, borough and location type. It does not read the description.</p>
      <small>Version · {history.model_version || "Not recorded"}</small>
    </section>
  );
}

export function Monitoring({ routing }) {
  if (!routing) return null;
  const entries = Object.entries(routing.review_reasons).sort((a,b) => b[1] - a[1]);
  const reviews = entries.reduce((n, [, count]) => n + count, 0);
  return (
    <section className={s.monitor} aria-label="Model monitoring">
      <h2 className={s.title}><Activity size={20} /> Model monitoring</h2>
      <small>Filtered intake decisions across all pages. Coverage is the share of requests with a suggestion. Routing accuracy is unknown.</small>
      {!routing.versions.length ? <p>No matching requests.</p> : (
        <div className={s.columns}>
          <div>
            <h3>Coverage by version</h3>
            {routing.versions.map(v => (
              <div className={s.release} key={v.model_version ?? "unknown"}>
                <div><b>{v.model_version || "Version not recorded"}</b>
                  <strong>{(100 * v.suggested / v.total).toFixed(1)}%</strong>
                </div>
                <small>{v.suggested} suggested of {v.total} · {v.reviewed} flagged · {v.unavailable} flagged as unavailable</small>
              </div>
            ))}
          </div>
          <div>
            <h3>Reasons for review</h3>
            {!reviews && <p>No requests flagged at intake.</p>}
            {entries.map(([key, count]) => (
              <div key={key} className={s.reason}>
                <span>{reasons[key] || key}</span>
                <span aria-hidden="true"><i style={{width: 100 * count / reviews + "%"}} /></span>
                <b>{count}</b>
              </div>
            ))}
          </div>
        </div>
      )}
    </section>
  );
}
