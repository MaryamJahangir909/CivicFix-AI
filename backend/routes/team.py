"""Explicit team routing. Never use free-text agency labels for authorization."""
import re

from flask import Blueprint, abort, flash, g, redirect, render_template, request, session
from sqlalchemy.exc import IntegrityError
from werkzeug.exceptions import HTTPException

from backend.services.workspace import queue_page

from backend.models import AssignmentScope, Complaint, Department, StaffAccess, User, db
from backend.services.cases import (STATUSES, latest_assignment_id, lock_case,
                                    record_assignment, record_status, team_cases)

team = Blueprint("team", __name__, url_prefix="/team")
team_api = Blueprint("team_api", __name__, url_prefix="/api/v1/team")


@team_api.errorhandler(HTTPException)
def api_error(error):
    messages = {400: "Check the selection and try again.",
                403: "This action is unavailable for your role.",
                404: "This request is no longer in your queue.",
                409: "Department code already in use."}
    return {"error": messages.get(error.code, "Request failed.")}, error.code


@team_api.get("")
def workspace():
    actor = g.admin
    access = actor.staff_access
    lead = actor.role == "department_admin"
    system = actor.role == "system_admin"
    departments = db.session.scalars(db.select(Department).order_by(Department.code)) if system else []
    employees = db.session.execute(members(access.department_id)).mappings() if lead else []
    return dict(
        role=actor.role, username=actor.username, csrf=session["csrf"],
        department=None if system else access.department.name,
        departments=[dict(id=d.id, code=d.code, name=d.name, active=d.active) for d in departments],
        employees=[dict(e) for e in employees], statuses=STATUSES,
        **queue_page(actor, request.args),
    )


def members(department_id):
    return (db.select(User.id, User.username)
            .join(StaffAccess, StaffAccess.user_id == User.id)
            .where(StaffAccess.department_id == department_id, StaffAccess.enabled.is_(True),
                   User.role == "staff").order_by(User.username))


@team.get("")
def queue():
    actor = g.admin
    departments, employees = [], []
    if actor.role == "system_admin":
        departments = db.session.scalars(db.select(Department).order_by(Department.code)).all()
        cases = db.session.execute(
            db.select(Complaint, AssignmentScope)
            .outerjoin(AssignmentScope, AssignmentScope.assignment_id == latest_assignment_id())
            .order_by(Complaint.id.desc())
        ).all()
    else:
        cases = db.session.execute(team_cases(actor).order_by(Complaint.id.desc())).all()
        if actor.role == "department_admin":
            employees = db.session.execute(members(actor.staff_access.department_id)).all()
    return render_template("team.html", cases=cases, departments=departments,
                           employees=employees, statuses=STATUSES,
                           codes={d.id: d.code for d in departments})


@team_api.post("/departments")
@team.post("/departments")
def manage():
    if g.admin.role != "system_admin":
        abort(403)
    code = request.form.get("code", "").strip().upper()
    name = request.form.get("name", "").strip()
    if not re.fullmatch(r"[A-Z][A-Z0-9_-]{1,49}", code) or not 1 <= len(name) <= 150 or not name.isprintable():
        if request.blueprint == "team_api":
            abort(400)
        return "Enter a valid department code and name.", 400
    db.session.add(Department(code=code, name=name))
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        if request.blueprint == "team_api":
            abort(409)
        return "Department code already in use.", 409
    if request.blueprint == "team_api":
        return {"message": f"Created {code}."}, 201
    flash("Department created.")
    return redirect("/team", 303)


@team_api.post("/cases/<int:case_id>")
@team.post("/cases/<int:case_id>")
def decide(case_id):
    actor = g.admin
    action = request.form.get("action")
    if actor.role == "system_admin":
        department = db.session.get(Department, request.form.get("department", 0, type=int))
        if action != "route" or not department or not department.active:
            abort(400)
        case = lock_case(case_id)
        if not case:
            abort(404)
        changed = record_assignment(case, actor, department.code, department)
        message = f"Routed to {department.code}." if changed else f"Already routed to {department.code}."
    else:
        # Check visibility before locking, then recheck after any concurrent handoff.
        visible = team_cases(actor).where(Complaint.id == case_id)
        if not db.session.execute(visible).first():
            abort(404)
        case = lock_case(case_id)
        if not case or not db.session.execute(visible).first():
            abort(404)
        if action == "delegate":
            if actor.role != "department_admin":
                abort(403)
            department = actor.staff_access.department
            member = request.form.get("member", type=int)
            username = db.session.scalar(members(department.id).where(User.id == member)
                                         .with_only_columns(User.username))
            if not username:
                abort(400)
            changed = record_assignment(case, actor, department.code, department, member)
            message = f"Assigned to {username}." if changed else f"Already assigned to {username}."
        elif action == "status":
            status = request.form.get("status")
            if status not in STATUSES:
                abort(400)
            record_status(case, actor, status)
            message = f"Status updated to {status.replace('_', ' ')}."
        else:
            abort(400)
    db.session.commit()
    if request.blueprint == "team_api" or request.accept_mimetypes.best == "application/json":
        return {"message": message}
    flash(message)
    return redirect("/team", 303)
