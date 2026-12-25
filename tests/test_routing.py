"""Policy regression checks, not an accuracy benchmark."""
import json
from pathlib import Path

import pytest

from backend import predictor

EXAMPLE = dict(complaint_type="HEAT/HOT WATER", borough="BROOKLYN",
               location_type="RESIDENTIAL BUILDING", descriptor="NO HEAT")


@pytest.mark.parametrize("changes, reason", [
    ({"complaint_type": "  encampment "}, "sensitive_category"),
    ({"complaint_type": "NEVER SEEN"}, "unknown_category"),
    ({"borough": "Peshawar"}, "unknown_location"),
    ({"borough": "UNSPECIFIED"}, "missing_location"),
    ({"location_type": "unknown venue"}, "unknown_location"),
    ({"location_type": ""}, "missing_location"),
])
def test_review_gates(changes, reason):
    result = predictor.predict_agency({**EXAMPLE, **changes})
    assert result["reason"] == reason
    assert result["status"] == "human_review"
    assert result["recommended_agency"] is None


def test_sensitive_category_bypasses_model(monkeypatch):
    monkeypatch.setattr(predictor, "load_model", lambda: pytest.fail("inference attempted"))
    assert predictor.predict_agency({"complaint_type": "ENCAMPMENT"})["reason"] == "sensitive_category"


def test_text_excluded_and_unknown_descriptor_disclosed():
    result = predictor.predict_agency(EXAMPLE)
    assert result["recommended_agency"] == "HPD"
    assert result["reason"] == "unrecognized_descriptor"
    assert predictor.predict_agency({**EXAMPLE, "description": "Unrelated narrative"}) == result


def test_portal_categories_match_model_and_review_policy():
    path = Path(__file__).resolve().parents[1] / "frontend/src/options.json"
    options = json.loads(path.read_text())
    vocab = predictor.vocabulary(predictor.load_model())
    assert set(options["categories"]) == set(vocab["complaint_type"]) | {"ENCAMPMENT"}
    assert set(options["locations"]) == set(vocab["location_type"])
    assert set(options["boroughs"]) == set(vocab["borough"])


def test_changed_artifact_never_deserialized(monkeypatch, tmp_path):
    path = tmp_path / "unknown.joblib"
    path.write_bytes(b"unknown")
    monkeypatch.setattr(predictor, "MODEL_PATH", path)
    monkeypatch.setattr(predictor.joblib, "load", lambda _: pytest.fail("loaded unexpected file"))
    predictor.load_model.cache_clear()
    assert predictor.predict_agency(EXAMPLE)["reason"] == "model_unavailable"
