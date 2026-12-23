from flask import Flask, jsonify, render_template
from backend.routes.auth import install_auth
from flask_migrate import Migrate

from backend.config import INSTANCE_DIR, development_config
from backend.models import db
from backend.routes.citizens import citizens
from backend.predictor import predict_agency
from backend.routes.admin import admin_bp
from backend.routes.team import team, team_api


def create_app(overrides=None):
    app = Flask(__name__)
    app.config.from_mapping(development_config())
    app.config.update(overrides or {})

    uri = app.config["SQLALCHEMY_DATABASE_URI"]
    if app.testing and not (overrides or {}).get("SQLALCHEMY_DATABASE_URI"):
        raise ValueError("Tests must specify a separate database URI")
    if uri.startswith("sqlite:") and not app.testing:
        INSTANCE_DIR.mkdir(parents=True, exist_ok=True)

    release = app.config["ROUTING_RELEASE"]
    if release == "rc1":
        app.extensions["predict_agency"] = lambda fields: predict_agency(fields, candidate=True)
    elif release == "legacy":
        app.extensions["predict_agency"] = lambda fields: predict_agency(fields)
    else:
        raise ValueError("CIVNAVA_ROUTING_RELEASE must be legacy or rc1")
    app.register_blueprint(citizens, url_prefix="/api")
    app.register_blueprint(citizens, url_prefix="/api/v1", name="citizens_v1")
    install_auth(app)
    app.register_blueprint(admin_bp)
    app.register_blueprint(team)
    app.register_blueprint(team_api)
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
