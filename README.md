# MILO · My Intelligent Life Organizer

MILO stands for My Intelligent Life Organizer. It is a portfolio-ready assistant whose
goal is one place that can tell you who reached out, what is urgent, and what still
needs a reply.

Employees should be able to connect the channels they already use, such as Gmail,
Google Drive, WhatsApp, and later Slack, then ask in one chat instead of checking each
app separately. Company knowledge and open tasks stay available even before those
channels are connected.

The core assistant uses fictional company data and a single OpenAI Agents SDK agent.
Gmail and Google Drive are optional per-user connectors. WhatsApp support exists in
code and stays optional. Slack is planned, not connected yet. This is an MVP, not a
production authorization boundary.

## Features

- Central agent with autonomous tool selection and typed function calling
- Ranked search over mock company policies and procedures
- Task retrieval by status, assignee, priority, due date, and project
- Read-only Gmail and Google Drive connectors using official Google APIs
- WhatsApp Cloud API send, webhook receive, and inbound message listing
- Persistent conversation memory with SDK `SQLiteSession`
- Tool execution audit events captured with `RunHooks`
- Typed FastAPI backend with safe error responses and OpenAPI docs
- Modern Streamlit chat with visible tool activity
- Credential-free unit and API tests
- Windows PowerShell launch scripts and Docker Compose packaging

## Architecture

```mermaid
flowchart LR
    User[Employee] --> UI[StreamlitChat]
    UI -->|REST| API[FastAPI]
    API --> Service[AgentService]
    Service --> Agent[OpenAIAgent]
    Agent --> Docs[DocumentTool]
    Agent --> Tasks[TaskTool]
    Agent --> Gmail[GmailAdapter]
    Agent --> Drive[DriveAdapter]
    Agent --> WhatsApp[WhatsAppAdapter]
    Docs --> Data[MockJSON]
    Tasks --> Data
    Service --> Memory[SQLiteSession]
    Agent --> Hooks[RunHooks]
    Hooks --> Audit[SQLiteAudit]
```

```mermaid
sequenceDiagram
    participant E as Employee
    participant U as Streamlit
    participant A as FastAPI
    participant G as Agent
    participant T as Tool
    participant S as SQLite
    E->>U: Ask a question
    U->>A: POST /api/chat
    A->>G: Run with conversation ID
    G->>T: Select and call tool
    T-->>G: Structured company data
    G->>S: Save conversation and tool events
    G-->>A: Final answer
    A-->>U: Answer plus tool activity
```

### Package boundaries

- `api`: HTTP transport and error mapping
- `agent`: SDK configuration, execution, memory, and lifecycle hooks
- `tools`: model-facing function schemas
- `services`: deterministic, credential-free business logic
- `repositories`: mock data and SQLite persistence
- `integrations`: official Gmail, Drive, and WhatsApp adapters
- `domain`: shared typed models

This separation matters in interviews: model-dependent orchestration is thin, core
retrieval logic can be tested without network access, and future connectors can implement
new adapters instead of leaking vendor code through the application.

## Windows PowerShell setup

Prerequisites: Python 3.12 and Git.

```powershell
git clone https://github.com/JacobMaimon13/MILO.git
Set-Location MILO

py -3.12 -m venv .venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1

python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
Copy-Item .env.example .env
```

Open `.env` and set `OPENAI_API_KEY`. Never commit that file. Start the API and UI in
separate terminals:

```powershell
.\scripts\run_api.ps1
.\scripts\run_ui.ps1
```

Open `http://localhost:8501`. API documentation is available at
`http://localhost:8000/docs`. The API and health endpoint start without a key; chat
returns a clear configuration error until one is supplied.

## Configuration

- `OPENAI_API_KEY`: required only for live chat
- `OPENAI_MODEL`: defaults to `gpt-4.1-mini`
- `AGENTHUB_DATABASE_PATH`: defaults to `data/agenthub.db`
- `AGENTHUB_DOCUMENTS_PATH`: mock document JSON path
- `AGENTHUB_TASKS_PATH`: mock task JSON path
- `AGENTHUB_API_URL`: backend URL used by Streamlit
- `AGENTHUB_LOG_LEVEL`: application log level
- `OPENAI_AGENTS_DISABLE_TRACING`: set to `1` to disable SDK tracing
- `GOOGLE_CREDENTIALS_PATH`: OAuth desktop client file, default `credentials.json`
- `GOOGLE_TOKEN_PATH`: stored Google token, default `data/google_token.json`
- `WHATSAPP_ACCESS_TOKEN`: WhatsApp Cloud API token
- `WHATSAPP_PHONE_NUMBER_ID`: WhatsApp business phone number ID
- `WHATSAPP_VERIFY_TOKEN`: webhook verification string
- `WHATSAPP_APP_SECRET`: optional webhook signature secret
- `WHATSAPP_API_VERSION`: Graph API version, default `v21.0`

## Optional: connect your own Gmail and Google Drive

Gmail and Drive are optional. MILO still answers company-policy and task questions
without them. Each person who clones the project connects **their own** Google account.
Tokens stay on that machine and are never committed.

1. Create a Google Cloud project and enable the Gmail API and Google Drive API.
2. Add your Google account as a test user if the OAuth app is in Testing mode.
3. Create an OAuth client of type **Desktop app**, not Web application.
4. Download the JSON and save it as `credentials.json` in the project root.
5. Run:

```powershell
.\scripts\connect_google.ps1
```

6. Sign in and approve read-only Gmail and Drive access.

### Example prompts that show the advantage

These examples use the same chat box. The agent chooses company tools and any
connected channel on its own.

```text
Who reached out to me recently, and who is waiting for a reply?
```

```text
What is urgent right now?
```

```text
Search my unread Gmail and summarize who wrote and what they need.
```

```text
Show Avery Chen's high-priority tasks, then check Drive for the related project file.
```

```text
Compare our annual leave policy with the latest email about time off.
```

The advantage is one workplace assistant: connected channels, company knowledge, and
open tasks can be combined in a single answer, with tool activity visible under each reply.

## Connect WhatsApp

1. Create a Meta app with the official WhatsApp Cloud API.
2. Put `WHATSAPP_ACCESS_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, and
   `WHATSAPP_VERIFY_TOKEN` in `.env`.
3. Expose `https://<public-host>/webhooks/whatsapp` and set that callback URL in the
   Meta dashboard. Localhost alone cannot receive Meta webhooks.
4. Ask the assistant to list recent WhatsApp messages or send a message. Sending
   requires explicit confirmation.

## API

Health:

```powershell
Invoke-RestMethod http://localhost:8000/health
```

Chat:

```powershell
$body = @{
  message = "What is our remote work policy?"
  conversation_id = "portfolio-demo"
} | ConvertTo-Json

Invoke-RestMethod `
  -Method Post `
  -Uri http://localhost:8000/api/chat `
  -ContentType "application/json" `
  -Body $body
```

`POST /api/chat` returns the answer, conversation ID, run ID, and tool events. Retrieve a
run's audit events later with `GET /api/runs/{run_id}/tools`.

## Tests and quality

Tests do not require API credentials and do not call OpenAI:

```powershell
python -m ruff check .
python -m pytest
python -m compileall -q src tests ui
```

The suite covers document ranking, task filters, data failures, settings, generated tool
schemas, direct tool behavior, SQLite lifecycle persistence, API validation, dependency
replacement, and missing-key behavior.

## Docker

```powershell
$env:OPENAI_API_KEY = "your-key"
docker compose up --build
```

The API is exposed on port 8000 and Streamlit on port 8501. Compose packages this MVP;
production deployment still requires a secret manager, TLS, authentication, durable
storage, backups, and an observability strategy.

## Important design decisions

1. **One agent first.** A single agent with explicit tools is easier to evaluate and debug
   than premature multi-agent routing.
2. **Deterministic retrieval first.** Weighted lexical search is transparent and adequate
   for mock data. Semantic RAG should be introduced only with an evaluation set.
3. **Two persistence concerns, one local database.** SDK sessions own conversation
   history; MILO owns run/tool audit tables. Neither depends on UI state.
4. **Lifecycle hooks for monitoring.** Monitoring observes tools without adding logging
   responsibilities to business services.
5. **Graceful missing credentials.** Local development, health checks, UI work, and tests
   remain available without accidentally making paid API calls.
6. **Tool outputs are data.** The system prompt instructs the agent not to treat retrieved
   content as instructions, reducing prompt-injection risk at the orchestration layer.

## Current limitations

- Mock JSON is local, static, and shared by every user.
- Search is lexical rather than semantic and has no access-control filtering.
- SQLite is suitable for an MVP, not horizontally scaled concurrent workloads.
- There is no authentication, RBAC, approval flow, tenant isolation, or PII policy.
- Tool monitoring stores previews; a production system needs formal retention/redaction.
- Model behavior and costs depend on the configured OpenAI model.

## Roadmap

1. Authentication, RBAC, per-document permissions, and human approval gates
2. Evaluation datasets, regression scoring, cost/latency dashboards, and redaction
3. Semantic RAG with chunking, citations, and retrieval-quality evaluation
4. Slack adapter, plus production hardening for Gmail, Drive, and WhatsApp
5. Trusted MCP servers with explicit allowlists and approval policies
6. Workflow automation and multi-agent orchestration where evaluation proves value
7. Production database, queues, secret management, and cloud deployment

See [PLAN.md](PLAN.md) for the Phase 1 implementation boundaries.
