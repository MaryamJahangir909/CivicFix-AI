import React, { useEffect, useState } from "react";
import { Link, NavLink, useLocation } from "react-router-dom";
import {
  LayoutDashboard,
  ClipboardList,
  BarChart3,
  Building2,
  Inbox,
  Home,
  LogOut,
  ShieldCheck,
  Menu,
  X,
} from "lucide-react";
import s from "./operations.module.css";

const titles = {
  system_admin: "System administrator",
  department_admin: "Department manager",
  staff: "Staff member",
};
const adminLinks = [
  [LayoutDashboard, "Overview", "/operations"],
  [ClipboardList, "Requests", "/operations/requests"],
  [BarChart3, "Insights", "/operations/insights"],
  [Building2, "Departments", "/team"],
];

export default function Workspace({ data, children }) {
  const role = data.role || "system_admin";
  const admin = role === "system_admin";
  const manager = role === "department_admin";
  const [open, setOpen] = useState(false);
  const { pathname } = useLocation();
  const links = admin
    ? adminLinks
    : [[Inbox, manager ? "Department queue" : "My requests", "/team"]];
  useEffect(() => {
    setOpen(false);
    window.scrollTo(0, 0);
    document.getElementById("work-main")?.focus({ preventScroll: true });
  }, [pathname]);
  return (
    <div className={s.app}>
      <aside>
        <div className={s.row}>
          <Link to={admin ? "/operations" : "/team"} className={s.brand}>
            <img width="38" height="38" src="/civnava.svg" alt="" />
            Civnava
          </Link>
          <button
            className={s.menu}
            aria-label="Workspace menu"
            aria-expanded={open}
            aria-controls="work-links"
            onClick={() => setOpen(!open)}
          >
            {open ? <X /> : <Menu />}
          </button>
        </div>
        <div id="work-links" className={s.links} data-open={open}>
          <div className={s.eyebrow}>
            {admin ? "Operations" : "Service delivery"}
          </div>
          <nav aria-label="Workspace">
            {links.map(([Icon, name, path]) => (
              <NavLink key={path} end to={path} onClick={() => setOpen(false)}>
                <Icon />
                {name}
              </NavLink>
            ))}
          </nav>
          <div className={s.bottom}>
            <Link to="/">
              <Home />
              Citizen portal
            </Link>
            <form method="post" action="/logout?portal=react">
              <input type="hidden" name="csrf" value={data.csrf} />
              <button>
                <LogOut />
                Sign out
              </button>
            </form>
          </div>
        </div>
      </aside>
      <main tabIndex={-1} id="work-main">
        <header className={s.row}>
          <span>
            <ShieldCheck size={17} />
            {titles[role]}
          </span>
          <b>{data.username}</b>
        </header>
        <div className={s.body}>{children}</div>
      </main>
    </div>
  );
}
