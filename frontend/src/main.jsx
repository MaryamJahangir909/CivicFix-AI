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
import { Menu, X } from "lucide-react";
import "@fontsource-variable/dm-sans/index.css";
import Login, { PortalLink } from "./Login";
import Team from "./Team";
import Operations from "./Operations";
import Home from "./Home";
import { Report, Track } from "./Requests";
import s from "./styles.module.css";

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
    if (target) {
      if (hash === "#privacy") target.open = true;
      target.scrollIntoView();
    } else {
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
            <Link to="/#how">How it works</Link>
            <NavLink to="/report">Report an issue</NavLink>
            <NavLink to="/track">Track a request</NavLink>
            <Link to="/#teams">For teams</Link>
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
          <Link to="/#privacy">Data &amp; privacy</Link>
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
