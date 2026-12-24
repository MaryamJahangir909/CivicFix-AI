"""NYC 311 agency suggestions. Assignment is always a separate staff action."""
import json
import logging
import math
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
from pathlib import Path

import joblib
import pandas as pd


MODEL_PATH = Path(__file__).resolve().parents[1] / "models" / "civicfix_model.joblib"
MODEL_SHA256 = "857fe99ab87e7f0d2646c307b8427c57b17fe937af5aae5a89eb1e8a7aa6e127"
VERSION = f"nyc311-{MODEL_SHA256[:12]}-policy2"
FEATURES = ["complaint_type", "descriptor", "location_type", "borough"]
RC_VERSION = "civnava-routing-v1.0.0-rc1-web1"
RC_PATH = Path(__file__).resolve().parent / "instance" / "rc1" / "civnava_routing.joblib"
RC_SHA256 = "1b52228bffd435c7c7d8fd62a19ef393098b302da3d76dda6001481a19c53029"
CONFIG_SHA256 = "e9f1ea0a775cb539d3e0a8c10240af802dd79313449e69268437f254aa864956"
REVIEW = {
    "low_confidence": "The model score was below the recommendation threshold. Staff will review the request.",
    "sensitive_category": "Encampment reports require staff review because past agency assignments varied.",
    "unknown_category": "The category is outside the model’s vocabulary. Staff will review it.",
    "missing_location": "Staff review is needed when the borough or location type is missing.",
    "unknown_location": "Staff review is needed for an unsupported borough or location type.",
    "model_unavailable": "The suggestion service is unavailable. Staff review is required.",
}


@lru_cache(maxsize=1)
def load_model():
    # Only deserialize the reviewed bytes. A digest does not establish source trust.
    return _verified_model(MODEL_PATH, MODEL_SHA256)


def _verified_model(path, digest):
    blob = path.read_bytes()
    if sha256(blob).hexdigest() != digest:
        raise ValueError("Unexpected routing artifact")
    model = joblib.load(BytesIO(blob))
    if list(model.feature_names_in_) != FEATURES:
        raise ValueError("Unexpected routing features")
    return model


@lru_cache(maxsize=1)
def load_candidate():
    raw = RC_PATH.with_name("routing_config.json").read_bytes()
    if sha256(raw).hexdigest() != CONFIG_SHA256:
        raise ValueError("Unexpected routing configuration")
    config = json.loads(raw)
    model = _verified_model(RC_PATH, RC_SHA256)
    return model, config["confidence_threshold"]


def vocabulary(model):
    if "onehotencoder" in model.named_steps:
        return dict(zip(FEATURES, model.named_steps["onehotencoder"].categories_, strict=True))
    transformer = model.steps[0][1]
    if list(transformer.transformers_[0][2]) != FEATURES:
        raise ValueError("Unexpected categorical feature order")
    encoder = transformer.named_transformers_["categorical"]["encoder"]
    return dict(zip(FEATURES, encoder.categories_, strict=True))


def review(reason, version):
    return dict(status="human_review", recommended_agency=None, reason=reason,
                message=REVIEW[reason], model_version=version)


def predict_agency(data, *, candidate=False):
    version = RC_VERSION if candidate else VERSION
    record = {key: str(data.get(key) or "").strip().upper() or None for key in FEATURES}
    if record["complaint_type"] == "ENCAMPMENT":
        return review("sensitive_category", version)

    try:
        if candidate:
            model, threshold = load_candidate()
        else:
            model = load_model()
        known = vocabulary(model)
        if record["complaint_type"] not in known["complaint_type"]:
            return review("unknown_category", version)
        if (record["location_type"] in (None, "<MISSING>")
                or record["borough"] in (None, "UNSPECIFIED", "<MISSING>")):
            return review("missing_location", version)
        if any(record[key] not in known[key] for key in ("borough", "location_type")):
            return review("unknown_location", version)
        frame = pd.DataFrame([record], columns=FEATURES)
        if candidate:
            probabilities = model.predict_proba(frame.fillna("<MISSING>"))[0]
            score = float(probabilities.max())
            if not math.isfinite(score) or not 0 <= score <= 1:
                raise ValueError("Invalid model score")
            if score < threshold:
                return dict(review("low_confidence", version),
                            model_score=score, score_threshold=threshold)
            agency = model.classes_[probabilities.argmax()]
        else:
            agency = model.predict(frame)[0]
        if agency not in model.classes_:
            raise ValueError("Unknown model output")
    except Exception as exc:
        # Limit fallback to inference. Database and transaction failures must propagate.
        logging.getLogger(__name__).error("Routing unavailable (%s)", type(exc).__name__)
        return review("model_unavailable", version)

    ignored = record["descriptor"] and record["descriptor"] not in known["descriptor"]
    evidence = dict(model_score=score, score_threshold=threshold) if candidate else {}
    return dict(**evidence, status="predicted", recommended_agency=str(agency), model_version=version,
                reason="unrecognized_descriptor" if ignored else "model_suggestion",
                message=("The model did not recognize the descriptor. Staff should check the suggestion."
                         if ignored else "Historical NYC 311 assignment pattern. Staff decide the destination."))
