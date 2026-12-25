# Civnava

**Intelligent civic service management**

Civnava combines *civic* with *navā* (نوا), meaning voice. The name reflects the goal of giving residents a way to raise concerns and follow the response. The repository, database names, health endpoint identifier and existing CF references retain their original identifiers for compatibility.

[React citizen portal, operations dashboard and browser checks](frontend/README.md)

A local prototype for reporting civic issues, reviewing agency suggestions and tracking service requests. A citizen saves a reference number. A staff member decides where the request goes and records progress.

**Use synthetic examples only.** The workspace requires an enabled system administrator. See [local administrator setup](docs/staff-access.md). Keep the server on localhost. This is a demonstration using historical NYC 311 assignments, with no connection to municipal dispatch.

## Try the workflow

Use Python 3.12 and a trusted checkout. Joblib models can execute code when loaded. Only load artifacts you trust.

From the repository root in a Bash terminal, run

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest -q
python -m flask --app backend.app:create_app run --host 127.0.0.1
```

1. At [Citizen Services](http://127.0.0.1:5000/), enter **ENCAMPMENT** and save the reference. The model is bypassed for human review.
2. With a provisioned PostgreSQL account, sign in at [Operations](http://127.0.0.1:5000/admin), assign a demonstration agency, set the status to **In progress**, then open **View History**.
3. Return to Citizen Services and track the reference. Internal notes should remain private to the admin view.
4. For a model example, use **HEAT/HOT WATER**, **NO HEAT**, **RESIDENTIAL BUILDING**, **BROOKLYN**. The regression test expects HPD. A recommendation leaves the case unassigned.

Keep the server running in terminal one. In a second Bash terminal at the project root, run

```bash
source .venv/bin/activate
curl http://127.0.0.1:5000/api/health
python -m pytest -q
```

The health endpoint checks HTTP availability only. Tests use fresh in-memory SQLite databases. Development defaults to the existing `backend/instance/civicfix.db`. For a disposable demo, prefix the Flask command with `DATABASE_URL=sqlite:///:memory:`. Data then disappears on restart. Leave DATABASE_URL unset for normal local use. A random development key is generated unless SECRET_KEY is supplied. Keep credentials outside Git.

## What the numbers mean

See the [routing model card](docs/model-card.md) for evidence, review rules and the offline comparison of both saved models.

The [2024–25 sample audit](docs/sample-audit.md) covers the new 120,000-row sample, missing data, potential review workload and proposed evaluation splits.

The dashboard counts recommendations, including those later overridden. Human review counts flags at submission, including closed cases. Neither count measures outstanding work. Charts currently require a page reload after changes.

The live pipeline uses four structured fields. Additional details are stored separately and never sent to the classifier. The monthly sampling cap and NYC-specific labels limit transfer to other places. No Pakistani deployment or validated accuracy is claimed.

See the [architecture and migration plan](docs/migration.md) for the API inventory, schema, evidence, risks and next steps.

## PostgreSQL rehearsal

The [Phase 2 rehearsal guide](docs/postgresql.md) covers the isolated SQLite backup, PostgreSQL migration, restore drill and API checks. SQLite remains the default for the local demo. The rehearsal creates its own temporary databases and never needs a copy of your records.

See the [citizen API guide](docs/citizen-api.md) for versioned endpoints, limits and tracking privacy.
