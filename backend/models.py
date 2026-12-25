from datetime import datetime, timezone

from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


def utc_now():
    return datetime.now(timezone.utc)


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="citizen")
    created_at = db.Column(db.DateTime(timezone=True), default=utc_now)


class Complaint(db.Model):
    __tablename__ = "complaints"
    __table_args__ = (db.Index("ix_complaints_timeline", "status", "created_at"),)

    id = db.Column(db.Integer, primary_key=True)
    reference_number = db.Column(db.String(30), unique=True, nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)

    complaint_type = db.Column(db.String(150), nullable=False)
    descriptor = db.Column(db.String(255))
    location_type = db.Column(db.String(100))
    borough = db.Column(db.String(100))
    description = db.Column(db.Text)

    status = db.Column(db.String(30), nullable=False, default="submitted")
    created_at = db.Column(db.DateTime(timezone=True), default=utc_now)

    user = db.relationship("User", backref="complaints")


class Prediction(db.Model):
    __tablename__ = "predictions"

    id = db.Column(db.Integer, primary_key=True)
    complaint_id = db.Column(
        db.Integer,
        db.ForeignKey("complaints.id"),
        nullable=False,
        unique=True
    )

    recommended_agency = db.Column(db.String(50))
    prediction_status = db.Column(db.String(30), nullable=False)
    model_version = db.Column(db.String(50))
    decision_reason = db.Column(db.String(40))
    model_score = db.Column(db.Float, db.CheckConstraint("model_score BETWEEN 0 AND 1"))
    score_threshold = db.Column(db.Float, db.CheckConstraint("score_threshold BETWEEN 0 AND 1"))
    created_at = db.Column(db.DateTime(timezone=True), default=utc_now)

    complaint = db.relationship(
        "Complaint",
        backref=db.backref("prediction", uselist=False)
    )


class Assignment(db.Model):
    __tablename__ = "assignments"
    __table_args__ = (db.Index("ix_assignments_timeline", "complaint_id", "assigned_at", "id"),)

    id = db.Column(db.Integer, primary_key=True)
    complaint_id = db.Column(
        db.Integer,
        db.ForeignKey("complaints.id"),
        nullable=False
    )

    agency = db.Column(db.String(50), nullable=False)
    assigned_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    assigned_at = db.Column(db.DateTime(timezone=True), default=utc_now)

    complaint = db.relationship("Complaint", backref="assignments")
    admin = db.relationship("User")


class StatusHistory(db.Model):
    __tablename__ = "status_history"
    __table_args__ = (db.Index("ix_status_history_timeline", "complaint_id", "changed_at", "id"),)

    id = db.Column(db.Integer, primary_key=True)
    complaint_id = db.Column(
        db.Integer,
        db.ForeignKey("complaints.id"),
        nullable=False
    )

    old_status = db.Column(db.String(30))
    new_status = db.Column(db.String(30), nullable=False)
    changed_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    changed_at = db.Column(db.DateTime(timezone=True), default=utc_now)
    note = db.Column(db.Text)

    complaint = db.relationship("Complaint", backref="status_history")
    user = db.relationship("User")


class Department(db.Model):
    __tablename__ = "departments"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(50), nullable=False, unique=True)
    name = db.Column(db.String(150), nullable=False)
    active = db.Column(db.Boolean, nullable=False, server_default=db.true())


class StaffAccess(db.Model):
    """Explicit staff enrollment, separate from the historical user record."""
    __tablename__ = "staff_access"

    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), primary_key=True)
    department_id = db.Column(
        db.Integer, db.ForeignKey("departments.id"), index=True
    )
    enabled = db.Column(db.Boolean, nullable=False, server_default=db.false())

    user = db.relationship("User", backref=db.backref("staff_access", uselist=False))
    department = db.relationship("Department")


class AssignmentScope(db.Model):
    """Only explicitly routed assignments confer access to a team."""
    __tablename__ = "assignment_scope"
    assignment_id = db.Column(db.Integer, db.ForeignKey("assignments.id"), primary_key=True)
    department_id = db.Column(db.Integer, db.ForeignKey("departments.id"), nullable=False, index=True)
    staff_id = db.Column(db.Integer, db.ForeignKey("staff_access.user_id"), index=True)
