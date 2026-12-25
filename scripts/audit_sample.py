"""Read-only audit of the 2024–25 Civnava extract. Only aggregate results go to stdout."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
import pandas as pd

FEATURES = ["complaint_type", "descriptor", "location_type", "borough"]
OPTIONS = Path(__file__).resolve().parents[1] / "frontend/src/options.json"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_plan(plan, dates):
    plan = plan.set_index("day").sort_index()
    days = pd.date_range("2024-01-01", "2025-12-31").strftime("%Y-%m-%d")
    require(plan.index.equals(days), "Expected one quota for every day of 2024 and 2025")
    require((plan.month == days.str[:7]).all(), "Incorrect month label")
    require((plan.total_requests >= plan.sample_size).all(), "Insufficient daily population")
    quota = 5000 * plan.total_requests / plan.groupby("month").total_requests.transform("sum")
    require(np.allclose(plan.quota, quota, atol=1e-8, rtol=0), "Quota mismatch")
    whole = np.floor(quota).astype(int)
    rank = (quota - whole).groupby(plan.month).rank(method="first", ascending=False)
    expected = whole + (rank <= 5000 - whole.groupby(plan.month).transform("sum")).astype(int)
    require((expected == plan.sample_size).all(), "Allocation mismatch")
    actual = dates.dt.strftime("%Y-%m-%d").value_counts().sort_index()
    require(actual.equals(expected), "Sample does not match daily allocations")


def audit(data, plan):
    require(len(data) == 120000 and data.shape[1] == 8, "Unexpected sample dimensions")
    raw = data.complaint_type.nunique()
    data = data.apply(lambda col: col.str.strip().str.upper())
    for field in ["agency", "complaint_type", "unique_key", "created_date"]:
        require(data[field].ne("").all(), f"Missing {field}")
    require(data.unique_key.is_unique, "Duplicate request ID")
    dates = pd.to_datetime(data.created_date, format="ISO8601")
    check_plan(plan, dates)
    print("Daily allocations verified", len(plan), "Eligible requests", plan.total_requests.sum())
    print("Raw categories", raw, "Normalized", data.complaint_type.nunique())
    print("Blanks", data.eq("").sum().to_dict())
    print("Literal N/A", data.eq("N/A").sum().to_dict())
    blank = data.location_type.eq("")
    print("Blank descriptors by agency", data.loc[data.descriptor.eq(""), "agency"].value_counts().to_dict())
    print("Leading categories", data.complaint_type.value_counts().head(10).to_dict())
    for name in ["agency", "borough"]:
        print(pd.crosstab(data[name], blank, margins=True).to_string())
    heat = data.complaint_type.eq("HEAT/HOT WATER")
    print("Heat by calendar month", dates[heat].dt.month.value_counts().sort_index().to_dict())
    sensitive = data.complaint_type.eq("ENCAMPMENT")
    print("Encampment labels", data.loc[sensitive, "agency"].value_counts().to_dict())
    for cols in [FEATURES[:1], FEATURES[:2], FEATURES]:
        groups = data.groupby(cols).agency
        conflict = groups.transform("nunique").gt(1)
        print(cols, "groups", groups.ngroups, "mixed", int(groups.nunique().gt(1).sum()),
              "affected rows", int(conflict.sum()))
    print("Mixed four-field categories", data.loc[conflict, "complaint_type"].value_counts().to_dict())

    # Mirror policy 2 input rules using the tested portal snapshot, without loading joblib.
    choices = json.loads(OPTIONS.read_text())
    reason = np.select([
        sensitive, ~data.complaint_type.isin(choices["categories"]),
        blank | data.borough.isin(["", "UNSPECIFIED"]),
        ~data.location_type.isin(choices["locations"]) | ~data.borough.isin(choices["boroughs"])
    ], ["sensitive", "category", "missing", "location"], default="eligible")
    print("Policy 2 input screening", pd.Series(reason).value_counts().to_dict())

    train = data[dates < "2025-07-01"]
    seen = pd.MultiIndex.from_frame(train[FEATURES])
    for name, subset in [
        ("Validation", data[(dates >= "2025-07-01") & (dates < "2025-10-01")]),
        ("Retrospective test", data[dates >= "2025-10-01"])
    ]:
        overlap = pd.MultiIndex.from_frame(subset[FEATURES]).isin(seen)
        print(name, len(subset), "seen feature tuples", int(overlap.sum()),
              "unseen agency rows", int((~subset.agency.isin(train.agency)).sum()))


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("sample", type=Path)
    parser.add_argument("plan", type=Path)
    args = parser.parse_args()
    for path in (args.sample, args.plan):
        print(path.name, sha256(path.read_bytes()).hexdigest())
    audit(pd.read_csv(args.sample, dtype=str, keep_default_na=False), pd.read_csv(args.plan))
