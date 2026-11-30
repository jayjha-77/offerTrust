# OfferTrust

OfferTrust is a hiring platform prototype built around a practical question: how can candidates check an opportunity or an offer, while staying in control of who sees their compensation details?

Candidates can discover jobs, manage a profile and applications, and submit offer information for review. Recruiters can set up an organization profile and view hiring activity. Verification, consent, and fraud-reporting workflows are backed by API checks rather than trust in the browser alone.

## What you can do

- **Candidates** can register, edit their profile, manage resume and photo uploads, browse published jobs, apply, and review application updates.
- **Recruiters** can register, create an organization profile, view recruiter dashboard activity, and manage organization details and membership.
- **Candidates and recruiters** can use public directory and profile pages, subject to the profile owner's visibility settings.
- **Offer holders** can submit offer details and documents for verification. A public lookup shows limited verification information, not compensation details.
- **Candidates** can approve, reject, or revoke a recruiter’s request to view specific compensation fields. Approved access is time-limited, limited to those fields, and recorded.
- **Signed-in users** can report suspected fraud. Administrators can review reports and record investigation decisions.
- The community feed supports professional updates, with verification review available for selected update types.

## Roles and review gates

| Role | Main responsibilities |
| --- | --- |
| Candidate | Maintain a profile, apply to jobs, manage offers, and decide whether to share compensation details. |
| Recruiter | Manage an organization and its hiring activity. Recruiter membership is required for organization-scoped actions. |
| Placement coordinator | There is no separate placement-coordinator role in the current implementation. Coordinators need an account and permissions that fit the work they are doing. |
| Administrator | Review verification cases and fraud investigations. Admin-only actions are enforced by the API. |

An organization profile is public and starts as pending verification. Only verified organizations that are not blacklisted can publish jobs. Offer verification also depends on submitted evidence and an administrator's review; the current prototype does not use AI to decide whether an offer is genuine.

The recruiter dashboard summarizes jobs and applications. Full applicant review and status changes are available through the API, but the web interface does not yet provide a complete recruiter application-management workflow. Organization verification submission is also not self-service yet. These gates are intentional; do not mark an organization verified just to get a job listing through.

## Project layout

```text
offertrust12/
  backend/    FastAPI application, SQLAlchemy models, migrations, and tests
  frontend/   React and TypeScript application
screenshots/  A few screenshots of the current interface
docker-compose.yml
```

## Run it locally

You will need Python 3.11 or newer, Node.js with npm, and Docker Desktop (or another way to run PostgreSQL). Redis is included in the Compose file for deployments that need it; the default prototype settings run background tasks eagerly.

### 1. Start PostgreSQL

From the repository root:

```powershell
docker compose up -d db
```

The compose file creates a local database named `offertrust` with development credentials. Use different credentials outside a local development machine.

### 2. Configure and run the API

In PowerShell, from the repository root:

```powershell
Set-Location offertrust12\backend
Copy-Item .env.example .env
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Open `backend\.env` and set `JWT_SECRET_KEY` to a random secret of at least 32 characters. The example uses the local database started above. If you use another database, update `DATABASE_URL`; keep real credentials in `.env`, never in source control.

Apply the schema and start the API:

```powershell
alembic upgrade head
uvicorn app.main:app --reload
```

The API is available at `http://localhost:8000`; its interactive docs are at `http://localhost:8000/docs`.

### 3. Run the web app

In a second terminal, from the repository root:

```powershell
Set-Location offertrust12\frontend
npm ci
npm run dev
```

Open the local URL printed by Vite (usually `http://localhost:5173`). The frontend uses `http://localhost:8000/api/v1` by default. To point it elsewhere, create a frontend `.env` file and set `VITE_API_URL` to the API's versioned base URL, for example `https://api.example.test/api/v1`.

### Optional: add directory sample data

With the API environment configured and migrations applied, run this from `offertrust12\backend`:

```powershell
python -m app.seed_demo
```

This adds clearly labelled sample directory records; they are not login accounts. The command refuses to run when `APP_ENV=production`.

## Tests and production build

Run the backend tests from `offertrust12\backend`:

```powershell
python -m pytest
```

Build and type-check the frontend from `offertrust12\frontend`:

```powershell
npm run build
```

## Stack

- **Web:** React, TypeScript, Vite, React Router, TanStack Query, and Axios.
- **API:** FastAPI, Pydantic, and Uvicorn.
- **Data:** PostgreSQL, SQLAlchemy, and Alembic.
- **Authentication:** short-lived JWT access tokens, rotating refresh tokens, and Argon2 password hashing.
- **Uploads:** local storage by default, with optional S3-compatible storage. Uploaded documents and media are checked for size and file type.
- **Background work:** Celery and Redis are available; tasks run eagerly with the default prototype configuration.

## Screenshots

<p align="center">
  <img src="screenshots/home.png" alt="OfferTrust landing page" width="49%">
  <img src="screenshots/organization-directory.jpg" alt="Organization directory with sample organizations" width="49%">
</p>
<p align="center">
  <img src="screenshots/registration.png" alt="OfferTrust account registration page" width="49%">
</p>
