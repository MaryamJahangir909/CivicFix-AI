from flask import g, Blueprint, jsonify, request, session

from backend.services.operations import operations

from backend.services.cases import STATUSES, lock_case, record_assignment, record_status
from backend.models import db, Complaint, Prediction, Assignment, StatusHistory, User, AssignmentScope

admin_bp = Blueprint("admin", __name__, url_prefix="/api/admin")


@admin_bp.route("/complaints", methods=["GET"])
def get_complaints():
    complaints = Complaint.query.order_by(
        Complaint.created_at.desc()
    ).all()

    results = []

    for complaint in complaints:
        prediction = complaint.prediction

        results.append({
            "id": complaint.id,
            "reference_number": complaint.reference_number,
            "complaint_type": complaint.complaint_type,
            "descriptor": complaint.descriptor,
            "location_type": complaint.location_type,
            "borough": complaint.borough,
            "status": complaint.status,
            "created_at": complaint.created_at.isoformat(),
            "prediction": {
                "status": prediction.prediction_status,
                "recommended_agency": prediction.recommended_agency
            } if prediction else None
        })

    return jsonify({
        "total": len(results),
        "complaints": results
    }), 200

@admin_bp.route("/complaints/<int:complaint_id>/assign", methods=["PATCH"])
def assign_complaint(complaint_id):
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Valid JSON is required."}), 400

    agency = data.get("agency")

    if not isinstance(agency, str) or not agency.strip():
        return jsonify({"error": "Agency is required."}), 400

    complaint = lock_case(complaint_id)

    if complaint is None:
        return jsonify({"error": "Complaint not found."}), 404

    agency = agency.strip().upper()
    if len(agency) > 50 or not agency.isprintable():
        return jsonify(error="Enter a valid agency of up to 50 characters."), 400

    try:
        record_assignment(complaint, g.admin, agency)
        db.session.commit()

        return jsonify({
            "message": "Agency assigned successfully.",
            "complaint_id": complaint.id,
            "assigned_agency": agency
        }), 200

    except Exception:
        db.session.rollback()
        return jsonify({"error": "Assignment failed."}), 500

@admin_bp.route("/complaints/<int:complaint_id>/status", methods=["PATCH"])
def update_complaint_status(complaint_id):
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Valid JSON is required."}), 400

    new_status = data.get("status")

    if not isinstance(new_status, str):
        return jsonify({"error": "Status must be a string."}), 400

    new_status = new_status.strip().lower()

    if new_status not in STATUSES:
        return jsonify({"error": "Invalid status."}), 400

    complaint = lock_case(complaint_id)

    if complaint is None:
        return jsonify({"error": "Complaint not found."}), 404

    note = data.get("note")
    if note is not None and (not isinstance(note, str) or len(note) > 4000 or "\x00" in note):
        return jsonify(error="Enter a text note of up to 4000 characters."), 400
    old_status = complaint.status

    try:
        record_status(complaint, g.admin, new_status, data.get("note"))
        db.session.commit()

        return jsonify({
            "message": "Complaint status updated successfully.",
            "complaint_id": complaint.id,
            "old_status": old_status,
            "new_status": new_status
        }), 200

    except Exception:
        db.session.rollback()
        return jsonify({"error": "Status update failed."}), 500

@admin_bp.route("/complaints/<int:complaint_id>/history", methods=["GET"])
def get_complaint_history(complaint_id):
    complaint = db.session.get(Complaint, complaint_id)

    if complaint is None:
        return jsonify({"error": "Complaint not found."}), 404

    from sqlalchemy.orm import aliased

    worker = aliased(User)
    history_records = db.session.execute(
        db.select(StatusHistory, User.username)
        .outerjoin(User, User.id == StatusHistory.changed_by)
        .where(StatusHistory.complaint_id == complaint.id)
        .order_by(StatusHistory.changed_at, StatusHistory.id)
    ).all()
    assignment_records = db.session.execute(
        db.select(Assignment, User.username, worker.username)
        .outerjoin(User, User.id == Assignment.assigned_by)
        .outerjoin(AssignmentScope, AssignmentScope.assignment_id == Assignment.id)
        .outerjoin(worker, worker.id == AssignmentScope.staff_id)
        .where(Assignment.complaint_id == complaint.id)
        .order_by(Assignment.assigned_at, Assignment.id)
    ).all()

    return jsonify({
        "complaint_id": complaint.id,
        "reference_number": complaint.reference_number,
        "current_status": complaint.status,
        "description": complaint.description,
        "descriptor": complaint.descriptor,
        "location_type": complaint.location_type,
        "model_version": complaint.prediction.model_version if complaint.prediction else None,
        "routing": {
            "reason": complaint.prediction.decision_reason,
            "score": complaint.prediction.model_score,
            "threshold": complaint.prediction.score_threshold,
            "status": complaint.prediction.prediction_status,
            "agency": complaint.prediction.recommended_agency,
        } if complaint.prediction else None,
        "status_history": [
            {
                "old_status": item.old_status,
                "new_status": item.new_status,
                "changed_by": actor,
                "note": item.note,
                "changed_at": item.changed_at.isoformat()
            }
            for item, actor in history_records
        ],
        "assignments": [
            {
                "assigned_by": actor,
                "assigned_to": member,
                "agency": item.agency,
                "assigned_at": item.assigned_at.isoformat()
            }
            for item, actor, member in assignment_records
        ]
    }), 200

@admin_bp.route("/dashboard", methods=["GET"])
def admin_dashboard():
    total_complaints = Complaint.query.count()

    status_counts = db.session.query(
        Complaint.status,
        db.func.count(Complaint.id)
    ).group_by(Complaint.status).all()

    agency_counts = db.session.query(
        Prediction.recommended_agency,
        db.func.count(Prediction.id)
    ).filter(
        Prediction.recommended_agency.isnot(None)
    ).group_by(Prediction.recommended_agency).all()

    human_review_count = Prediction.query.filter_by(
        prediction_status="human_review"
    ).count()

    return jsonify({
        "total_complaints": total_complaints,
        "complaints_by_status": {
            status: count for status, count in status_counts
        },
        "complaints_by_predicted_agency": {
            agency: count for agency, count in agency_counts
        },
        "human_review_count": human_review_count
    }), 200


@admin_bp.get("/operations")
def operations_overview():
    try:
        result = operations(request.args)
    except ValueError:
        return jsonify(error="Check the dashboard filters and page number."), 400
    return jsonify(**result, username=g.admin.username, csrf=session["csrf"])
