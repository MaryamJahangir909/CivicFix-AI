# Staff access foundation

Phase 3A prepares identity checks. The existing administrative pages and APIs still allow anonymous requests. Keep this prototype on localhost.

## Identity and scope

PostgreSQL roles control connections to the database. A staff account is a separate application identity. Never reuse database passwords for staff accounts.

Revision d93c2ea67f10 adds two tables. A department has a unique code, name and active flag. A user can have one staff_access row, disabled by default. No existing user is enrolled by the migration. Existing agency strings and historical decisions are preserved.

| User role | Required for staff sign-in | Planned access |
| --- | --- | --- |
| system_admin | Enabled enrollment with no department | All departments |
| department_admin | Enabled enrollment with an active department | Own department |
| staff | Enabled enrollment with an active department | Personally assigned cases |
| citizen or unknown | Ineligible | Public workflows only |

The identity service hashes new passwords with Werkzeug scrypt. It returns no identity for unknown, disabled or unsupported accounts. Password checks alone do not grant case access.

## Rollout

Review the migration before applying it with the migration account. The downgrade drops both new tables and would lose any enrollments. The isolated rehearsal checks a populated upgrade and restore. The Phase 2 importer remains restricted to the original five tables.

Before enabling staff login, provision an initial administrator through a local, password-prompting command. Give the runtime role only the required read access to identity fields. Protect existing admin routes and API endpoints together, recheck enrollment on each request, require CSRF protection for changes and test anonymous denial. Scope queries by verified assignments before admitting department users. Leave historical actor fields empty when the actor is unknown.
