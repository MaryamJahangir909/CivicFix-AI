"""System administrator access for the existing, unscoped dashboard."""
import secrets
from collections import deque
from threading import Lock
from time import monotonic

from flask import Blueprint, current_app, g, jsonify, redirect, render_template, request, session

from backend.services.identity import authenticate, eligible, identity_query
from backend.models import User, db

auth = Blueprint("auth", __name__)


def valid_token():
    sent = request.headers.get("X-CSRF-Token") or request.form.get("csrf", "")
    expected = session.get("csrf")
    return expected and sent.isascii() and secrets.compare_digest(expected, sent)


def allow_attempt():
    # Local demo only. Use shared rate limits before deploying multiple workers.
    attempts, lock = current_app.extensions["login_attempts"]
    with lock:
        now = monotonic()
        while attempts and attempts[0] <= now - 60:
            attempts.popleft()
        if len(attempts) >= 10:
            return False
        attempts.append(now)
        return True


def install_auth(app):
    app.extensions["login_attempts"] = (deque(), Lock())
    app.register_blueprint(auth)

    @app.before_request
    def protect_workspace():
        api = request.blueprint in ("admin", "team_api")
        team = request.blueprint in ("team", "team_api")
        if not api and not team and request.endpoint != "admin_dashboard":
            return
        uid = session.get("uid")
        user = db.session.scalar(identity_query().where(User.id == uid)) if uid else None
        if not eligible(user):
            session.clear()
            if api:
                return jsonify(error="Staff sign-in required."), 401
            return redirect("/login")
        if not team and user.role != "system_admin":
            return jsonify(error="System administrator required."), 403
        if request.method not in ("GET", "HEAD", "OPTIONS") and not valid_token():
            return jsonify(error="Invalid request token. Reload the dashboard."), 403
        g.admin = user

    @app.after_request
    def protect_responses(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        if request.endpoint == "admin_dashboard" or request.blueprint in ("admin", "auth", "team", "team_api"):
            response.headers["Cache-Control"] = "no-store"
        return response


def sign_in_error(message, status):
    if request.path == "/api/v1/session":
        return jsonify(error=message), status
    return render_template("login.html", error=message), status


@auth.route("/api/v1/session", methods=["GET", "POST"])
@auth.route("/login", methods=["GET", "POST"])
def login():
    portal = request.path == "/api/v1/session"
    if request.method == "GET":
        if portal:
            uid = session.get("uid")
            user = db.session.scalar(identity_query().where(User.id == uid)) if uid else None
            if not eligible(user):
                if uid:
                    session.clear()
                user = None
            return jsonify(csrf=session.setdefault("csrf", secrets.token_urlsafe(32)),
                           role=user.role if user else None,
                           username=user.username if user else None)
        session.setdefault("csrf", secrets.token_urlsafe(32))
        return render_template("login.html")
    request.max_content_length = 8192
    if not valid_token():
        return sign_in_error("Expired form. Reload the sign-in page.", 403)
    if not allow_attempt():
        return sign_in_error("Try again in a minute.", 429)
    user = authenticate(request.form.get("username"), request.form.get("password"))
    team_login = request.form.get("workspace") == "team"
    roles = {"staff", "department_admin"} if team_login else {"system_admin"}
    if not user or (not portal and user.role not in roles):
        return sign_in_error("Sign-in failed. Check your details and access.", 401)
    session.clear()
    session.permanent = True
    session.update(uid=user.id, csrf=secrets.token_urlsafe(32))
    if portal:
        return jsonify(role=user.role, username=user.username, csrf=session["csrf"])
    destination = "/operations" if request.args.get("portal") == "react" else "/admin"
    return redirect("/team" if team_login else destination, 303)


@auth.post("/logout")
def logout():
    if not valid_token():
        return "Invalid request token.", 403
    session.clear()
    return redirect("/login?portal=react" if request.args.get("portal") == "react" else "/login", 303)
