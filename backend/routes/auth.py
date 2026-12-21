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
        api = request.blueprint == "admin"
        if not api and request.endpoint != "admin_dashboard":
            return
        uid = session.get("uid")
        user = db.session.scalar(identity_query().where(User.id == uid)) if uid else None
        if not user or user.role != "system_admin" or not eligible(user):
            session.clear()
            if api:
                return jsonify(error="Administrator sign-in required."), 401
            return redirect("/login")
        if request.method not in ("GET", "HEAD", "OPTIONS") and not valid_token():
            return jsonify(error="Invalid request token. Reload the dashboard."), 403
        g.admin = user

    @app.after_request
    def protect_responses(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        if request.endpoint == "admin_dashboard" or request.blueprint in ("admin", "auth"):
            response.headers["Cache-Control"] = "no-store"
        return response


@auth.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        session.setdefault("csrf", secrets.token_urlsafe(32))
        return render_template("login.html")
    request.max_content_length = 8192
    if not valid_token():
        return "Expired form. Reload the sign-in page.", 403
    if not allow_attempt():
        return render_template("login.html", error="Try again in a minute."), 429
    user = authenticate(request.form.get("username"), request.form.get("password"))
    if not user or user.role != "system_admin":
        return render_template("login.html", error="Sign-in failed. Check your details and access."), 401
    session.clear()
    session.permanent = True
    session.update(uid=user.id, csrf=secrets.token_urlsafe(32))
    return redirect("/admin", 303)


@auth.post("/logout")
def logout():
    if not valid_token():
        return "Invalid request token.", 403
    session.clear()
    return redirect("/login", 303)
