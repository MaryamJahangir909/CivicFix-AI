"""Read models for the system administrator. Each request contributes at most one row."""
from datetime import datetime, timedelta, timezone

from sqlalchemy import case, extract, func, select

from backend.models import (Assignment, AssignmentScope, Complaint, Department,
                            Prediction, StatusHistory, User, db)
from backend.services.cases import STATUSES, latest_assignment_id

PAGE_SIZE = 10


def operations(args):
    period = args.get("days", "all")
    status = args.get("status", "")
    queue = args.get("queue", "")
    term = args.get("q", "").strip()
    category = args.get("category", "")
    department = args.get("department", "")
    page = int(args.get("page", "1"))
    if (not 1 <= page <= 1000000 or period not in ("all", "7", "30", "90")
            or status not in ("", *STATUSES)
            or queue not in ("", "review", "unassigned", "pending")
            or any(len(v) > limit or not v.isprintable() for v, limit in
                   [(term, 150), (category, 150), (department, 50)])):
        raise ValueError

    query = (select(Complaint.id, Complaint.reference_number, Complaint.created_at,
                    Complaint.complaint_type, Complaint.borough, Complaint.status,
                    Prediction.prediction_status, Prediction.recommended_agency,
                    Prediction.decision_reason, Prediction.model_version,
                    Assignment.agency, Department.code.label("department"),
                    User.username.label("worker"))
             .select_from(Complaint)
             .outerjoin(Prediction, Prediction.complaint_id == Complaint.id)
             .outerjoin(Assignment, Assignment.id == latest_assignment_id())
             .outerjoin(AssignmentScope, AssignmentScope.assignment_id == Assignment.id)
             .outerjoin(Department, Department.id == AssignmentScope.department_id)
             .outerjoin(User, User.id == AssignmentScope.staff_id))
    if period != "all":
        today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        query = query.where(Complaint.created_at.between(
            today - timedelta(days=int(period) - 1), today + timedelta(days=1, microseconds=-1)))
    if status:
        query = query.where(Complaint.status == status)
    if category:
        query = query.where(Complaint.complaint_type == category)
    if department:
        query = query.where(Department.code == department)
    if term:
        query = query.where(Complaint.reference_number.icontains(term, autoescape=True)
                            | Complaint.complaint_type.icontains(term, autoescape=True))
    if queue == "review":
        query = query.where(Prediction.prediction_status == "human_review")
    elif queue == "pending":
        query = query.where(Complaint.status.in_(["submitted", "under_review"]))
    elif queue == "unassigned":
        query = query.where(Assignment.id.is_(None), Complaint.status.notin_(["resolved", "rejected"]))

    rows = query.subquery()
    c = rows.c
    active = c.status.notin_(["resolved", "rejected"])
    total, review, unassigned = db.session.execute(select(
        func.count(c.id), func.count().filter(c.prediction_status == "human_review"),
        func.count().filter(active, c.agency.is_(None))
    )).one()

    def counts(column, condition=True):
        return dict(db.session.execute(select(column, func.count(c.id))
                    .where(condition).group_by(column).order_by(func.count(c.id).desc(), column)).all())

    # Normalize PostgreSQL timestamps to UTC before grouping, irrespective of server timezone.
    if db.engine.dialect.name == "postgresql":
        month = func.to_char(func.timezone("UTC", c.created_at), "YYYY-MM")
    else:
        month = func.strftime("%Y-%m", c.created_at)
    months = db.session.execute(select(month, func.count(c.id)).where(c.created_at.is_not(None))
                                .group_by(month).order_by(month.desc()).limit(6)).all()
    labels = func.coalesce(c.department, 'Agency · ' + c.agency, 'Unassigned')
    cases = db.session.execute(select(rows).order_by(c.created_at.desc(), c.id.desc())
                               .offset((page - 1) * PAGE_SIZE).limit(PAGE_SIZE)).mappings()
    records = []
    for row in cases:
        at = row.created_at
        if at and not at.tzinfo:
            at = at.replace(tzinfo=timezone.utc)
        records.append({**row, "created_at": at.isoformat() if at else None})
    departments = db.session.scalars(select(Department).order_by(Department.code))
    return dict(
        insights=performance(rows, active, counts) if args.get("insights") == "1" else None,
        total=total, review=review, unassigned=unassigned, page=page, page_size=PAGE_SIZE,
        statuses=counts(c.status), workload=counts(labels, active),
        boroughs=counts(func.coalesce(func.nullif(c.borough, ""), "Unspecified")),
        months=[dict(month=m, count=n) for m, n in reversed(months)],
        categories=db.session.scalars(select(Complaint.complaint_type).distinct()
                                      .order_by(Complaint.complaint_type)).all(),
        departments=[dict(id=d.id, code=d.code, name=d.name, active=d.active) for d in departments],
        requests=records, status_options=list(STATUSES)
    )


def performance(rows, active, counts):
    """Measure elapsed time for the filtered submission cohort, including all pages."""
    c = rows.c
    now = datetime.now(timezone.utc)
    age = case(
        (c.created_at.is_(None) | (c.created_at > now), "unknown"),
        (c.created_at > now - timedelta(days=1), "today"),
        (c.created_at > now - timedelta(days=7), "week"),
        (c.created_at > now - timedelta(days=30), "month"),
        else_="older",
    )
    latest = (select(StatusHistory.complaint_id,
                     func.max(StatusHistory.changed_at).label("ended"))
              .where(StatusHistory.new_status == "resolved")
              .group_by(StatusHistory.complaint_id).subquery())
    end = latest.c.ended
    if db.engine.dialect.name == "postgresql":
        seconds = extract("epoch", end - c.created_at)
    else:
        seconds = (func.julianday(end) - func.julianday(c.created_at)) * 86400
    sample, mean = db.session.execute(
        select(func.count(seconds), func.avg(seconds))
        .select_from(rows.join(latest, latest.c.complaint_id == c.id))
        .where(c.status == "resolved", end >= c.created_at, end <= now)
    ).one()
    # Keep unknown outcomes separate from both suggestions and reviews.
    releases = db.session.execute(
        select(c.model_version, func.count(c.id).label("total"),
               func.count().filter(c.prediction_status == "predicted",
                                   c.recommended_agency.is_not(None)).label("suggested"),
               func.count().filter(c.prediction_status == "human_review").label("reviewed"),
               func.count().filter(c.decision_reason == "model_unavailable").label("unavailable"))
        .group_by(c.model_version).order_by(func.count(c.id).desc(), c.model_version)
    ).mappings()
    routing = dict(
        versions=[dict(row) for row in releases],
        review_reasons=counts(func.coalesce(c.decision_reason, "not_recorded"),
                              c.prediction_status == "human_review"),
    )
    return dict(as_of=now.isoformat(), age=counts(age, active), routing=routing,
                categories=counts(c.complaint_type), measured=sample,
                mean_seconds=round(float(mean)) if sample else None)
