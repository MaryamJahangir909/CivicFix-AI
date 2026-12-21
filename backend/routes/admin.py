from flask import g, Blueprint, jsonify, request

from backend.models import db, Complaint, Prediction, Assignment, StatusHistory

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

    complaint = db.session.get(Complaint, complaint_id)

    if complaint is None:
        return jsonify({"error": "Complaint not found."}), 404

    agency = agency.strip().upper()

    try:
        assignment = Assignment(
            assigned_by=g.admin.id,
            complaint_id=complaint.id,
            agency=agency
        )

        db.session.add(assignment)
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

    allowed_statuses = {
        "submitted",
        "under_review",
        "in_progress",
        "resolved",
        "rejected"
    }

    if not isinstance(new_status, str):
        return jsonify({"error": "Status must be a string."}), 400

    new_status = new_status.strip().lower()

    if new_status not in allowed_statuses:
        return jsonify({"error": "Invalid status."}), 400

    complaint = db.session.get(Complaint, complaint_id)

    if complaint is None:
        return jsonify({"error": "Complaint not found."}), 404

    old_status = complaint.status

    try:
        complaint.status = new_status

        history = StatusHistory(
            changed_by=g.admin.id,
            complaint_id=complaint.id,
            old_status=old_status,
            new_status=new_status,
            note=data.get("note")
        )

        db.session.add(history)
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

    history_records = StatusHistory.query.filter_by(
        complaint_id=complaint.id
    ).order_by(StatusHistory.changed_at.asc()).all()

    assignment_records = Assignment.query.filter_by(
        complaint_id=complaint.id
    ).order_by(Assignment.assigned_at.asc()).all()

    return jsonify({
        "complaint_id": complaint.id,
        "reference_number": complaint.reference_number,
        "current_status": complaint.status,
        "status_history": [
            {
                "old_status": item.old_status,
                "new_status": item.new_status,
                "note": item.note,
                "changed_at": item.changed_at.isoformat()
            }
            for item in history_records
        ],
        "assignments": [
            {
                "agency": item.agency,
                "assigned_at": item.assigned_at.isoformat()
            }
            for item in assignment_records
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
