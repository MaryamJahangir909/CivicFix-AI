# From local prototype to a controlled pilot

## Baseline at b634f241

The two commits on main contain 21 files. The README and three planning documents were empty. No SQLite file, dataset, training script or notebook was tracked. A developer may still have records in the ignored instance directory. The connected workspace cannot establish the state of another computer.

Flask serves two Jinja pages with Bootstrap, JavaScript and Chart.js. The public routes live in backend/app.py. A blueprint in backend/routes/admin.py handles staff actions. SQLAlchemy wraps SQLite. Submission saves a complaint and prediction in one transaction. A status update writes the current state and a history row together. Assignment appends an agency code without changing the prediction.

| Current route | Purpose |
| --- | --- |
| GET / and /admin | Citizen portal and operations workspace |
| GET /api/health | Liveness |
| POST /api/predict | Suggest an agency or flag for review |
| POST /api/complaints | Create a request and return a reference |
| GET /api/complaints/track/{reference} | Public status and recommendation |
| GET /api/admin/complaints | All requests, currently unpaginated |
| PATCH /api/admin/complaints/{id}/assign | Append an assignment |
| PATCH /api/admin/complaints/{id}/status | Change status and record a note |
| GET /api/admin/complaints/{id}/history | Assignment and status histories |
| GET /api/admin/dashboard | Counts by status, flag and suggestion |

### Existing relationships

```mermaid
erDiagram
    USERS o|--o{ COMPLAINTS : submits
    COMPLAINTS ||--o| PREDICTIONS : has
    COMPLAINTS ||--o{ ASSIGNMENTS : receives
    COMPLAINTS ||--o{ STATUS_HISTORY : records
    USERS o|--o{ ASSIGNMENTS : assigns
    USERS o|--o{ STATUS_HISTORY : changes
```

User references are optional. Admin handlers currently leave the actor blank. Anyone who can reach the service can read history or change a case. Keep it local with synthetic records. Restrict CORS, protect the old paths as well as new ones and prevent reference numbers or narratives from entering logs before wider use.

## Target architecture

```mermaid
flowchart TD
    Citizen[Public pages and tracking] --> UI[React Router and API client]
    Staff[Staff queue and reports] --> UI
    UI --> Edge[Same origin HTTPS]
    Edge --> API[Gunicorn and Flask API v1]
    API --> Policy[Validation and permissions]
    Policy --> Cases[Case services]
    Policy --> Reports[Reporting queries]
    Cases --> Model[Local routing pipeline]
    Cases --> DB[(PostgreSQL)]
    Reports --> DB
    Training[Offline evaluation] --> Artifact[Reviewed model version]
    Artifact --> Model
```

One Flask deployment keeps case changes and audit events in the same transaction. React and Vite can replace pages incrementally. Share form fields, accessible notifications and CSS Modules. Keep filters in the URL. Put pagination and aggregation on the server.

## Review stages and acceptance checks

1. **Foundation, this branch.** Preserve URLs and local SQLite. Load configuration before SQLAlchemy, isolate tests and match the artifact runtime. With Python 3.12 the original pins produced three passes and two failures. The homepage returned HTML and model loading failed under scikit-learn 1.10.0. The revised suite passed 11 tests with 1.6.1. A Chromium smoke check exercised submission and tracking at 390 pixels wide with external assets blocked. This does not verify the full visual layout.
2. **PostgreSQL rehearsal.** First use a synthetic SQLite fixture. Follow the migration protocol below. Require PostgreSQL lifecycle, rollback and foreign key tests before switching development.
3. **Access and API.** Protect existing admin endpoints before adding more clients. Introduce password hashing, cookie sessions, CSRF, role and department checks, input schemas, rate limits, headers and redacted logs. Test anonymous denial and cross-department denial. Add versioned blueprints, shared services and OpenAPI. Keep compatibility handlers until both UIs pass the same contract tests.
4. **React experience.** Start with a public explanation and two actions, submit and track. Use ink navy, warm white, teal actions and labelled amber review states. Give staff a searchable table, detail panel and chronological history. Verify mobile, keyboard, error and empty states. Retire templates only after parity review.
5. **Routing and reporting.** Separate recommendations from accepted assignments and overrides. Count open workload by latest assignment per case, breaking ties by ID. Show unassigned cases separately. Derive resolution time from history only when timestamps support it. Require an approved SLA before showing overdue counts. Test filters, scope and export privacy.
6. **Pilot checks.** Add CI for API, frontend, migrations and browser flows. Use Compose for local services, persistent PostgreSQL, Gunicorn behind TLS, readiness checks, encrypted backups and a restore drill. Require institutional approval, operating budget, retention rules, local validation and an independent security review.

### Migration protocol for stage two

- Locate the actual source on the owner's computer. Pause writes for cutover. Use SQLite's backup API to create a dated copy outside Git. Verify integrity and foreign keys on the copy, record counts and rehearse restoring it. Keep the original unchanged.
- Provision separate PostgreSQL development and test databases with independent credentials. Supply connection URLs through environment secrets and verify TLS for remote hosts. Run Alembic against an empty target. Never stamp an unknown existing schema.
- Import users, complaints, predictions, assignments and status history in dependency order within a transaction. Preserve IDs and references. Verify timezone assumptions, reset sequences and quarantine invalid rows for review. Do not invent missing actors or map ambiguous agency names automatically.
- Compare counts, keys, unique references, orphan counts and per-case histories. Re-run lifecycle tests on the test database. Rehearse rollback before approving cutover. If checks fail, keep SQLite authoritative. After new writes begin, reconcile them before any rollback.
- Add departments, staff membership, internal notes and audit events through later migrations. Index assignment and history lookups by complaint and time, and queue filters by status and creation time.

## Model evidence and limits

Both joblib files contain scikit-learn 1.6.1 pipeline and logistic regression metadata. Only civicfix_model.joblib is loaded by the predictor. It normalises complaint type, descriptor, location type and borough. ENCAMPMENT bypasses prediction. Other unknown categories lack an explicit review gate. A load failure currently blocks ordinary submission. Plan a recorded review fallback before a pilot.

The project owner describes capped monthly NYC 311 samples without citizen narratives. The target is historical agency assignment. Neither objective routing correctness nor local applicability follows from agreement with those labels. A smoke test cannot establish accuracy.

Recover provenance, licence, sampling code and split dates before retraining. Compare both artifacts against a simple category baseline on a later time period. Report per-class recall, macro F1, calibration and review coverage. Choose thresholds on validation data and reserve a final holdout. Monitor unknown inputs and overrides separately from adjudicated outcomes. Defer narrative, urgency and duplicate models until relevant labelled data passes privacy, licence, quality, size and class balance checks.
