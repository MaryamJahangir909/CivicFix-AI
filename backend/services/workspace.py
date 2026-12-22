"""Filter and paginate only the requests visible to the signed-in actor."""
from datetime import timezone

from werkzeug.exceptions import BadRequest

from backend.models import AssignmentScope, Complaint, db
from backend.services.cases import STATUSES, latest_assignment_id, team_cases

PAGE_SIZE = 12


def queue_page(actor, args):
    if actor.role == "system_admin":
        query = (db.select(Complaint, AssignmentScope)
                 .outerjoin(AssignmentScope, AssignmentScope.assignment_id == latest_assignment_id()))
    else:
        query = team_cases(actor)

    term = args.get("q", "").strip()
    status = args.get("status", "")
    try:
        page = int(args.get("page", "1"))
    except ValueError as exc:
        raise BadRequest() from exc
    if (not 1 <= page <= 1000000 or len(term) > 150 or not term.isprintable()
            or status not in ("", "open", "closed", "waiting", *STATUSES)):
        raise BadRequest()

    if term:
        query = query.where(Complaint.complaint_type.icontains(term, autoescape=True)
                            | Complaint.reference_number.icontains(term, autoescape=True))
    rows = query.subquery()
    closed = rows.c.status.in_(("resolved", "rejected"))
    waiting = (rows.c.department_id if actor.role == "system_admin" else rows.c.staff_id).is_(None)
    counts = db.session.execute(db.select(
        db.func.count(rows.c.id), db.func.count().filter(~closed),
        db.func.count().filter(~closed, waiting)
    )).one()
    if status in ("open", "waiting"):
        query = query.where(Complaint.status.notin_(("resolved", "rejected")))
        if status == "waiting":
            field = AssignmentScope.department_id if actor.role == "system_admin" else AssignmentScope.staff_id
            query = query.where(field.is_(None))
    elif status == "closed":
        query = query.where(Complaint.status.in_(("resolved", "rejected")))
    elif status:
        query = query.where(Complaint.status == status)

    total = db.session.scalar(db.select(db.func.count()).select_from(query.subquery()))
    page = min(page, max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE))
    cases = db.session.execute(query.order_by(Complaint.created_at.desc(), Complaint.id.desc())
                               .offset((page - 1) * PAGE_SIZE).limit(PAGE_SIZE))
    result = []
    for case, scope in cases:
        at = case.created_at
        if at and not at.tzinfo:
            at = at.replace(tzinfo=timezone.utc)
        result.append(dict(id=case.id, reference_number=case.reference_number,
                           complaint_type=case.complaint_type, status=case.status,
                           created_at=at.isoformat() if at else None,
                           description=case.description, descriptor=case.descriptor,
                           location_type=case.location_type, borough=case.borough,
                           department_id=scope.department_id if scope else None,
                           staff_id=scope.staff_id if scope else None))
    return dict(requests=result, total=total, page=page, page_size=PAGE_SIZE,
                counts=dict(all=counts[0], open=counts[1], waiting=counts[2],
                            closed=counts[0] - counts[1]))
