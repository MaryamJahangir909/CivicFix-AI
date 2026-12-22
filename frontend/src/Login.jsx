import React, { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  ArrowLeft,
  ArrowRight,
  Eye,
  EyeOff,
  LockKeyhole,
  ShieldCheck,
  UserRound,
} from "lucide-react";
import City from "./City";
import s from "./login.module.css";

export const destination = (role) =>
  role === "system_admin" ? "/operations" : "/team";

async function session(form) {
  const result = await fetch("/api/v1/session", {
    cache: "no-store",
    ...(form ? { method: "POST", body: form } : {}),
  });
  if (!result.headers.get("content-type")?.includes("application/json"))
    throw new Error(
      "Cannot reach the sign-in service. Check that Flask is running.",
    );
  const data = await result.json();
  if (!result.ok)
    throw new Error(data.error || "Unable to sign in. Try again.");
  return data;
}

export function PortalLink({ className }) {
  const [role, setRole] = useState(null);
  useEffect(() => {
    let active = true;
    session()
      .then((data) => {
        if (active) setRole(data.role);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);
  return (
    <Link className={className} to={role ? destination(role) : "/login"}>
      {role ? "My workspace" : "Staff sign in"} <ArrowRight />
    </Link>
  );
}

export default function Login() {
  const navigate = useNavigate();
  const [token, setToken] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [visible, setVisible] = useState(false);
  useEffect(() => {
    document.title = "Staff sign-in | Civnava";
    let active = true;
    session()
      .then((data) => {
        if (!active) return;
        if (data.role) navigate(destination(data.role), { replace: true });
        else setToken(data.csrf);
      })
      .catch(() => {
        if (active)
          setError(
            "Could not start a session. Check the connection and reload.",
          );
      });
    return () => {
      active = false;
    };
  }, [navigate]);
  async function submit(e) {
    e.preventDefault();
    if (!token || busy) return;
    const form = new FormData(e.currentTarget);
    form.set("csrf", token);
    setError("");
    setBusy(true);
    try {
      const data = await session(form);
      navigate(destination(data.role), { replace: true });
    } catch (e) {
      setError(e.message);
      setBusy(false);
    }
  }
  return (
    <main className={s.login}>
      <section className={s.scene}>
        <Link className={s.brand} to="/">
          <img src="/civnava.svg" alt="" width="43" />
          Civnava
        </Link>
        <div className={s.copy}>
          <span>Service operations</span>
          <h2>
            One city.
            <br />
            One connected team.
          </h2>
          <p>
            Review requests, coordinate handoffs and keep residents informed.
          </p>
        </div>
        <div className={s.art}>
          <City />
        </div>
      </section>
      <section className={s.right}>
        <Link to="/" className={s.back}>
          <ArrowLeft size={17} />
          Citizen portal
        </Link>
        <form onSubmit={submit} method="post">
          <div className={s.symbol}>
            <ShieldCheck size={27} />
          </div>
          <h1>Staff sign in</h1>
          <p>
            Use your Civnava account. Your role determines which workspace
            opens.
          </p>
          <label htmlFor="username">Username</label>
          <div className={s.field}>
            <UserRound />
            <input
              id="username"
              name="username"
              autoComplete="username"
              required
              maxLength={80}
              placeholder="Enter your username"
            />
          </div>
          <label htmlFor="password">Password</label>
          <div className={s.field}>
            <LockKeyhole />
            <input
              id="password"
              name="password"
              type={visible ? "text" : "password"}
              autoComplete="current-password"
              required
              maxLength={256}
              placeholder="Enter your password"
            />
            <button
              type="button"
              aria-label={visible ? "Hide password" : "Show password"}
              onClick={() => setVisible(!visible)}
            >
              {visible ? <EyeOff /> : <Eye />}
            </button>
          </div>
          {error && (
            <p role="alert">
              {error} {!token && <a href="/login">Reload</a>}
            </p>
          )}
          <button className={s.submit} disabled={!token || busy}>
            {busy ? "Signing in…" : "Sign in"}
            <ArrowRight size={19} />
          </button>
          <p className={s.help}>
            Need access? Contact your system administrator.
          </p>
        </form>
      </section>
    </main>
  );
}
