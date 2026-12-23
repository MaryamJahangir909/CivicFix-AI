# Civnava citizen portal and operations dashboard

The React client runs alongside the original Flask pages. React provides the public portal, sign-in and all three staff workspaces. Flask checks the signed session, role, CSRF token and current assignment for protected actions. The development proxy keeps requests on one browser origin. It forwards API requests to Flask on localhost and leaves database credentials with the backend.

## Local demo

Use Node 20.19+, 22.12+ or 24 LTS, npm and the existing Flask environment. Use only synthetic records. Start in the repository root after following the backend setup in the main README.

In terminal 1, for a configured local PostgreSQL environment with an ignored .env file, run

```bash
source .venv/bin/activate
python -m flask --app backend.app:create_app --env-file .env run --host 127.0.0.1 --port 5000
```

In terminal 2, run

```bash
cd frontend
npm ci
npm test
npm run dev
```

Open http://127.0.0.1:5173/ for React. The original portal remains on port 5000. React submissions are real writes to the configured Flask database. Keep secrets out of the frontend directory.

## One sign-in for all staff

Open [Staff sign in](http://127.0.0.1:5173/login) with an enabled account. Flask returns the account role and the app opens its workspace. Use Citizen portal to go home and My workspace to return. Use separate browser profiles or sign out to switch accounts. See [staff access](../docs/staff-access.md) for account provisioning.

- System administrators land on /operations. Open Departments to create a team and route a synthetic request. Routing replaces any individual assignment.
- Department managers land on /team. Select a request in the department queue and assign it to an enabled member of that department.
- Staff also land on /team. My requests shows only current personal assignments. Open a request to update its status. Refresh the manager view to see the change.

The session endpoint is /api/v1/session. GET /api/v1/team supports q, status and page with up to 12 requests per page. POST /api/v1/team/departments creates a department. POST /api/v1/team/cases/<id> handles routing, delegation and progress updates. Access is checked on the server, including when a request is reassigned while the page is open.

## Administrator workspace

On the React origin, /admin redirects to /operations. The administrator logo returns to Overview. The original Flask dashboard remains available at http://127.0.0.1:5000/admin.

- Overview groups the filtered requests by current status. Pending combines submitted and under review. Flags refer to human review at intake and can include closed cases.
- Open workload counts the latest assignment on each unresolved, non-rejected request. Agency labels without a department scope are marked separately. A model suggestion alone leaves the case unassigned.
- Requests supports search by reference or category, ten rows per page, department and status filters, routing, status updates and optional internal notes. Routing replaces individual delegation. Only use synthetic cases for demonstrations.
- Insights groups submissions by borough and by the six most recent UTC months with matches. Dates filter submission time, including today in UTC. Use Refresh to retrieve changes from other workspaces.

The dashboard reads GET /api/admin/operations. Its filters are q, category, department (code), status, days (all, 7, 30 or 90), queue (pending, review or unassigned) and page. All filters are optional and apply together. Keep request identifiers out of shared logs.

## Reading and exporting Insights

System administrators can open /operations/insights. The page requests `insights=1` from the operations API. Filters apply to all matching submissions, independent of the register page.

- Open age uses elapsed 24-hour days since submission. Missing or future submission dates appear as unknown. These groups do not imply a service deadline.
- Average resolution time uses currently resolved requests with a latest recorded resolution between submission and the report time. Each request contributes once, including reopened cases resolved again. The display shows the sample size and a dash when there are no valid timings.
- Export CSV downloads the displayed summary and breakdowns from the last refresh. The mean is in seconds. Monthly totals cover the six most recent active months only. The export omits request rows, staff names and raw search text. It records whether a search was applied. Treat the file as internal because small groups can identify individuals.

## Verification

Run `npm run build` in frontend. For the optional browser check, stop local servers on ports 5000 and 4173 and return to the repository root. With the Python environment active, run

```bash
python -m pip install playwright
python -m playwright install chromium
python -m scripts.check_portal
```

This launches an in-memory SQLite app and Vite preview. It checks desktop and phone layouts, form validation, human review, a seeded status change, public privacy and staff sign-in navigation. It also checks a failed login, department creation, routing, manager delegation, staff queue visibility, status updates, filtering, sign-out and protected redirects using disposable accounts.

## Scope

The form options are a snapshot of the categorical encoder in civicfix_model.joblib, including the explicit ENCAMPMENT review option. Refresh the choices when the model changes. The original routing limitations still apply. The reference stays out of the page address, but the API uses a tracking URL. Protect server logs. The Vite server is for local development only. Deployment needs an HTTPS reverse proxy that forwards /api/, /static/ and /logout to Flask before falling back to the React index for client routes.
