import React, { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  BrowserRouter,
  Link,
  Navigate,
  NavLink,
  Route,
  Routes,
  useLocation,
} from "react-router-dom";
import {
  ArrowRight,
  CheckCheck,
  ClipboardPenLine,
  Menu,
  Route as RouteIcon,
  Search,
  X,
} from "lucide-react";
import "@fontsource-variable/dm-sans/index.css";
import Login, { PortalLink } from "./Login";
import Team from "./Team";
import Operations from "./Operations";
import City from "./City";
import { Report, Track } from "./Requests";
import s from "./styles.module.css";

const steps = [
  [
    ClipboardPenLine,
    "Report an issue",
    "Choose a category and borough, then describe what happened. Save your reference number.",
  ],
  [
    RouteIcon,
    "Staff review the request",
    "The model suggests an agency or flags the case for review. Staff decide where the request goes.",
  ],
  [
    CheckCheck,
    "Follow the progress",
    "Use your reference to see the latest status and when it changed.",
  ],
];

function Home() {
  return (
    <>
      <section className={s.hero}>
        <div className={s.wrap}>
          <div className={s.intro}>
            <div className={s.kicker}>
              <i /> Citizen services demo
            </div>
            <h1>
              Report an issue.
              <br />
              <em>Track its progress.</em>
            </h1>
            <p>
              Send a service request, see the routing suggestion, and follow
              updates from city staff in one place.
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
          </div>
          <div className={s.city}>
            <City />
          </div>
        </div>
      </section>
      <section className={s.wrap + " " + s.steps} id="how">
        <div className={s.kicker}>From submission to follow-up</div>
        <h2>How Civnava works</h2>
        <div className={s.grid}>
          {steps.map(([Icon, title, detail], i) => (
            <article key={title}>
              <div className={s.icon}>
                <Icon />
                <span>0{i + 1}</span>
              </div>
              <h3>{title}</h3>
              <p>{detail}</p>
            </article>
          ))}
        </div>
      </section>
      <section className={s.about} id="about">
        <div className={s.wrap + " " + s.columns}>
          <div>
            <div className={s.kicker}>About this prototype</div>
            <h2>People decide where requests go.</h2>
            <p>
              Civnava is a student project. Use fictional details only. Reports
              stay in this demo and never reach city services.
            </p>
            <Link to="/report" className={s.button}>
              Try the demo <ArrowRight />
            </Link>
          </div>
          <div>
            <h3>Why routing matters</h3>
            <p>
              When a request changes hands, it can be hard to know who is
              responsible. Managers assign work to staff and can review the
              history of each handoff. The dashboard groups requests by status
              and suggested agency.
            </p>
            <h3>What the model learns</h3>
            <p>
              The model uses category, descriptor, location type and borough,
              excluding your written description. It learns past agency
              assignments from capped monthly samples of NYC 311 data. Those
              choices can be wrong and have not been validated for Pakistan.
              Encampment reports go to human review.
            </p>
            <h3>How information is handled</h3>
            <p>
              React sends requests to a Flask API. PostgreSQL stores cases and
              status updates. Anyone with your reference can view the category
              and progress. Keep the number private.
            </p>
          </div>
        </div>
      </section>
    </>
  );
}

function Layout() {
  const [open, setOpen] = useState(false);
  const { pathname, hash } = useLocation();
  useEffect(() => {
    setOpen(false);
    const page = {
      "/": "Citizen services",
      "/report": "Report an issue",
      "/track": "Track a request",
    }[pathname];
    document.title = (page || "Page not found") + " | Civnava";
    const target = document.getElementById(hash.slice(1));
    if (target) target.scrollIntoView();
    else {
      window.scrollTo(0, 0);
      document.getElementById("content").focus({ preventScroll: true });
    }
  }, [pathname, hash]);
  return (
    <div className={s.shell}>
      <a className={s.skip} href="#content">
        Skip to content
      </a>
      <header>
        <div className={s.wrap}>
          <Link to="/" className={s.logo}>
            <img src="/civnava.svg" alt="" />
            Civnava
          </Link>
          <button
            className={s.menu}
            aria-controls="nav"
            aria-expanded={open}
            aria-label="Menu"
            onClick={() => setOpen(!open)}
          >
            {open ? <X /> : <Menu />}
          </button>
          <nav
            id="nav"
            className={open ? s.open : ""}
            onClick={() => setOpen(false)}
          >
            <NavLink to="/">Home</NavLink>
            <NavLink to="/report">Report an issue</NavLink>
            <NavLink to="/track">Track a request</NavLink>
            <Link to="/#about">About</Link>
            <PortalLink className={s.staff} />
          </nav>
        </div>
      </header>
      <main id="content" tabIndex="-1">
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/report" element={<Report />} />
          <Route path="/track" element={<Track />} />
          <Route
            path="*"
            element={
              <div className={s.wrap}>
                <h1>Page not found</h1>
                <Link to="/">Return home</Link>
              </div>
            }
          />
        </Routes>
      </main>
      <footer>
        <div className={s.wrap}>
          <b>Civnava</b>
          <span>Student prototype · No connection to government services</span>
          <Link to="/#about">Data &amp; privacy</Link>
        </div>
      </footer>
    </div>
  );
}
createRoot(document.getElementById("root")).render(
  <BrowserRouter>
    <Routes>
      <Route path="/admin" element={<Navigate to="/operations" replace />} />
      <Route path="/login" element={<Login />} />
      <Route path="/team" element={<Team />} />
      <Route path="/operations" element={<Operations />} />
      <Route
        path="/operations/requests"
        element={<Operations view="Requests" />}
      />
      <Route
        path="/operations/insights"
        element={<Operations view="Insights" />}
      />
      <Route path="*" element={<Layout />} />
    </Routes>
  </BrowserRouter>,
);
