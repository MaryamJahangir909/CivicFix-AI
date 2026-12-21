from backend.models import Assignment, AssignmentScope, Complaint, StatusHistory, db

STATUSES = ("submitted", "under_review", "in_progress", "resolved", "rejected")


def team_cases(actor):
    latest = (db.select(Assignment.id)
              .where(Assignment.complaint_id == Complaint.id)
              .order_by(Assignment.id.desc()).limit(1).correlate(Complaint).scalar_subquery())
    query = (db.select(Complaint, AssignmentScope)
             .join(AssignmentScope, AssignmentScope.assignment_id == latest)
             .where(AssignmentScope.department_id == actor.staff_access.department_id))
    if actor.role == "staff":
        return query.where(AssignmentScope.staff_id == actor.id)
    if actor.role != "department_admin":
        raise PermissionError("Team membership required")
    return query


def lock_case(case_id):
    # Serialize assignment changes and status decisions on the same parent row.
    return db.session.scalar(db.select(Complaint).filter_by(id=case_id).with_for_update())


def record_assignment(case, actor, agency, department=None, staff_id=None):
    assignment = Assignment(complaint_id=case.id, agency=agency, assigned_by=actor.id)
    db.session.add(assignment)
    if department:
        db.session.flush()
        db.session.add(AssignmentScope(assignment_id=assignment.id,
                                       department_id=department.id, staff_id=staff_id))


def record_status(case, actor, status, note=None):
    db.session.add(StatusHistory(complaint_id=case.id, changed_by=actor.id,
                                 old_status=case.status, new_status=status, note=note))
    case.status = status
