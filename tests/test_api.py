import pytest

from backend.app import create_app


@pytest.fixture
def client():
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:"})

    with app.test_client() as client:
        yield client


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
