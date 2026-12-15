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

### Phase 5 demo embedding setup

The default source root is `backend/app/data/demo/aurelia_demo_dataset/aurelia_demo_dataset/`. From `backend/`, install the optional index dependency and use a consistent clinic UUID for both commands. Set a valid `GEMINI_API_KEY` in the ignored local backend environment file.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-knowledge.txt
.\.venv\Scripts\python.exe -m app.knowledge --build --clinic-id <clinic-uuid>
.\.venv\Scripts\python.exe -m app.knowledge --search "How do I pay?" --clinic-id <clinic-uuid>
```

Add a document by adding its Markdown and a matching record in `knowledge_documents/document_manifest.json`, including its version, content and checksum. To remove a document from search, remove its manifest record. Run the same build command after either change. For a separate trusted corpus, pass the same `--corpus` path to both commands.

For the fictional Aurelia installation, opt in with `--synthetic-demo` on build, search and status commands. This mode is reserved for the demo clinic UUID and requires every manifest document to be marked synthetic. It indexes approved demo documents while preserving practitioner-review flags and references. The content is fictional and has no clinical verification.

```powershell
$clinicId = '550e8400-e29b-41d4-a716-446655440000'
.\.venv\Scripts\python.exe -m app.knowledge --build --synthetic-demo --clinic-id $clinicId
.\.venv\Scripts\python.exe -m app.knowledge --search "How do I pay?" --synthetic-demo --clinic-id $clinicId
.\.venv\Scripts\python.exe -m app.knowledge --status --synthetic-demo --clinic-id $clinicId
```

Generations live in `backend/.knowledge/<clinic-uuid>/generations/` by default and under `synthetic-demo/generations/` within that clinic directory for the opt-in corpus. Each generation contains `bm25.json`, `bm25.pkl`, Chroma, and a citation manifest. The build switches the active pointer after checking that Chroma and both BM25 artifacts contain the same chunk IDs. Search refuses a stale generation when the source corpus changes. Prior generations and embeddings remain on local disk. A source removal changes search results, while historical artifacts require separate retention cleanup.

From `backend/`, run `python -m app.knowledge` to preview eligible demo chunks locally. To warm the cache, set a replacement `GEMINI_API_KEY` in the ignored `backend/.env`, then run `python -m app.knowledge --warm --clinic-id <clinic-uuid> --timeout 30 --batch-size 8`. Use the backend virtual environment. The warm command sends only the prepared synthetic document text to Gemini.

Run the same command after an interruption. Each completed batch is committed to the installation's ignored `.knowledge/` directory. The cache matches model, dimensions, task, and text. Unchanged inputs reuse completed vectors, while changed or added inputs request new vectors. A provider timeout can leave the last in-flight batch unconfirmed, in which case the next run requests that batch again. Cache warming does not publish a searchable index.

- From `backend/`, run `.\.venv\Scripts\python.exe -m unittest discover -s tests -v`.
- From `frontend/`, run `npm.cmd run build`.
- From the repository root, run `docker compose config --quiet`.

## Phase 6 receptionist API

Use an authenticated staff session to call `POST /api/v1/conversations/{conversation_id}/messages/receptionist`. Send `conversation_id`, a caller-generated UUID in `request_id`, and `message`. Reuse the request ID when retrying the same message in the same conversation. A concurrent change returns HTTP 409 so the caller can retry against the updated transcript. The reply includes the detected intent, source citations when applicable, and a `requires_human` flag.

Set `RECEPTIONIST_PROVIDER` and `RECEPTIONIST_MODEL` with an enabled Gemini or Groq model. For example, use `gemini` and `gemini-3.1-flash-lite`. Keep credentials in the ignored environment file. Knowledge retrieval uses the existing Gemini embedding key and clinic-scoped strict Phase 5 index. For Compose, supply settings through the root environment and place the already-built clinic index in `backend/.knowledge/`. The backend needs write access to the mount because Chroma opens its local SQLite database in write mode.

Greeting, supported structured facts, and safety routes can respond without a text model. Policy and preparation responses use an exact excerpt from eligible knowledge. Sensitive, unknown, and unavailable answers raise the handoff flag. The existing PostgreSQL transcript holds conversation history and request receipts.

## Phase 7 website chat

The widget is available on the frontend home page. Use `http://localhost:3000` during local testing and match it in `AUTH_BROWSER_ORIGIN`. The Next.js rewrite serves widget requests under that same origin. The public cookie is path-scoped, HttpOnly, SameSite Strict, and Secure on HTTPS. Sessions expire after seven days. The backend resolves its singleton clinic and accepts neither a clinic ID nor a conversation ID from the browser. The chat limit is enforced per process, including IP and session budgets.

If development PostgreSQL is already configured, use that database. For a fresh local session, run Docker Desktop and create a separate database from the repository root. Keep this PowerShell terminal open so the API and owner setup share its environment.

```powershell
$pgName = "receptionist-widget-" + [guid]::NewGuid().ToString("N").Substring(0, 8)
$pgPassword = [guid]::NewGuid().ToString("N")
docker run --detach --name $pgName -e "POSTGRES_PASSWORD=$pgPassword" -e POSTGRES_DB=receptionist_dev -p 127.0.0.1::5432 postgres:17
if ($LASTEXITCODE -ne 0) { throw "PostgreSQL container did not start." }
$pgPort = (docker port $pgName 5432/tcp).Split(":")[-1]
$env:DATABASE_URL = "postgresql+psycopg://postgres:${pgPassword}@127.0.0.1:${pgPort}/receptionist_dev"
$env:AUTH_SIGNING_KEY = [guid]::NewGuid().ToString("N") + [guid]::NewGuid().ToString("N")
docker exec $pgName pg_isready -h 127.0.0.1 -U postgres -d receptionist_dev
```

Wait for `pg_isready` to report that it is accepting connections. For an empty database, run Alembic and then provision the clinic before starting Uvicorn:

```powershell
cd backend
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m app.bootstrap_owner --email owner@example.com --display-name "Clinic Owner" --clinic-name "Demo Clinic" --timezone Asia/Karachi --currency GBP
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

In a PowerShell terminal from the repository root, apply the migration and start the API using the configured development PostgreSQL database in `backend/.env`:

```powershell
cd backend
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

In a second PowerShell terminal from the repository root:

```powershell
cd frontend
npm.cmd run dev
```

Open the site and click **Chat with us**. Try “Hi”, “I’m interested in Lip Filler”, and “Pricing”. Create a service called Lip Filler in the staff dashboard first to test the exact price. Refresh and reopen chat to check history. Try a private window for a separate visitor and **End chat** to revoke the first session. “Can I speak to someone?” exercises the handoff decision. “Can I book tomorrow?” exercises booking intent without making a reservation. Knowledge answers require the strict Phase 5 index for that clinic and a configured text model.

The clinic name comes from the database. Optional `WIDGET_ASSISTANT_NAME`, `WIDGET_WELCOME`, `WIDGET_COLOR`, `WIDGET_POSITION`, and `WIDGET_LOGO_PATH` settings control presentation. Put a logo asset in `frontend/public/` and use its same-origin path. The normalized channel adapter accepts website and simulated WhatsApp and Instagram messages for development. Only the website route accepts live traffic.

With a disposable database URL exported as `TEST_DATABASE_URL`, run the backend regression suite from `backend/` using `.\.venv\Scripts\python.exe -m unittest discover -s tests -v`. From `frontend/`, run `npm.cmd run build`. For the mobile widget regression, set `$env:PLAYWRIGHT_CHANNEL = "chrome"` if Chrome is installed, or run `npx.cmd playwright install chromium`. Then run `npx.cmd playwright test`.

## Phase 8 booking

Apply Alembic revision `0005` via `alembic upgrade head` before opening the widget. For the opted-in Aurelia demo only, run `.\.venv\Scripts\python.exe -m app.seed_demo_booking` from `backend/` with the same local database URL you use for Uvicorn. This adds synthetic working hours and existing Aurelia service assignments. It preserves existing clinic hours, rules, and practitioner records. Production clinics supply their own schedule and booking policy.

Staff can use `/docs` on the local backend to see the authenticated practitioner, booking-rules, availability, and appointment operations. Configure clinic hours, practitioner shifts and breaks, service assignments, and booking rules before offering appointments. The website widget lists real slots under **Appointments** after a visitor opens a chat. A visitor can select a time and practitioner, provide a name and email, and confirm. The confirmation appears after PostgreSQL commits the booking. A visitor can also view, reschedule, or cancel eligible appointments from the same chat session.

Slot links expire after five minutes and a booking request ID can be replayed without creating a second appointment. Availability is checked again under the clinic row lock. Existing bookings with no practitioner assignment block overlapping time conservatively. The widget displays appointments in the clinic timezone and the database stores timezone-aware timestamps.

Services marked as requiring a deposit go to clinic staff for deposit arrangements. This phase does not collect payments or send external confirmation emails. Closing or losing the visitor chat session removes self-service access to its appointments; clinic staff can still manage them.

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
