"""Explicit team routing. Never use free-text agency labels for authorization."""
import re

from flask import Blueprint, abort, flash, g, redirect, render_template, request
from sqlalchemy.exc import IntegrityError

from backend.models import Complaint, Department, StaffAccess, User, db
from backend.services.cases import STATUSES, lock_case, record_assignment, record_status, team_cases

team = Blueprint("team", __name__, url_prefix="/team")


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
        cases = db.session.execute(db.select(Complaint, db.null()).order_by(Complaint.id.desc())).all()
    else:
        cases = db.session.execute(team_cases(actor).order_by(Complaint.id.desc())).all()
        if actor.role == "department_admin":
            employees = db.session.execute(members(actor.staff_access.department_id)).all()
    return render_template("team.html", cases=cases, departments=departments,
                           employees=employees, statuses=STATUSES)


@team.post("/departments")
def manage():
    if g.admin.role != "system_admin":
        abort(403)
    code = request.form.get("code", "").strip().upper()
    name = request.form.get("name", "").strip()
    if not re.fullmatch(r"[A-Z][A-Z0-9_-]{1,49}", code) or not 1 <= len(name) <= 150:
        return "Enter a valid department code and name.", 400
    db.session.add(Department(code=code, name=name))
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return "Department code already in use.", 409
    flash("Department created.")
    return redirect("/team", 303)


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
        record_assignment(case, actor, department.code, department)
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
            if not member or not db.session.scalar(members(department.id).where(User.id == member)):
                abort(400)
            record_assignment(case, actor, department.code, department, member)
        elif action == "status":
            status = request.form.get("status")
            if status not in STATUSES:
                abort(400)
            record_status(case, actor, status)
        else:
            abort(400)
    db.session.commit()
    flash("Request updated.")
    return redirect("/team", 303)
