"""One implementation for the original portal and the v1 client."""
from flask import Blueprint, current_app, jsonify, request
from werkzeug.exceptions import RequestEntityTooLarge

from backend.models import db
from backend.services.citizens import public_prediction, public_record, submit, validated_fields

citizens = Blueprint("citizens", __name__)


@citizens.after_request
def private_response(response):
    response.headers["Cache-Control"] = "no-store"
    return response


@citizens.errorhandler(RequestEntityTooLarge)
def too_large(error):
    return jsonify(error="Request exceeds 64 KiB."), 413


@citizens.post("/predict")
@citizens.post("/complaints")
def intake():
    request.max_content_length = 65536
    try:
        fields = validated_fields(request.get_json(silent=True))
    except UnicodeError:
        return jsonify(error="Enter valid Unicode text."), 400
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    try:
        predict = current_app.extensions["predict_agency"]
        if request.path.endswith("/predict"):
            return jsonify(public_prediction(predict(fields)))
        return jsonify(submit(fields, predict)), 201
    except Exception as exc:
        db.session.rollback()
        current_app.logger.error("Citizen request failed (%s)", type(exc).__name__)
        return jsonify(error="Could not process this request. Please try again."), 500


@citizens.get("/complaints/track/<string:reference>")
def track(reference):
    reference = reference.strip().upper()
    if not reference.isascii() or len(reference) > 30 or not reference.isprintable():
        return jsonify(error="Invalid reference."), 400
    record = public_record(reference)
    if record is None:
        return jsonify(error="Complaint not found."), 404
    return jsonify(record)
