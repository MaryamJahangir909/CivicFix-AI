# CivicFix citizen portal

The React client runs alongside the original Flask pages. This branch adds the public home, reporting and tracking views. Operations, sign-in and team pages still use Flask. The development proxy keeps requests on one browser origin. It forwards API requests to Flask on localhost and leaves database credentials with the backend.

## Local demo

Use Node 22.12+ or 24 LTS, npm and the existing Flask environment. Use only synthetic records. Start in the repository root after following the backend setup in the main README.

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

## Verification

Run `npm run build` in frontend. For the optional browser check, stop local servers on ports 5000 and 4173 and return to the repository root. With the Python environment active, run

```bash
python -m pip install playwright
python -m playwright install chromium
python -m scripts.check_portal
```

This launches an in-memory SQLite app and Vite preview. It checks desktop and phone layouts, form validation, human review, a seeded status change, public privacy and staff sign-in navigation. It does not test the full staff login workflow.

## Scope

The form options are a snapshot of the categorical encoder in civicfix_model.joblib, including the explicit ENCAMPMENT review option. Refresh the choices when the model changes. The original routing limitations still apply. The reference stays out of the page address, but the API uses a tracking URL. Protect server logs. The Vite server is for local development only. Deployment needs an HTTPS reverse proxy that routes Flask paths before falling back to the React index for client routes.
