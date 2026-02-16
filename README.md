 # Agentic AI Pipeline

 An end-to-end, production-shaped AI pipeline prototype for ingesting Microsoft 365 mail, extracting structured intent, and supporting human review. The backend is FastAPI + SQLAlchemy, workers process queue jobs, and the frontend is Vite + React.

 ## What this project demonstrates
 This is a production-shaped, asynchronous AI pipeline rather than a simple synchronous LLM demo.
 Many AI demos collapse ingestion, reasoning, and response into a single synchronous step. Real systems require durability, retries, lifecycle management, and observability.

 It shows how to:
 - Ingest real-world events via Microsoft Graph webhooks
 - Decouple ingestion from processing using a durable queue
 - Run background workers for controlled LLM execution
 - Persist structured outputs
 - Support human-in-the-loop review
 - Manage subscription renewal and sync lifecycles

 Instead of:
 `Webhook → LLM → Response`

 This project models:
 `Webhook → Queue → Worker → LLM → Database → Review UI`

 The LLM is part of a system, not the system itself.

## System overview

<img src="./docs/email_list.png" width="1000" />

Incoming emails are ingested, classified, scored, and queued for review before any downstream automation is allowed.

## Schema-driven workflow model

This system treats structured data as a contract.

Each intent defines a set of extraction fields. In OBSERVE mode, the system can propose new fields and allow schema evolution. In ACTIVE mode, the schema is locked and only approved fields are extracted.

Automation (file exports, auto-replies, downstream integrations) relies on deterministic field validation rather than raw model output.

This separation ensures that AI interpretation is gated by explicit structure before mutating operational systems.

The system treats external integrations (file exports, replies, folder moves) as state mutations that must be validated against an explicit schema contract.

Field extraction configuration is mailbox-scoped and intent-scoped:
<img src="./docs/field_extraction.png" width="1000" />

## Human review & validation

<img src="./docs/email_review.png" width="1000" />

Each email shows predicted intent, confidence, extracted fields, and the exact payload sent to the LLM.
Users can mark classifications correct/incorrect before automation proceeds.
The system is deliberately split into ingestion, processing, validation, and review layers.

 ## Architecture overview
 - Backend: FastAPI + SQLAlchemy
 - Workers: Background queue processors
 - Queue: Azure Storage Queue
 - LLM layer: OpenAI-compatible API
 - Frontend: Vite + React UI

 ## Mailbox lifecycle & modes

<img src="./docs/mailboxes.png" width="1000" />

Mailboxes can operate in OBSERVE mode (schema evolution) or ACTIVE mode (locked schema and controlled automation).
Subscriptions, ingestion state, and lifecycle events are explicitly managed.

 ## What this project is not
 This is not:
 - A fully production-hardened enterprise mail processing system
 - A generalized multi-agent orchestration framework
 - A scale-optimized distributed architecture
 - A security-complete Microsoft 365 template

 It is intentionally explicit and inspectable, focused on demonstrating architectural patterns clearly.

## System insights

<img src="./docs/stats.png" width="1000" />

High-level counters provide visibility into mailbox volume, token usage, and intent distributions.


## Production readiness
This project is production-shaped, but not production-hardened. Here is a quick snapshot:

### Already implemented
- End-to-end pipeline: webhook ingestion, queue, workers, persistence, and review UI
- Structured intent extraction with human feedback loop
- Subscription lifecycle management and mailbox modes
- Configurable settings and export formats
- Structured logging with request correlation
- Basic security headers and configurable frontend CSP
- Webhook dedupe/idempotency and payload validation

### Typical hardening work (not yet implemented)
- Observability: distributed tracing, dashboards, and alerting
- Queue hardening: DLQ handling, idempotency, and backpressure controls
  - DLQ (dead-letter queue) is a secondary queue used to capture poison/failed messages after repeated retries.
- Security hardening: secret management and environment isolation
- Data governance: retention policies, PII redaction, and audit logging
- Testing depth: contract tests, load tests, and UI e2e coverage

### Future hardening checklist
- Observability: OpenTelemetry traces, structured log fields, metrics dashboards, alerting thresholds
- Queue: DLQ queue + replay tooling, max-attempts, exponential backoff, idempotency keys
- Webhooks: signature validation (when applicable), replay windows, strict schema validation
- Security: secrets vault, least-privilege roles, network isolation, CSP tuning for production
- Data: retention windows, PII redaction, audit trail for human review actions
- Testing: contract tests for Graph/queue, load tests for worker throughput, UI e2e flows

 ## Prerequisites
 - Python 3.11+ (recommended) with `pip`
 - Node.js 20+ with `npm`
 - An Azure Storage Queue connection string (or Azurite, see notes)
 - A Microsoft Entra app registration with Graph permissions (for M365 ingestion)
 - An OpenAI API key (for intent extraction)
 - `ngrok` (or similar) to expose the webhook endpoint for Microsoft Graph

 ## Repo layout
 - [backend/](backend/) FastAPI API + workers
 - [frontend/](frontend/) Vite + React UI

 ## Environment variables
 Create two env files:

 ### Backend: [backend/.env](backend/.env)
 ```env
 # App
 APP_TITLE=Agentic AI Pipeline
 APP_VERSION=0.0.1
 LOG_LEVEL=INFO
 LOG_PII=false
 APP_TIMEZONE=UTC

 # Database
 DATABASE_URL=sqlite:///./app.db

 # CORS (comma-separated)
 CORS_ORIGINS=http://localhost:5173

 # Azure Storage Queue
 AZURE_QUEUE_CONN=DefaultEndpointsProtocol=...;AccountName=...;AccountKey=...;EndpointSuffix=core.windows.net
 AZURE_QUEUE_NAME=email-jobs

 # Microsoft 365 / Graph
 M365_TENANT_ID=xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx
 M365_CLIENT_ID=xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx
 M365_CLIENT_SECRET=your-app-secret
 M365_GRAPH_BASE=https://graph.microsoft.com/v1.0
 PUBLIC_BASE_URL=https://<your-ngrok-subdomain>.ngrok-free.app
 M365_CLIENT_STATE=agentic-ai-pipeline-demo

 # OpenAI
 OPENAI_API_KEY=sk-...
 OPENAI_MODEL=gpt-4.1-mini
 OPENAI_TIMEOUT_SECONDS=30
 OPENAI_MAX_RETRIES=3
 OPENAI_RETRY_BACKOFF_SECONDS=1.0

 # Subscription intervals
 SUBSCRIPTION_RENEW_INTERVAL_SECONDS=10800
 SUBSCRIPTION_RENEW_THRESHOLD_HOURS=4
 SUBSCRIPTION_SYNC_LOOKBACK_HOURS=24
 ```

 ### Frontend: [frontend/.env](frontend/.env)
 ```env
 VITE_API_BASE_URL=http://localhost:8000
 VITE_CSP=default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self' data:; connect-src 'self' http://localhost:* ws://localhost:*; base-uri 'self'; form-action 'self'; frame-ancestors 'none'
 ```

 ## Install
 ```bash
 # Backend
 cd backend
 python -m venv venv
 venv\Scripts\activate
 pip install -r requirements.txt

 # Frontend
 cd ../frontend
 npm install
 ```

## Run (local)
You will typically run 3-4 terminals.

 ### 1) Backend API
 ```bash
 cd backend
 venv\Scripts\activate
 uvicorn app.main:app --reload
 ```

 ### 2) Queue worker
 ```bash
 cd backend
 venv\Scripts\activate
 python -m workers.worker
 ```

### 3) Subscription renewer (optional)
 ```bash
 cd backend
 venv\Scripts\activate
 python -m workers.subscription_renewer
 ```

The queue worker already performs periodic subscription renewal. Run the dedicated renewer if you want renewals to continue even when the queue worker is not running.

 ### 4) Frontend
 ```bash
 cd frontend
 npm run dev
 ```

 Open the UI at http://localhost:5173.

 ## M365 webhook setup (ngrok)
 Microsoft Graph must reach your local webhook:

 1) Start ngrok in another terminal:
 ```bash
 ngrok http 8000
 ```

 2) Copy the HTTPS forwarding URL and set `PUBLIC_BASE_URL` in [backend/.env](backend/.env), then restart the API.

 3) Create a subscription via the UI or the API:
 `POST /api/integrations/m365/subscriptions` with `{ "mailbox": "user@domain.com" }`.

 Graph will call `GET/POST /webhooks/m365` for validation and notifications.

 ## M365 app registration checklist
 - Register an app in Microsoft Entra ID.
 - Create a client secret and copy it to `M365_CLIENT_SECRET`.
 - Add Microsoft Graph **Application** permissions:
   - `Mail.Read` (read inbox messages)
   - `Subscriptions.ReadWrite.All` (create/renew subscriptions)
 - Grant admin consent for the tenant.
 - Set `M365_TENANT_ID` and `M365_CLIENT_ID` from the app registration.

 Useful links:
 - https://learn.microsoft.com/entra/identity-platform/quickstart-register-app
 - https://learn.microsoft.com/graph/permissions-reference
 - https://learn.microsoft.com/graph/api/resources/subscription

 Least-privilege note: if you only need specific mailboxes, use application access policies to scope mailbox access.
 See https://learn.microsoft.com/graph/auth-limit-mailbox-access

 ## Notes
 - If `AZURE_QUEUE_CONN` is empty, the backend and worker will fail at startup. Use a real Azure Storage Queue connection string or run Azurite locally and point `AZURE_QUEUE_CONN` at it.
 - Azurite docs: https://learn.microsoft.com/azure/storage/common/storage-use-azurite
 - The default database is SQLite at `backend/app.db`.
 - If you change `VITE_API_BASE_URL`, restart the frontend.
- Email exports only run in `ACTIVE` mode and require a `storage_location` setting (a local filesystem path, not a URL).
- Mailbox export format defaults to `csv` and can be set to `csv`, `xlsx`, or `json` per mailbox.
- Settings include `storage_location` and `m365_sync_lookback_hours`.


## Tests

Notes:
- Backend tests run against a temporary SQLite database and do not require Azure or Graph credentials.
- Frontend tests use Vitest + React Testing Library and mock API calls, so the backend does not need to be running.

### Backend
```bash
cd backend
venv\Scripts\activate
pytest
```

### Frontend
```bash
cd frontend
npm test
```

 ## Mailbox modes and field configs
 - Mailboxes default to `OBSERVE` mode (schema discovery and calibration).
 - Set a mailbox to `ACTIVE` to lock schema and enable production-safe automation.
 - Field configs can be defined per mailbox+intent to control extraction fields.

 ## API surface (high level)
 - Emails: list, detail, feedback, rerun
   - `GET /api/emails`
   - `GET /api/emails/{id}`
   - `POST /api/emails/{id}/feedback`
   - `POST /api/emails/{id}/rerun`
- Intents: list, create, update, delete, reassign
   - `GET /api/intents`
   - `POST /api/intents`
  - `PATCH /api/intents/{id}`
  - `DELETE /api/intents/{id}`
  - `POST /api/intents/{id}/reassign`
 - M365 integration
   - Subscriptions: `GET/POST /api/integrations/m365/subscriptions`
   - Subscription delete: `DELETE /api/integrations/m365/subscriptions/{subscription_id}`
   - Mailboxes: `GET/POST/DELETE /api/integrations/m365/mailboxes`
   - Mailbox mode: `PATCH /api/integrations/m365/mailboxes/{mailboxId}/mode`
   - Mailbox export format: `PATCH /api/integrations/m365/mailboxes/{mailboxId}/export-format`
   - Mailbox move intent folders: `PATCH /api/integrations/m365/mailboxes/{mailboxId}/move-intent-folders`
   - Mailbox auto-reply: `PATCH /api/integrations/m365/mailboxes/{mailboxId}/auto-reply`
   - Mailbox sync: `POST /api/integrations/m365/sync`
   - Mailbox intent fields:
     - `GET /api/integrations/m365/mailboxes/{mailboxId}/intents/{intentId}/fields`
     - `PATCH /api/integrations/m365/mailboxes/{mailboxId}/intents/{intentId}/fields`
 - Settings: `GET/PUT /api/settings`
 - Stats: `GET /api/stats`

 ## Helpful endpoints
 - `GET /health` basic health
 - `GET /ready` DB connectivity
 - `GET /api/emails` list emails
 - `GET /api/intents` list intents
 - `POST /api/emails/{id}/feedback` submit review feedback
 - `GET /api/integrations/m365/subscriptions` list Graph subscriptions
