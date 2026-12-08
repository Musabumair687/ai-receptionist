# Architecture

Next.js serves the clinic UI and proxies browser requests under `/api/v1` to FastAPI. Docker Compose builds both services and publishes their ports on the local machine.

```text
Browser ── page request ──> Next.js at localhost:3000
Browser ── /api/v1 ──> Next.js proxy ──> FastAPI ──> PostgreSQL
```

The frontend uses TypeScript, Tailwind CSS, and shadcn/ui. `frontend/src/lib/api.ts` sends same-origin requests. Set `API_INTERNAL_URL` when building the frontend to target the backend. The Compose build uses `http://backend:8000`.

FastAPI loads settings from environment variables or `backend/.env` during local development. The versioned router exposes `GET /api/v1/health`, which returns HTTP 200 with `{"status":"ok"}`. CORS uses exact browser origins and defaults to `http://localhost:3000`.

## Authentication and configuration

Each installation has one clinic and an independent PostgreSQL database. FastAPI uses synchronous SQLAlchemy 2 and Psycopg. Alembic migrations run separately from application startup. The public health endpoint is a process check.

An interactive deployment command provisions the first owner. Owners create staff and share short-lived activation links privately. Staff choose their passwords, which the backend hashes with Argon2id. Owners manage clinic profile, hours, services, AI configuration, and staff. Staff can read the clinic profile, hours, and active services.

The browser keeps a ten-minute signed access token in memory. FastAPI validates the signature and consults the current user and session on every protected request. A host-only, HttpOnly refresh cookie uses SameSite=Lax, a path of `/api/v1/auth`, and Secure over HTTPS. Cookie-based endpoints verify the exact browser origin and require a custom request header. Refresh rotation and replay detection use a PostgreSQL transaction. Sessions expire after seven idle days or thirty total days. Logout, replay detection, staff archival, and issuing new staff credentials revoke the affected sessions.

Business hours use local wall time in the clinic's IANA timezone. Service prices use integer minor units in the configured currency. AI settings store only the receptionist's configuration, with execution scheduled for a later phase.
