import secrets
from datetime import datetime, timezone

from flask import Flask, request, jsonify, render_template
from backend.routes.auth import install_auth
from flask_migrate import Migrate

from backend.config import INSTANCE_DIR, development_config
from backend.models import db, Complaint, Prediction
from backend.predictor import predict_agency
from backend.routes.admin import admin_bp
from backend.routes.team import team


def create_app(overrides=None):
    app = Flask(__name__)
    app.config.from_mapping(development_config())
    app.config.update(overrides or {})

    uri = app.config["SQLALCHEMY_DATABASE_URI"]
    if app.testing and not (overrides or {}).get("SQLALCHEMY_DATABASE_URI"):
        raise ValueError("Tests must specify a separate database URI")
    if uri.startswith("sqlite:") and not app.testing:
        INSTANCE_DIR.mkdir(parents=True, exist_ok=True)

    install_auth(app)
    app.register_blueprint(admin_bp)
    app.register_blueprint(team)
    db.init_app(app)
    Migrate(app, db)

    # Preserve local SQLite startup. Managed databases require migrations.
    if uri.startswith("sqlite:"):
        with app.app_context():
            db.create_all()

    @app.route("/", methods=["GET"])
    def home():
        return render_template("index.html")

    @app.route("/admin", methods=["GET"])
    def admin_dashboard():
        return render_template("admin.html")

    @app.route("/api/health", methods=["GET"])
    def health():
        return jsonify({
            "project": "CivicFix AI",
            "message": "CivicFix AI API is running.",
            "status": "active"
        })
    @app.route("/api/predict", methods=["POST"])
    def predict():
        data = request.get_json(silent=True)

        if not isinstance(data, dict):
            return jsonify({"error": "A valid JSON object is required."}), 400

        if not data.get("complaint_type"):
            return jsonify({"error": "complaint_type is required."}), 400

        try:
            return jsonify(predict_agency(data)), 200
        except Exception:
            app.logger.exception("Prediction failed")
            return jsonify({"error": "Prediction could not be completed."}), 500

    @app.route("/api/complaints", methods=["POST"])
    def submit_complaint():
        data = request.get_json(silent=True)

        if not isinstance(data, dict):
            return jsonify({"error": "A valid JSON object is required."}), 400

        complaint_type = data.get("complaint_type")

        if not isinstance(complaint_type, str) or not complaint_type.strip():
            return jsonify({"error": "complaint_type is required."}), 400

        try:
            result = predict_agency(data)

            reference = (
                "CF-"
                + datetime.now(timezone.utc).strftime("%Y%m%d")
                + "-"
                + secrets.token_hex(4).upper()
            )

            complaint = Complaint(
                reference_number=reference,
                complaint_type=complaint_type.strip().upper(),
                descriptor=data.get("descriptor"),
                location_type=data.get("location_type"),
                borough=data.get("borough"),
                description=data.get("description"),
                status="submitted"
            )

            db.session.add(complaint)
            db.session.flush()

            prediction = Prediction(
                complaint_id=complaint.id,
                recommended_agency=result["recommended_agency"],
                prediction_status=result["status"],
                model_version="civicfix_model_v1"
            )

            db.session.add(prediction)
            db.session.commit()

            return jsonify({
                "message": "Complaint submitted successfully.",
                "reference_number": reference,
                "complaint_id": complaint.id,
                "status": complaint.status,
                "prediction": result
            }), 201

        except Exception:
            db.session.rollback()
            app.logger.exception("Complaint submission failed")
            return jsonify({"error": "Complaint could not be submitted."}), 500

    @app.route("/api/complaints/track/<string:reference>", methods=["GET"])
    def track_complaint(reference):
        complaint = Complaint.query.filter_by(
            reference_number=reference.strip().upper()
        ).first()

        if complaint is None:
            return jsonify({"error": "Complaint not found."}), 404

        prediction = complaint.prediction

        return jsonify({
            "reference_number": complaint.reference_number,
            "complaint_type": complaint.complaint_type,
            "status": complaint.status,
            "created_at": complaint.created_at.isoformat(),
            "prediction": {
                "status": prediction.prediction_status,
                "recommended_agency": prediction.recommended_agency
            } if prediction else None
        }), 200

    return app


def __getattr__(name):
    # Preserve backend.app:app for WSGI without opening SQLite on factory import.
    if name == "app":
        global app
        app = create_app()
        return app
    raise AttributeError(name)


if __name__ == "__main__":
    create_app().run()
