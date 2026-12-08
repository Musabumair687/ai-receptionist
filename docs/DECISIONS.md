# Technical decisions

| Decision | Approved scope |
| --- | --- |
| Application stack | FastAPI for the backend and Next.js with TypeScript and Tailwind CSS for the frontend. |
| API versioning | Application routes use `/api/v1`. Phase 1 exposes `GET /api/v1/health`. |
| Frontend integration | Backend requests go through `frontend/src/lib/api.ts`. |
| UI foundation | Use official Next.js starter configuration and initialize shadcn/ui for reusable frontend components. |
| Local orchestration | Docker Compose starts the frontend and backend. PostgreSQL, Redis, and Celery are deferred. |
| Environment configuration | Example files document configuration. Real environment files and credentials stay out of Git. |
| Installation isolation | Keep one clinic profile and one PostgreSQL database per installation. |
| Authentication | Use Argon2id, short-lived signed access tokens, and PostgreSQL-backed rotating refresh sessions. The browser uses a same-origin proxy and an HttpOnly refresh cookie. |
| Permissions | Owners manage configuration and staff. Staff can read clinic details, business hours, and active services. FastAPI enforces permissions. |
