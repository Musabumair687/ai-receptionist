# AI Receptionist

AI Receptionist is a clinic receptionist prototype. The clinic dashboard supports owner and staff sign-in and lets owners manage clinic details, business hours, services, staff, and AI receptionist settings.

## Run with Docker

Install Docker with the Compose plugin, start the Docker engine, and run this command from the repository root.

```powershell
docker compose up --build
```

Open the frontend at <http://localhost:3000>. The backend health endpoint is <http://localhost:8000/api/v1/health> and returns `{"status":"ok"}`.

To use the dashboard, configure PostgreSQL and provision the first owner using the [development guide](docs/development.md#set-up-the-first-owner), then open <http://localhost:3000/login>.

Run `docker compose down` from the repository root to stop the services. See the [development guide](docs/development.md) for local installation, configuration, and tests.

## Project layout

- `backend/` contains FastAPI and its tests.
- `frontend/` contains the Next.js application.
- `docs/` contains the [architecture](docs/architecture.md) and development notes.
