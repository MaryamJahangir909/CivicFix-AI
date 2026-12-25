"""Offline artifact inspection and policy probes. No database or citizen records."""
import json
from io import BytesIO
from hashlib import sha256

import joblib
import pandas as pd
import sklearn

from backend.predictor import FEATURES, MODEL_PATH, VERSION, load_model, predict_agency, vocabulary

BASELINE_SHA256 = "bfa66d13176f344ac03226ff074d1ec2047ace82b05057fc155dc5dc8e08de7d"
HEAT = dict(complaint_type="HEAT/HOT WATER", descriptor="NO HEAT",
            location_type="RESIDENTIAL BUILDING", borough="BROOKLYN")
PROBES = {
    "complete": HEAT,
    "category_only": {"complaint_type": "HEAT/HOT WATER"},
    "unknown": {"complaint_type": "SYNTHETIC UNKNOWN"},
    "sensitive": {"complaint_type": "ENCAMPMENT"},
    "outside_geography": {**HEAT, "borough": "PESHAWAR"},
}


def inspect(model):
    known = vocabulary(model)
    # Deliberately compare raw outputs only for non-sensitive regression inputs.
    rows = [PROBES[key] for key in ("complete", "category_only", "unknown")]
    frame = pd.DataFrame([{key: row.get(key) for key in FEATURES} for row in rows],
                         columns=FEATURES)
    return {
        "classifier": type(model.steps[-1][1]).__name__,
        "agencies": model.classes_.tolist(),
        "vocabulary_sizes": {key: len(values) for key, values in known.items()},
        "raw_outputs_before_policy": dict(zip(
            ("complete", "category_only", "unknown"), model.predict(frame).tolist(), strict=True
        )),
    }


def main():
    blob = MODEL_PATH.with_name("civicfix_baseline_model.joblib").read_bytes()
    if sha256(blob).hexdigest() != BASELINE_SHA256:
        raise ValueError("Unexpected baseline artifact")
    report = {
        "scope": "Synthetic behavior probes only. No labeled evaluation or accuracy estimate.",
        "scikit_learn": sklearn.__version__,
        "version": VERSION,
        "baseline": inspect(joblib.load(BytesIO(blob))),
        "active": inspect(load_model()),
        "policy": {key: predict_agency(row) for key, row in PROBES.items()},
    }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
