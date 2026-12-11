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

## Contact, conversation, message, and lead APIs

All business endpoints use the active user's clinic. Owners and staff can perform operational work. Only owners can archive or restore a contact.

| Path under `/api/v1` | Methods and behavior |
| --- | --- |
| `/contacts`, `/contacts/{id}` | Create, list, retrieve, and patch contact details. Normalize email and accept international E.164 phone numbers. Possible duplicates return `409` with candidate IDs. Set `allow_shared_identity: true` only after confirming that people share the identifier. |
| `/conversations`, `/conversations/{id}` | Create, list, retrieve, close, and reopen. Channels are `web`, `phone`, and `sms`. Reopening requires an active contact. |
| `/conversations/{id}/messages` | Append and list. Append requires an open conversation and active contact. The server attributes outbound messages to the current user. Optional outbound delivery status records a known outcome. |
| `/leads`, `/leads/{id}` | Create, list, retrieve, and patch summary, service, or status. A supplied conversation must belong to the same contact. New service associations require an active service. |

List responses return `items` and `next_cursor`, with 25 rows by default and at most 100. Use the returned cursor with the same filters. Contact filters are `q` for name, `email`, `phone_e164`, and archive `status`. Conversation filters are `contact_id`, `channel`, and `status`. Message history filters by `direction` and sorts oldest first. Lead filters are `contact_id`, `conversation_id`, `service_id`, `source`, and `status`.

Leads start at `new` and may advance to `contacted`, `qualified`, or `lost`. A `contacted` lead can become `qualified` or `lost`. A `qualified` lead can become `converted` or `lost`. Converted, lost, and legacy closed leads have terminal statuses.

Contact matching and writes share a clinic row lock. Other state-changing operations lock the contact before the conversation so archival and closure are consistent with incoming writes. The internal intake service can compose a contact, conversation, message, and explicitly requested lead in a savepoint inside one caller-managed transaction. It is available for a future channel integration to call. The REST endpoints each commit their own operation.
