import React, { useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowRight,
  Search,
  MapPin,
  ChevronDown,
  ClipboardCheck,
  UsersRound,
  ChartNoAxesCombined,
  ShieldCheck,
  CircleCheck,
  Route,
  Building2,
  ThermometerSun,
  Trees,
} from "lucide-react";
import City from "./City";
import s from "./styles.module.css";
import h from "./home.module.css";

const examples = [
  {
    name: "Heat / hot water",
    icon: ThermometerSun,
    location: "Brooklyn",
    detail: "A resident reports that their apartment has no hot water.",
    decision: "Agency suggested",
    reason:
      "Based on similar NYC 311 records, the model suggests Housing Preservation and Development (HPD). Staff check the suggestion before assigning the request.",
    progress:
      "A staff member starts work. The resident can see “In progress” and the time it changed.",
  },
  {
    name: "Encampment",
    icon: Trees,
    location: "Manhattan",
    detail: "A resident selects the encampment category for a sidewalk report.",
    decision: "Human review required",
    reason:
      "Past agency assignments vary for this category. Civnava withholds a suggestion so a person can review the circumstances.",
    progress:
      "A staff member marks the request “Under review”. The resident can follow the update with their reference number.",
  },
];

function Walkthrough() {
  const [index, setIndex] = useState(0);
  const sample = examples[index];
  return (
    <section className={s.wrap + " " + h.split} id="how">
      <div>
        <div className={s.kicker}>How Civnava works</div>
        <h2>What happens after you report an issue?</h2>
        <p>
          When a report changes hands, residents can lose track of it. Civnava
          keeps the same reference number as staff review, assign and update the
          request.
        </p>
        <p className={h.prompt}>Choose an example</p>
        <div className={h.choices} role="group" aria-label="Example request">
          {examples.map(({ name, icon: Icon }, i) => (
            <button
              key={name}
              aria-pressed={i === index}
              aria-controls="example"
              onClick={() => setIndex(i)}
            >
              <Icon size={18} />
              {name}
            </button>
          ))}
        </div>
      </div>
      <div
        id="example"
        className={h.ticket}
        aria-live="polite"
        aria-atomic="true"
      >
        <div className={h.ticketHead}>
          <span>
            <MapPin size={16} />
            {sample.location}
          </span>
          <small>Illustrative example</small>
        </div>
        <ol>
          {[
            [ClipboardCheck, "Request submitted", sample.detail],
            [Route, sample.decision, sample.reason],
            [CircleCheck, "Resident tracks progress", sample.progress],
          ].map(([Icon, title, description], i) => (
            <li key={i}>
              <span className={index === 1 && i === 1 ? h.review : ""}>
                <Icon size={19} />
              </span>
              <div>
                <h3>{title}</h3>
                <p>{description}</p>
              </div>
            </li>
          ))}
        </ol>
      </div>
    </section>
  );
}

const tools = [
  [
    Building2,
    "Route with oversight",
    "Administrators review agency suggestions, choose a department and record the handoff.",
  ],
  [
    UsersRound,
    "Assign responsibility",
    "Managers delegate requests within their department. Staff see their own queue and record progress.",
  ],
  [
    ChartNoAxesCombined,
    "Spot delays",
    "Administrators compare workloads, see how long requests have been open and export filtered summaries.",
  ],
];

const questions = [
  [
    "model",
    "How does AI suggest an agency?",
    "A scikit-learn model uses category, descriptor, location type and borough. The written description is for staff. The model learns from capped monthly samples of NYC 311 records, which reflect past decisions and can include mistakes. Staff choose the destination.",
  ],
  [
    "privacy",
    "Who can see my request?",
    "Anyone with the reference number can check the category and progress. Keep it private. Use fictional details only and leave out names, addresses and contact information. Reports are saved in the demo database.",
  ],
  [
    "architecture",
    "What connects the portal and workspaces?",
    "Residents and staff use React screens. A Flask API checks staff permissions and connects the screens to PostgreSQL, where requests, predictions, assignments and status changes are stored.",
  ],
  [
    "pilot",
    "Could an institution use Civnava locally?",
    "This student prototype has no connection to government services. Its model has not been validated for Pakistan. A pilot would need local data, evaluation, privacy and security reviews, operational support and institutional approval.",
  ],
];

export default function Home() {
  return (
    <>
      <section className={s.hero}>
        <div className={s.wrap}>
          <div className={s.intro}>
            <div className={s.kicker}>
              <i />
              Citizen services demo
            </div>
            <h1>
              Report an issue.
              <br />
              <em>Track its progress.</em>
            </h1>
            <p>
              See how AI helps staff route a request, then follow
              updates with your reference number.
            </p>
            <div className={s.actions}>
              <Link className={s.button} to="/report">
                Report an issue <ArrowRight />
              </Link>
              <Link className={s.secondary} to="/track">
                <Search />
                Track a request
              </Link>
            </div>
            <div className={h.note}>
              <ShieldCheck size={17} />
              Use fictional details. Reports stay in this demo.
            </div>
          </div>
          <div className={s.city}>
            <City />
          </div>
        </div>
      </section>
      <Walkthrough />
      <section className={h.teams} id="teams">
        <div className={s.wrap}>
          <div className={s.kicker}>For service teams</div>
          <h2>Who takes the next step?</h2>
          <div className={h.roles}>
            {tools.map(([Icon, title, body]) => (
              <article key={title}>
                <Icon size={29} />
                <h3>{title}</h3>
                <p>{body}</p>
              </article>
            ))}
          </div>
          <Link to="/login">
            Open staff workspace <ArrowRight size={18} />
          </Link>
        </div>
      </section>
      <section className={s.wrap + " " + h.split} id="about">
        <div>
          <div className={s.kicker}>About the project</div>
          <h2>Where AI helps and where people decide.</h2>
          <p>
            Civnava explores how historical data can help staff sort requests.
            People remain responsible for decisions and for the work that
            follows.
          </p>
        </div>
        <div className={h.faq}>
          {questions.map(([id, title, body]) => (
            <details key={id} id={id}>
              <summary>
                {title}
                <ChevronDown size={20} />
              </summary>
              <p>{body}</p>
            </details>
          ))}
        </div>
      </section>
      <section className={h.end}>
        <div className={s.wrap}>
          <h2>Try the citizen portal</h2>
          <div className={s.actions}>
            <Link className={s.button} to="/report">
              Report an issue <ArrowRight />
            </Link>
            <Link className={s.secondary} to="/track">
              <Search />
              Track a request
            </Link>
          </div>
        </div>
      </section>
    </>
  );
}
