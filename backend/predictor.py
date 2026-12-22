"""NYC 311 agency suggestions. Assignment is always a separate staff action."""
import logging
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
REVIEW = {
    "sensitive_category": "Encampment reports require staff review because past agency assignments varied.",
    "unknown_category": "The category is outside the model’s vocabulary. Staff will review it.",
    "missing_location": "Staff review is needed when the borough or location type is missing.",
    "unknown_location": "Staff review is needed for an unsupported borough or location type.",
    "model_unavailable": "The suggestion service is unavailable. Staff review is required.",
}


@lru_cache(maxsize=1)
def load_model():
    # Only deserialize the reviewed bytes. A digest does not establish source trust.
    blob = MODEL_PATH.read_bytes()
    if sha256(blob).hexdigest() != MODEL_SHA256:
        raise ValueError("Unexpected routing artifact")
    model = joblib.load(BytesIO(blob))
    if list(model.feature_names_in_) != FEATURES:
        raise ValueError("Unexpected routing features")
    return model


def vocabulary(model):
    transformer = model.steps[0][1]
    if list(transformer.transformers_[0][2]) != FEATURES:
        raise ValueError("Unexpected categorical feature order")
    encoder = transformer.named_transformers_["categorical"]["encoder"]
    return dict(zip(FEATURES, encoder.categories_, strict=True))


def review(reason):
    return dict(status="human_review", recommended_agency=None, reason=reason,
                message=REVIEW[reason], model_version=VERSION)


def predict_agency(data):
    record = {key: str(data.get(key) or "").strip().upper() or None for key in FEATURES}
    if record["complaint_type"] == "ENCAMPMENT":
        return review("sensitive_category")

    try:
        model = load_model()
        known = vocabulary(model)
        if record["complaint_type"] not in known["complaint_type"]:
            return review("unknown_category")
        if not record["location_type"] or record["borough"] in (None, "UNSPECIFIED"):
            return review("missing_location")
        if any(record[key] not in known[key] for key in ("borough", "location_type")):
            return review("unknown_location")
        frame = pd.DataFrame([record], columns=FEATURES)
        agency = model.predict(frame)[0]
        if agency not in model.classes_:
            raise ValueError("Unknown model output")
    except Exception as exc:
        # Limit fallback to inference. Database and transaction failures must propagate.
        logging.getLogger(__name__).error("Routing unavailable (%s)", type(exc).__name__)
        return review("model_unavailable")

    ignored = record["descriptor"] and record["descriptor"] not in known["descriptor"]
    return dict(status="predicted", recommended_agency=str(agency), model_version=VERSION,
                reason="unrecognized_descriptor" if ignored else "model_suggestion",
                message=("The model did not recognize the descriptor. Staff should check the suggestion."
                         if ignored else "Historical NYC 311 assignment pattern. Staff decide the destination."))
