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
- Monitor review flags and assignment overrides as operational signals. Use separately adjudicated samples to measure actual routing quality. Drift alerts and adjudicated labels remain future work.

## Optional RC1 evaluation on the reconstructed sample

The legacy predictor remains the default. RC1 uses the owner's frozen one-hot encoder and unweighted logistic regression trained on 90,000 sampled NYC 311 records from January 2024 through June 2025. The model uses the same four structured inputs, with a missing-value token instead of most-frequent imputation. The 0.97 cutoff was selected on 15,000 July–September records. It is a raw score, not a calibrated probability. Checkpoints, notebook outputs and individual records stay outside Git.

On 15,000 October–December 2025 records, raw agreement with historical assignments was 99.31%, balanced accuracy 83.81% and macro F1 84.72%. Agreement fell to 78.63% on 248 previously unseen feature combinations. The frozen notebook withheld 1,923 suggestions, including all 163 ENCAMPMENT reports. One of 13,077 recommendations disagreed with the historical agency (POISON IVY). No DEP or DOB records received a suggestion. Monthly caps and agency-specific missing fields limit interpretation. These data cannot demonstrate correct dispatch or performance in another jurisdiction.

The web policy retains the existing UNSPECIFIED borough safeguard. It withheld five additional suggestions on the same sample. New records identify this variant as `civnava-routing-v1.0.0-rc1-web1`. This replay checks integration against an already evaluated sample. It provides no fresh holdout evidence. The public form still uses the legacy options list. Unknown values trigger the same field-specific checks as before.

### Local installation and rollback

Use the project virtual environment and the owner's trusted research archive. The installer checks both pinned digests before writing only the two release files under the Git-ignored backend/instance/rc1 directory. It refuses conflicting files and exercises three synthetic probes. It does not change the database or running server.

```bash
python -m scripts.install_candidate "$HOME/Downloads/Civnava_Phase5_Research_Backup.zip"
python -m pytest -q tests/test_candidate.py
CIVNAVA_ROUTING_RELEASE=rc1 python -m flask --app backend.app:create_app --env-file .env run --host 127.0.0.1 --port 5000
```

Stop any previous server on that port before starting the candidate. To roll back, restart with CIVNAVA_ROUTING_RELEASE=legacy. On inference failure the candidate requests staff review without silently switching models. It never assigns a request. No database migration is required. The automated tests use synthetic scores for cutoff boundaries so they also run without the private archive. The installer probes require the real model.

## Monitoring intake decisions

Revision `e726ab01c931` adds nullable `decision_reason`, `model_score` and `score_threshold` to predictions. Back up the database before upgrading. With the application stopped, apply `python -m flask --app backend.app:create_app db upgrade e726ab01c931` from the repository root with DATABASE_URL set privately to the migration owner's connection. Keep the runtime on its restricted role. Existing table-level SELECT and INSERT privileges on predictions cover the added columns. Verify the revision and unchanged row counts before restarting. For an older unversioned SQLite file, preserve the original and use a fresh migrated database for rehearsals. The SQLite create_all shortcut cannot upgrade existing tables.

Each new submission records its decision in the complaint transaction. Preview requests never create observations. The system administrator can see the reason in request history and the uncalibrated score and cutoff only when the RC1 scoring step produced them. A missing score is not a zero. No historical decision is recomputed. Public prediction and tracking responses exclude both numeric fields.

Insights and the summary CSV use the same filters across all pages. Each version's denominator includes all matching requests in that group. Requests without a version appear together, including any without a prediction. Coverage counts suggested agencies. A review flag is an intake event even after resolution. Unavailability counts affected submissions with an explicit failure reason, not distinct outages. Missing review reasons remain unrecorded. These aggregates cannot estimate accuracy, staff acceptance or drift in true routing quality. To roll back the app, use the previous build with the additive columns intact. Downgrading the schema would discard newly recorded evidence.
