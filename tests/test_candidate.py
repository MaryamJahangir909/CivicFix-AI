from hashlib import sha256
from types import SimpleNamespace

import numpy as np
import pytest

from backend import predictor
from backend.app import create_app
from backend.models import Assignment, Prediction, db

HEAT = dict(complaint_type="heat/hot water", descriptor="NO HEAT",
            borough="Brooklyn", location_type="Residential Building")
METER = dict(complaint_type="Broken Parking Meter", descriptor="Graffiti",
             borough="Queens", location_type="Street")


@pytest.fixture
def app():
    return create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
                       "ROUTING_RELEASE": "rc1"})


@pytest.fixture
def candidate(monkeypatch):
    # Exercise the real routing policy even on machines without the private artifact.
    encoder = SimpleNamespace(categories_=[
        ["HEAT/HOT WATER", "BROKEN PARKING METER"], ["NO HEAT", "GRAFFITI"],
        ["RESIDENTIAL BUILDING", "STREET", "<MISSING>"], ["BROOKLYN", "QUEENS"],
    ])

    def scores(frame):
        score = 0.97 if frame.iloc[0]["complaint_type"] == "HEAT/HOT WATER" else 0.96999
        return np.array([[score, 1 - score]])

    model = SimpleNamespace(named_steps={"onehotencoder": encoder},
                            classes_=np.array(["HPD", "DOT"]), predict_proba=scores)
    monkeypatch.setattr(predictor, "load_candidate", lambda: (model, 0.97))


@pytest.mark.parametrize("fields,reason", [
    (METER, "low_confidence"),
    (dict(HEAT, complaint_type=" encampment "), "sensitive_category"),
    (dict(HEAT, complaint_type="unknown issue"), "unknown_category"),
    (dict(HEAT, borough="UNSPECIFIED"), "missing_location"),
    (dict(HEAT, borough="Peshawar"), "unknown_location"),
    (dict(HEAT, location_type="<MISSING>"), "missing_location"),
    (dict(HEAT, location_type=""), "missing_location"),
])
def test_candidate_withholds_agency(app, candidate, fields, reason):
    response = app.test_client().post("/api/v1/predict", json=fields)
    assert response.status_code == 200
    assert response.json["reason"] == reason
    assert response.json["status"] == "human_review"
    assert response.json["recommended_agency"] is None
    assert response.json["model_version"] == predictor.RC_VERSION


def test_candidate_records_version_without_assigning(app, candidate):
    for fields, expected in [(HEAT, "HPD"), (METER, None)]:
        response = app.test_client().post("/api/v1/complaints", json=fields)
        assert response.status_code == 201
        with app.app_context():
            row = Prediction.query.filter_by(complaint_id=response.json["complaint_id"]).one()
            assert row.model_version == predictor.RC_VERSION
            assert row.score_threshold == 0.97
            assert row.model_score == (0.97 if expected else 0.96999)
            assert row.decision_reason == ("model_suggestion" if expected else "low_confidence")
            assert row.recommended_agency == expected
            assert Assignment.query.count() == 0


@pytest.mark.parametrize("filename", ["routing_config.json", "civnava_routing.joblib"])
def test_candidate_integrity_failure_preserves_intake(app, tmp_path, monkeypatch, filename):
    (tmp_path / "routing_config.json").write_bytes(b"{}")
    monkeypatch.setattr(predictor, "CONFIG_SHA256", sha256(b"{}").hexdigest())
    (tmp_path / filename).write_bytes(b"changed")
    monkeypatch.setattr(predictor, "RC_PATH", tmp_path / "civnava_routing.joblib")
    monkeypatch.setattr(predictor.joblib, "load", lambda _: pytest.fail("unsafe load"))
    predictor.load_candidate.cache_clear()
    response = app.test_client().post("/api/complaints", json=HEAT)
    assert response.status_code == 201
    assert response.json["prediction"]["reason"] == "model_unavailable"
    assert response.json["prediction"]["recommended_agency"] is None


def test_install_checks_both_files_before_writing_and_never_overwrites(tmp_path, monkeypatch):
    from zipfile import ZipFile
    from scripts import install_candidate as installer

    target = tmp_path / "private" / "civnava_routing.joblib"
    monkeypatch.setattr(installer, "RC_PATH", target)
    monkeypatch.setattr(installer, "RC_SHA256", sha256(b"model").hexdigest())
    monkeypatch.setattr(installer, "CONFIG_SHA256", sha256(b"config").hexdigest())
    archive = tmp_path / "test.zip"
    for config in [b"bad", b"config"]:
        with ZipFile(archive, "w") as output:
            output.writestr("model_release/civnava_routing.joblib", b"model")
            output.writestr("model_release/routing_config.json", config)
        if config == b"bad":
            with pytest.raises(ValueError):
                installer.install(archive)
            assert not target.exists()
    installer.install(archive)
    installer.install(archive)
    assert target.read_bytes() == b"model"
    target.write_bytes(b"other")
    with pytest.raises(FileExistsError):
        installer.install(archive)
    assert target.read_bytes() == b"other"
