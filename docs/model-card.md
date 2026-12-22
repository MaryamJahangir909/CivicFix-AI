# Civnava agency routing model

## Intended use

A staff member can consider a suggested agency in a fictional NYC 311 workflow. The workflow records an explicit staff assignment separately. A review flag describes intake, while the current request status describes progress. A case may be both resolved and flagged at intake.

The target is the agency historically assigned to a request. These labels cannot establish the best agency, urgency, a duplicate report or physical resolution. Do not use this prototype for live dispatch.

## Evidence available

The project identifies the source as capped monthly samples of NYC 311 service requests. This sampling can distort frequencies and seasonality. The training data lacks citizen narratives. The author supplied a Colab notebook for review. See the [evaluation audit](evaluation.md) for the query, periods, preprocessing, split definitions and saved results. The original row snapshot and licence record remain unavailable. The model has no demonstrated validity for Pakistan. NYC boroughs may encode historical geographic disparities.

Both checked-in scikit-learn 1.6.1 pipelines use most-frequent imputation, one-hot encoding with unknown values ignored and class-balanced logistic regression over 12 agency labels. Numbers below count distinct fitted encoder entries, not examples or verified performance.

| Artifact | Categories | Descriptors | Location types | Borough entries |
| --- | ---: | ---: | ---: | ---: |
| civicfix_baseline_model.joblib | 141 | 532 | 82 | 6 |
| civicfix_model.joblib (active) | 147 | 567 | 91 | 6 |

The live predictor normalizes four fields by trimming whitespace and uppercasing. It excludes the additional description. An unfamiliar optional descriptor supplies no matching indicator. For example, NO HEAT is absent from the active vocabulary. Recognized fields can still yield a suggestion, with a warning on submission.

## When staff review is required

1. ENCAMPMENT bypasses model loading because historical routing varied.
2. An unknown category, missing borough or location type, UNSPECIFIED borough or unrecognized location input withholds the agency.
3. An unreadable, changed or failing model also withholds the agency. A database failure still fails the transaction.

These are conservative input rules. Familiar individual values can form unfamiliar combinations. No confidence cutoff has been validated. No score is presented as a probability of correct routing.

## Reproduce the inspection

From a trusted checkout with the project dependencies installed, run:

```bash
python -m scripts.audit_routing
python -m pytest -q tests/test_routing.py
```

The audit uses synthetic inputs without starting Flask or accessing the database. With the pinned dependencies both raw pipelines returned HPD for the complete heating example and NYPD for the category-only heating example and a fabricated category with missing location. The latter two are withheld under policy 2. Missing values can be represented differently across library versions. Use the pinned environment for comparisons. These probes test behavior only.

New predictions record the policy and intended artifact as `nyc311-857fe99ab87e-policy2`, including when a rule bypasses inference. Existing records are unchanged. The short identifier derives from the full SHA-256 checked before loading in backend/predictor.py. The baseline digest is in scripts/audit_routing.py. Only load trusted joblib files. Review digest changes alongside artifact provenance and restart the process after a model release.

## Evaluation still required

- Recover the original extract or label a new collection as a reconstruction. Verify the data dictionary and licence. Preserve a versioned manifest and keep raw records outside Git. Reconstruct training before claiming reproducibility.
- Deduplicate requests before splitting by creation time. Fit preprocessing only on training rows. Compare the two pipelines and a category-majority baseline on the same later records after confirming no overlap.
- On validation data, measure per-agency support and recall, macro F1, calibration and coverage versus error as the review threshold changes. Choose a threshold with the institution based on error costs and review capacity. Evaluate once on a later untouched holdout. Report review volume, geographic differences and uncertainty.
- Monitor review flags and assignment overrides as operational signals. Use separately adjudicated samples to measure actual routing quality. The current database stores the initial status, suggested agency and version. Detailed reason codes appear only in the initial response. Durable reason tracking, drift alerts and adjudicated labels remain future work.
