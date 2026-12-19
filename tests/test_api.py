import pytest

from backend.app import create_app


@pytest.fixture
def client():
    app = create_app()
    app.config["TESTING"] = True

    with app.test_client() as client:
        yield client


def test_home_endpoint(client):
    response = client.get("/")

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
