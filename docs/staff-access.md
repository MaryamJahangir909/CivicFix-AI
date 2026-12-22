# Staff access foundation

Phase 3B requires an enabled system administrator for /admin and the entire /api/admin blueprint. Citizen requests and tracking remain public. Keep this prototype on localhost.

## Identity and scope

PostgreSQL roles control connections to the database. A staff account is a separate application identity. Never reuse database passwords for staff accounts.

Revision d93c2ea67f10 adds two tables. A department has a unique code, name and active flag. A user can have one staff_access row, disabled by default. No existing user is enrolled by the migration. Existing agency strings and historical decisions are preserved.

| User role | Required for staff sign-in | Access |
| --- | --- | --- |
| system_admin | Enabled enrollment with no department | All departments |
| department_admin | Enabled enrollment with an active department | Own department |
| staff | Enabled enrollment with an active department | Personally assigned cases |
| citizen or unknown | Ineligible | Public workflows only |

The identity service hashes new passwords with Werkzeug scrypt. It returns no identity for unknown, disabled or unsupported accounts. Password checks alone do not grant case access.

## Rollout

Review the migration before applying it with the migration account. The downgrade drops both new tables and would lose any enrollments. The isolated rehearsal checks a populated upgrade and restore. The Phase 2 importer remains restricted to the original five tables.

### First administrator on local PostgreSQL

With Flask stopped, confirm the Phase 3A revision is installed on civicfix_dev. Keep the runtime DATABASE_URL set to civicfix_app and a persistent random SECRET_KEY in a private, ignored .env. The bootstrap command targets only the local PostgreSQL instance on 127.0.0.1 port 5432. SQLite supports public demos and automated tests. Administrator provisioning targets PostgreSQL.

From the repository root with the virtual environment active, run

```bash
python -m scripts.bootstrap_admin
```

Use a new application username and password. The separate migrator password authorizes the database changes. In one transaction the command creates the first enabled administrator, grants civicfix_app read access to the four user fields needed for login and both access tables, and refuses repeat provisioning. No web registration route exists. Protect dumps containing password hashes.

```bash
python -m flask --app backend.app:create_app --env-file .env run --host 127.0.0.1
```

Open /admin and verify the redirect to /login. Sign in, then sign out. Signed-out API calls should return 401. Login, logout and admin writes require a CSRF token. New assignment and status records carry the authenticated actor ID. No department account may access this global dashboard.

### Limits

Signed cookies expire after 30 minutes. Sign-out clears the browser cookie. A copied cookie could still work until expiry unless enrollment is disabled. The local throttle allows ten attempts per minute across the process. Add shared rate limits and server-side revocation before a pilot. Use HTTPS and set CIVICFIX_HTTPS=1 behind a TLS endpoint. The UI expects same-origin requests. Full audit reporting and independent review remain pending.

## Phase 3C department queues

The migration from d93c2ea67f10 to c841cf530ad2 creates one table, assignment_scope. It links an assignment event to a department and optionally a staff member. The latest assignment ID determines current access. The earlier free-text Assign action records an agency only and clears any previous team access. Predictions and historical agency names never enroll a team. No old records are backfilled.

Keep Flask stopped during rollout. Verify a current backup before upgrading with the migration owner. Apply scripts/team_permissions.sql as civicfix_migrator on civicfix_dev after the upgrade. The script grants department creation and access to explicit routing events, without granting changes to user credentials or enrollments. Keep the normal application connection on civicfix_app.

1. As system administrator, open Departments and create a local department, for example OPS. Route a synthetic case to it from this page.
2. Provision each local account interactively with the migration owner. Each requires its own username, email and application password.

```bash
python -m scripts.bootstrap_admin --role department_admin --department OPS
python -m scripts.bootstrap_admin --role staff --department OPS
```

3. Choose Department and staff at sign-in. The lead can delegate to enabled staff in OPS. A staff member sees only individually assigned cases. Both can record status changes in their scope. System administration remains separate.
4. Transfer the same synthetic case to another department and confirm that the earlier team loses access. Disabling an enrollment or department also removes access on the next request.

The current demo supports creation and routing. Membership provisioning remains a local operator task. In-browser suspension, scoped history, pagination and a full audit of account administration remain future work. Dropping the scope table would lose the routing links.

### Checking reassignment without touching live requests

Run both routing scenarios from the repository root in the activated virtual environment.

```bash
env -u DATABASE_URL -u TEST_DATABASE_URL python -m pytest -q tests/test_api.py::test_department_routing_and_revocation
```

The tests use synthetic requests in memory. A transfer removes access from the previous department. Returning a delegated request to the same department keeps it visible to the manager and removes the previous worker's access. The complaint status stays unchanged. Repeating the current department or staff assignment in the team workspace leaves history unchanged. An intervening delegation makes a new department route a real handoff, even if the department code stays the same.
