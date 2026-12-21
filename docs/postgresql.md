# PostgreSQL rehearsal

This exercise uses generated records. It leaves the normal development database in SQLite. The initial Alembic revision targets an empty PostgreSQL database. Never apply the initial downgrade to a populated database because it drops all five application tables.

## Repeat the check

Use a local Linux or WSL shell as a regular user with Bash, Python 3.12 and PostgreSQL 16 server and client binaries. Use a maintained patch release. No running database service is required. If Flask is already running, leave it in terminal one. In terminal two, start from this branch's repository root.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
export PATH="$(pg_config --bindir):$PATH"
initdb --version
python -m pytest -q
bash scripts/rehearse.sh
```

For the first pytest command leave TEST_DATABASE_URL unset. The shell script sets its own connection variables in a child process. Run the entire script with Bash. Do not source it or copy individual migration commands into a live database session.

The script creates a temporary loopback-only cluster on a free port. It uses SCRAM authentication with random credentials, private files and separate owners for civicfix_dev and civicfix_test. The test suite upgrades a unique schema per test and removes that schema afterward. The restore check uses a third database. The script stops and removes its temporary cluster on normal exit. If startup fails, check the temporary directory for logs and keep its contents private.

## What to look for

- Alembic reports no new upgrade operations after applying revision eff26a105203. An empty schema rollback and re-upgrade exercise both directions.
- SQLite's backup API copies the fixture and restores it to a new file. Integrity and foreign key checks run on each copy.
- A broken history link and a duplicate reference trigger PostgreSQL errors 23503 and 23505. Each failed transaction must leave all application tables empty.
- The valid transfer compares every value before and after commit, then probes the next ID in each sequence. The probes consume IDs only in the temporary cluster.
- A custom-format PostgreSQL dump is restored and all five tables plus the migration revision are compared. Pytest then exercises the API against a separate database.

| Synthetic table | Expected rows | Coverage |
| --- | ---: | --- |
| Users | 1 | Staff actor |
| Complaints | 2 | Anonymous and linked requests, Urdu text |
| Predictions | 2 | Review flag and recommendation |
| Assignments | 2 | Reassignment on the same complaint |
| Status history | 1 | Internal note and actor |

The rehearsal ran on PostgreSQL 16.2 and Python 3.12. All eight records matched. Eleven API tests passed on each database engine. These are small functional checks. They do not measure throughput, real data quality or production security.

## Before a real migration

1. Confirm the laptop operating system, checkout path, database path and actual schema. Keep records and secrets on the owner's computer. Review local changes before switching branches.
2. Pause writes and use a timestamped SQLite backup outside Git. Verify its restore, row counts, foreign keys, timestamps, string lengths and any unrecognised columns. The rehearsal assumes UTC only for known synthetic timestamps.
3. Prepare an empty persistent PostgreSQL target with a migration owner and a separate limited runtime role. Use a protected environment for DATABASE_URL with the postgresql+psycopg driver, verified TLS for remote hosts and a separate test database. The temporary loopback setup does not exercise remote TLS.
4. Adapt the importer to a verified, read-only backup. The rehearsal generates its own fixture and is intentionally unsuitable for importing personal data. Compare records, sequences and history, then check representative cases privately.
5. Keep SQLite authoritative until the owner approves a cutover. Preserve a recovery point and reconcile any subsequent writes before reverting. Do not use a schema downgrade as a data restore.
