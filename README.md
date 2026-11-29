# OfferTrust

OfferTrust is a web application for trusted hiring and offer verification. It
contains a React/Vite frontend and a FastAPI backend backed by PostgreSQL.

## Project layout

- `offertrust12/frontend` — React, TypeScript, Vite client
- `offertrust12/backend` — FastAPI API, SQLAlchemy models, and Alembic migrations
- `docker-compose.yml` — local PostgreSQL and Redis services

## Run locally

Prerequisites: Python 3.11 or newer, Node.js 20 or newer, npm, and Docker
Compose.

1. From the repository root, start PostgreSQL:

   ```powershell
   docker compose up -d db
   ```

2. In a terminal, configure and start the backend:

   ```powershell
   cd offertrust12\backend
   Copy-Item .env.example .env
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   alembic upgrade head
   uvicorn app.main:app --reload
   ```

   The API health check is at <http://localhost:8000/api/v1/health>; interactive
   API documentation is at <http://localhost:8000/docs>.

3. In a second terminal, start the frontend:

   ```powershell
   cd offertrust12\frontend
   npm ci
   $env:VITE_API_URL = "http://localhost:8000/api/v1"
   npm run dev
   ```

   Open the Vite URL shown in the terminal (normally
   <http://localhost:5173>).

## Deploy the API to Render

Deploy the backend as a **Web Service**. This project can use the Supabase
PostgreSQL database already configured for testing; you do not need to create a
second database on Render.

1. In Render, create a Web Service from this repository and set:

   - **Root Directory:** `offertrust12/backend`
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - **Health Check Path:** `/api/v1/health`

   The start command applies pending migrations before starting the API.
2. Add these environment variables to the Render service:

   | Variable | Value |
   | --- | --- |
   | `APP_ENV` | `production` |
   | `DEBUG` | `false` |
   | `DATABASE_URL` | Supabase PostgreSQL connection URI (use the Supabase pooler URI if required by your network) |
   | `JWT_SECRET_KEY` | A random secret of at least 32 characters |
   | `AUTH_REQUIRE_EMAIL_VERIFICATION` | `false` for the prototype |
   | `COOKIE_SECURE` | `true` |
   | `COOKIE_SAMESITE` | `none` when the Vercel frontend and Render API use different site domains |
   | `FRONTEND_URL` | Your deployed Vercel site URL, with no trailing slash |
   | `CORS_ORIGINS` | Your deployed Vercel site origin, with no trailing slash |

   Generate `JWT_SECRET_KEY` with a password manager or a cryptographically
   secure random generator; do not commit it to the repository. `JWT_SECRET_KEY`
   is needed for the app's login tokens, not just for production. The API
   normalizes Supabase/Render `postgresql://` URLs to the installed psycopg
   driver.
3. For durable user uploads, configure S3-compatible storage:

   - Set `STORAGE_BACKEND=s3`, `S3_BUCKET_NAME`, and `S3_REGION`.
   - Set `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY` as Render secrets (or
     use an attached AWS role). Set `S3_ENDPOINT_URL` only for an
     S3-compatible provider that requires a custom endpoint.

   The backend includes the `boto3` dependency for this adapter. The default
   local filesystem storage is ephemeral on Render unless you attach and
   configure a persistent disk; uploaded files may be lost on restart.
4. Deploy the service and verify `https://<your-render-service>.onrender.com/api/v1/health`
   returns `{"status":"ok","service":"offertrust-api"}`.

**Prototype email behavior:** email verification is disabled by default, and
the application does not send SMTP email. Verification and password-reset
messages, when those flows are invoked, are written to the backend logs.

## Deploy the frontend to Vercel

1. Import the repository into Vercel and configure the project:

   - **Root Directory:** `offertrust12/frontend`
   - **Framework Preset:** Vite
   - **Build Command:** `npm run build`
   - **Output Directory:** `dist`
   - **Install Command:** `npm ci`
2. Add the environment variable `VITE_API_URL` with the full API base URL:

   ```text
   https://<your-render-service>.onrender.com/api/v1
   ```

   Vite embeds this value at build time. Redeploy after changing it.
3. Deploy the project. Copy its production URL into the Render `FRONTEND_URL`
   and `CORS_ORIGINS` values above, then redeploy the Render service.
4. Verify the home page and a client-side route (for example `/login`) load
   directly. The included `vercel.json` rewrite sends SPA routes to
   `index.html`.

The frontend sends credentialed requests to the API. For HTTPS deployments,
set `COOKIE_SECURE=true`; `COOKIE_SAMESITE=none` is needed for cross-site
frontend/API domains. Some browsers restrict third-party cookies, so using
custom frontend and API domains under the same registrable domain is
recommended for the most reliable refresh-cookie behavior.

## Checks

Run the backend tests from `offertrust12/backend`:

```powershell
python -m pytest
```

Run the frontend type-check and production build from `offertrust12/frontend`:

```powershell
npm ci
npm run build
```
