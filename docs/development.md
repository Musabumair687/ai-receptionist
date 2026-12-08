# Development

## Docker Compose

Start the Docker engine and run these commands from the repository root.

```powershell
docker compose config --quiet
docker compose up --build
```

Open <http://localhost:3000> and look for **Connected** under **Backend connection**. The backend health endpoint is <http://localhost:8000/api/v1/health>.

To override Compose defaults, copy the root `.env.example` to `.env`. `FRONTEND_PORT` and `BACKEND_PORT` change the published ports. The frontend proxies API requests to `http://backend:8000` inside Compose. Rebuild the frontend after changing `API_INTERNAL_URL`. Set `AUTH_BROWSER_ORIGIN` to the exact public browser origin if you use a custom address.

```powershell
docker compose ps
docker compose logs
docker compose down
```

## Run locally

Use Python 3.12 or later and Node.js 24 with npm. The Docker images use Python 3.13 and Node.js 24. In PowerShell, start FastAPI from the repository root.

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

In a second terminal from the repository root, start Next.js.

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

For local overrides, copy `backend/.env.example` to `backend/.env` or `frontend/.env.example` to `frontend/.env.local`. The root `.env` configures Compose. Git ignores all three override files.

The frontend uses the official Next.js App Router, TypeScript, and Tailwind starter configuration, with standalone output enabled for Docker. shadcn/ui is configured in `frontend/components.json`, and its generated button powers the connection retry control. The shared shadcn styles live in `frontend/src/app/globals.css`. From `frontend/`, use `npx.cmd shadcn@latest add <component>` to generate another component when needed.

## Checks

- From `backend/`, run `.\.venv\Scripts\python.exe -m unittest discover -s tests -v`.
- From `frontend/`, run `npm.cmd run build`.
- From the repository root, run `docker compose config --quiet`.

## Database migrations and tests

Provision a PostgreSQL database for the installation, then set `DATABASE_URL` in `backend/.env` using the Psycopg dialect shown in `backend/.env.example`. Apply migrations explicitly from `backend/`.

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m alembic current
.\.venv\Scripts\python.exe -m alembic check
```

Use `alembic upgrade head --sql` to preview the SQL before applying it. Downgrading the initial revision drops the nine application tables and their contents.

For integration tests, set `TEST_DATABASE_URL` to a dedicated disposable PostgreSQL database URL. The account needs permission to create and drop the temporary test schemas. Then run `.\.venv\Scripts\python.exe -m unittest discover -s tests -v` from `backend/`. The PostgreSQL-dependent tests are skipped when that variable is absent.

## Set up the first owner

Set `DATABASE_URL`, `AUTH_BROWSER_ORIGIN`, and `AUTH_SIGNING_KEY` in `backend/.env` for native development or in the root `.env` for Compose. For Compose, use a database address the backend container can reach. Use a fresh secret for each installation. Generate one with `python -c "import secrets; print(secrets.token_urlsafe(48))"`.

From `backend/`, install dependencies and apply migrations before running the interactive bootstrap.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m app.bootstrap_owner --email owner@example.com --display-name "Clinic Owner" --clinic-name "Example Clinic" --timezone Europe/London --currency GBP
```

From the repository root, the Compose equivalents are `docker compose run --rm backend python -m alembic upgrade head` and `docker compose run --rm backend python -m app.bootstrap_owner` with the same owner and clinic arguments.

Use the existing owner email when upgrading a Phase 2 installation with a single legacy owner. Omit the clinic arguments when the clinic already exists. The password prompt accepts 15 to 128 characters. Then open <http://localhost:3000/login>. Under **Staff**, create an activation link for each staff member and share it privately. Reissuing a link revokes existing access for that account.

For production, serve the UI and `/api/v1` through one HTTPS origin, keep the backend private to the proxy, and set `AUTH_BROWSER_ORIGIN` to that public origin without a trailing slash. Login throttling in the app is per process. With multiple workers or replicas, enforce a shared rate limit at the trusted ingress as well.
