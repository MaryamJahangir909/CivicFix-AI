"""Public request fields and the complaint/prediction transaction."""
import secrets
from datetime import datetime, timezone

from backend.models import Complaint, Prediction, StatusHistory, db

LIMITS = {"complaint_type": 150, "descriptor": 255, "location_type": 100,
          "borough": 100, "description": 4000}


def validated_fields(data):
    if not isinstance(data, dict):
        raise ValueError("A valid JSON object is required.")
    fields = {}
    for name, limit in LIMITS.items():
        value = data.get(name)
        if value is None and name != "complaint_type":
            continue
        if not isinstance(value, str) or "\x00" in value:
            raise ValueError(f"Enter valid text for {name}.")
        value.encode("utf-8")
        value = value.strip()
        if name == "complaint_type":
            if not value:
                raise ValueError("Complaint type is required.")
            value = value.upper()
        if len(value) > limit:
            raise ValueError(f"Use at most {limit} characters for {name}.")
        fields[name] = value
    return fields


def public_prediction(result):
    return {key: result[key] for key in (
        "status", "recommended_agency", "reason", "message", "model_version"
    ) if key in result}


def submit(fields, predict):
    result = predict(fields)
    reference = f"CF-{datetime.now(timezone.utc):%Y%m%d}-{secrets.token_hex(9).upper()}"
    case = Complaint(reference_number=reference, status="submitted", **fields)
    db.session.add(case)
    db.session.flush()
    db.session.add(Prediction(
        complaint_id=case.id, recommended_agency=result["recommended_agency"],
        prediction_status=result["status"], model_version=result["model_version"],
        decision_reason=result.get("reason"), model_score=result.get("model_score"),
        score_threshold=result.get("score_threshold"),
    ))
    response = dict(message="Complaint submitted successfully.", complaint_id=case.id,
                    reference_number=reference, status=case.status, prediction=public_prediction(result))
    db.session.commit()
    return response


def public_record(reference):
    case = db.session.scalar(db.select(Complaint).filter_by(reference_number=reference))
    if case is None:
        return None
    prediction = case.prediction
    changes = db.session.execute(
        db.select(StatusHistory.new_status, StatusHistory.changed_at)
        .where(StatusHistory.complaint_id == case.id)
        .order_by(StatusHistory.changed_at, StatusHistory.id)
    )
    # Keep notes, actors, locations, and descriptions out of public tracking.
    return dict(
        reference_number=reference, complaint_type=case.complaint_type,
        status=case.status, created_at=case.created_at.isoformat(),
        prediction=dict(status=prediction.prediction_status,
                        recommended_agency=prediction.recommended_agency) if prediction else None,
        status_history=[dict(status=status, changed_at=at.isoformat() if at else None)
                        for status, at in changes],
    )
