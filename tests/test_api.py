import os
from uuid import uuid4

import pytest
from flask_migrate import upgrade
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.schema import CreateSchema, DropSchema

from backend.models import db

from backend.app import create_app


@pytest.fixture
def client():
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:"})
        with app.test_client() as client:
            yield client
        return

    target = make_url(url)
    if target.database != "civicfix_test" or target.get_backend_name() != "postgresql":
        pytest.fail("Use a dedicated civicfix_test PostgreSQL database")
    if url == os.environ.get("DATABASE_URL"):
        pytest.fail("Development and test URLs must differ")

    schema = "test_" + uuid4().hex
    engine = create_engine(url)
    with engine.begin() as conn:
        conn.execute(CreateSchema(schema))
    try:
        app = create_app({
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": url,
            "SQLALCHEMY_ENGINE_OPTIONS": {
                "connect_args": {"options": f"-csearch_path={schema}"}
            },
        })
        with app.app_context():
            upgrade()
        with app.test_client() as client:
            yield client
        with app.app_context():
            db.engine.dispose()
    finally:
        with engine.begin() as conn:
            conn.execute(DropSchema(schema, cascade=True))
        engine.dispose()


def test_home_endpoint(client):
    response = client.get("/")

    assert response.status_code == 200
    assert response.mimetype == "text/html"
    assert b'id="complaintForm"' in response.data
    assert b'id="trackButton"' in response.data


def test_health(client):
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json["project"] == "CivicFix AI"
    assert response.json["status"] == "active"


def test_normal_complaint_prediction(client):
    response = client.post(
        "/api/predict",
        json={
            "complaint_type": "HEAT/HOT WATER",
            "descriptor": "NO HEAT",
            "location_type": "RESIDENTIAL BUILDING",
            "borough": "BROOKLYN"
        }
    )

    assert response.status_code == 200
    assert response.json["status"] == "predicted"
    assert response.json["recommended_agency"] == "HPD"


def test_encampment_requires_human_review(client):
    response = client.post(
        "/api/predict",
        json={
            "complaint_type": "ENCAMPMENT",
            "descriptor": "N/A",
            "location_type": "STREET/SIDEWALK",
            "borough": "MANHATTAN"
        }
    )

    assert response.status_code == 200
    assert response.json["status"] == "human_review"
    assert response.json["recommended_agency"] is None


def test_missing_complaint_type(client):
    response = client.post(
        "/api/predict",
        json={"descriptor": "NO HEAT"}
    )

    assert response.status_code == 400
    assert "error" in response.json


def test_invalid_json(client):
    response = client.post(
        "/api/predict",
        data="invalid json",
        content_type="application/json"
    )

    assert response.status_code == 400
    assert "error" in response.json


def test_testing_requires_explicit_database(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "sqlite:///development.db")
    with pytest.raises(ValueError, match="separate database"):
        create_app({"TESTING": True})


def test_review_lifecycle(client):
    assert client.get("/api/admin/dashboard").json["total_complaints"] == 0
    submitted = client.post("/api/complaints", json={
        "complaint_type": " encampment ",
        "description": "Private detail",
    })
    assert submitted.status_code == 201
    record = submitted.json
    assert record["prediction"]["status"] == "human_review"
    assert record["prediction"]["recommended_agency"] is None
    path = f"/api/admin/complaints/{record['complaint_id']}"
    track = f"/api/complaints/track/{record['reference_number'].lower()}"
    assert client.get(track).json["status"] == "submitted"
    assert client.get(path + "/history").json["assignments"] == []
    assert client.get("/api/admin/dashboard").json["human_review_count"] == 1

    assert client.patch(path + "/assign", json={"agency": "test"}).status_code == 200
    assert client.patch(path + "/status", json={"status": "bad"}).status_code == 400
    updated = client.patch(path + "/status", json={
        "status": "in_progress", "note": "Internal note"
    })
    assert updated.status_code == 200
    history = client.get(path + "/history").json
    assert [a["agency"] for a in history["assignments"]] == ["TEST"]
    change, = history["status_history"]
    assert (change["old_status"], change["new_status"]) == ("submitted", "in_progress")
    assert change["note"] == "Internal note"
    public = client.get(track)
    assert public.json["status"] == "in_progress"
    assert b"Internal note" not in public.data
    assert b"Private detail" not in public.data
    dashboard = client.get("/api/admin/dashboard").json
    assert dashboard["complaints_by_status"] == {"in_progress": 1}
    assert dashboard["complaints_by_predicted_agency"] == {}


def test_prediction_failure_does_not_leave_partial_record(client, monkeypatch):
    def unavailable(data):
        raise RuntimeError("unavailable")

    monkeypatch.setattr("backend.app.predict_agency", unavailable)
    response = client.post("/api/complaints", json={"complaint_type": "HEAT/HOT WATER"})
    assert response.status_code == 500
    assert client.get("/api/admin/complaints").json["total"] == 0


def test_invalid_prediction_rolls_back_flushed_complaint(client, monkeypatch):
    monkeypatch.setattr("backend.app.predict_agency", lambda data: {})
    response = client.post("/api/complaints", json={"complaint_type": "HEAT/HOT WATER"})
    assert response.status_code == 500
    assert client.get("/api/admin/complaints").json["total"] == 0


def test_recommendation_is_not_assignment(client):
    response = client.post("/api/complaints", json={
        "complaint_type": "HEAT/HOT WATER",
        "descriptor": "NO HEAT",
        "location_type": "RESIDENTIAL BUILDING",
        "borough": "BROOKLYN",
    })
    assert response.status_code == 201
    record = response.json
    assert record["prediction"]["recommended_agency"] == "HPD"
    path = f"/api/admin/complaints/{record['complaint_id']}"
    assert client.get(path + "/history").json["assignments"] == []
    assert client.patch(path + "/assign", json={"agency": "OTHER"}).status_code == 200
    assert client.get(path + "/history").json["assignments"][0]["agency"] == "OTHER"
    assert client.get("/api/admin/dashboard").json["complaints_by_predicted_agency"] == {"HPD": 1}


def test_staff_identity(client):
    from backend.models import Department, StaffAccess, User
    from backend.services.identity import authenticate, eligible, set_password

    with client.application.app_context():
        password = "temporary fixture password"
        user = User(username="operator", email="staff@example.invalid", role="staff")
        set_password(user, password)
        assert password not in user.password_hash
        db.session.add(user)
        db.session.commit()
        assert not eligible(user)
        access = StaffAccess(user=user)
        db.session.add(access)
        db.session.commit()
        assert not access.enabled
        access.enabled = True
        assert not eligible(user)
        access.department = Department(code="OPS", name="Operations")
        db.session.commit()
        assert authenticate("operator", password) is user
        assert authenticate("operator", "incorrect") is None
        assert authenticate("unknown", password) is None
        access.department.active = False
        assert authenticate("operator", password) is None
        access.department.active = True
        user.role = "department_admin"
        assert eligible(user)
        for role in ("citizen", "unknown", "system_admin"):
            user.role = role
            assert not eligible(user)
        access.department = None
        db.session.commit()
        assert authenticate("operator", password) is user
        access.enabled = False
        assert not eligible(user)
        with pytest.raises(ValueError):
            set_password(user, "short")
