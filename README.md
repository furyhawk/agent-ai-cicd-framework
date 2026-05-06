# Agentic AI CICD Framework

A production-ready, microservice-based CI/CD framework powered by **autonomous AI agents**. Each service operates independently, communicates via shared state in PostgreSQL, and can be deployed, scaled, and monitored independently.

---

## Architecture

```
┌──────────────┐     ┌────────────────┐     ┌──────────────────┐
│  Agent Core  │────▶│ Task Executor  │────▶│ Workflow Manager │
│  (Auth, CRUD)│     │ (Claim/Execute)│     │ (Steps/Advance)  │
└──────┬───────┘     └────────────────┘     └────────┬─────────┘
       │                                            │
       │             ┌────────────────┐              │
       └────────────▶│  Audit Service │◀─────────────┘
                     │ (Event Logging)│
                     └───────┬────────┘
                             │
                     ┌───────▼────────┐
                     │  PostgreSQL 16 │
                     │  (Shared DB)   │
                     └────────────────┘
```

| Service | Port | Responsibility |
|---------|------|----------------|
| **Agent Core** | `8000` | User registration / login (JWT), task CRUD with pagination |
| **Task Executor** | `8001` | Claim pending tasks and mark them complete |
| **Workflow Manager** | `8002` | Define multi-step workflows and advance through steps |
| **Audit Service** | `8003` | Ingest and query structured audit events |

### Design Principles

- **Microservices**: Each service is a standalone FastAPI application with its own lifecycle.
- **Shared Code**: Common database, exceptions, and schemas live in `shared/` and are installed via the project package.
- **Async by Default**: All endpoints use `async` with SQLAlchemy 2.0 + asyncpg for non-blocking database access.
- **JWT Auth**: Authentication is centralized in Agent Core; other services reuse the token validation utility.
- **Audit Trail**: Every meaningful state change is recorded as an audit event for traceability.

---

## Quick Start

### Prerequisites

- Python 3.12+
- Docker & Docker Compose (for containerised deployment)
- PostgreSQL 16 (local dev without Docker)

### 1. Clone & Install

```bash
git clone <repo-url> agentic-cicd
cd agentic-cicd

python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
```

### 2. Configure Environment

```bash
cp .env.example .env
# Edit .env with your settings (JWT secret, database URL, etc.)
```

### 3. Run Migrations & Start (Local)

```bash
# Ensure PostgreSQL is running and DATABASE_URL in .env is correct

# Start all services (each in its own terminal):
uvicorn services.agent_core.app.main:app       --port 8000 --reload
uvicorn services.task_executor.app.main:app    --port 8001 --reload
uvicorn services.workflow_manager.app.main:app --port 8002 --reload
uvicorn services.audit_service.app.main:app    --port 8003 --reload
```

### 4. Run with Docker Compose

```bash
docker compose up --build
```

Services will be available at:
- `http://localhost:8000` — Agent Core
- `http://localhost:8001` — Task Executor
- `http://localhost:8002` — Workflow Manager
- `http://localhost:8003` — Audit Service

---

## API Reference

### Agent Core (`/docs` at `http://localhost:8000/docs`)

| Method | Path | Description | Auth |
|--------|------|-------------|------|
| `POST` | `/auth/register` | Register a new user | No |
| `POST` | `/auth/login` | Login → returns JWT | No |
| `GET` | `/auth/me` | Current user profile | Bearer |
| `POST` | `/tasks` | Create a task | Bearer |
| `GET` | `/tasks` | List tasks (paginated) | Bearer |
| `GET` | `/tasks/{id}` | Get task details | Bearer |
| `GET` | `/health` | Service health | No |

### Task Executor (`/docs` at `http://localhost:8001/docs`)

| Method | Path | Description | Auth |
|--------|------|-------------|------|
| `POST` | `/execute/claim` | Claim a pending task | Bearer |
| `POST` | `/execute/{id}/complete` | Mark task complete | Bearer |
| `GET` | `/health` | Service health | No |

### Workflow Manager (`/docs` at `http://localhost:8002/docs`)

| Method | Path | Description | Auth |
|--------|------|-------------|------|
| `POST` | `/workflows` | Create a workflow | Bearer |
| `GET` | `/workflows` | List workflows | Bearer |
| `GET` | `/workflows/{id}` | Get workflow details | Bearer |
| `POST` | `/workflows/{id}/execute` | Start execution | Bearer |
| `POST` | `/workflows/{id}/advance` | Advance one step | Bearer |
| `GET` | `/health` | Service health | No |

### Audit Service (`/docs` at `http://localhost:8003/docs`)

| Method | Path | Description | Auth |
|--------|------|-------------|------|
| `POST` | `/audit/events` | Log an event | No |
| `GET` | `/audit/events` | List events (filterable, paginated) | No |
| `GET` | `/audit/events/{id}` | Get event by ID | No |
| `GET` | `/health` | Service health | No |

### Filters for Audit Events

Query parameters on `GET /audit/events`:
- `actor` — filter by actor name
- `resource` — filter by resource type
- `action` — filter by action name
- `success` — filter by success `/failure`

---

## Project Structure

```
├── .github/workflows/ci-cd.yml     # CI/CD pipeline
├── docker-compose.yml               # Multi-service orchestration
├── .env.example                     # Environment variable template
├── README.md                        # This file
├── setup.py / pyproject.toml        # Project metadata
│
├── shared/                          # Shared library (installed as part of the package)
│   ├── database/__init__.py         # Async SQLAlchemy engine, session, models
│   ├── exceptions/__init__.py       # Exception hierarchy + FastAPI error handlers
│   └── schemas/__init__.py          # Pydantic models (Health, Auth, Task, Workflow, Audit)
│
├── services/
│   ├── agent_core/                  # ── Auth / Task CRUD ──
│   │   ├── app/main.py              # FastAPI app with lifespan
│   │   ├── models/__init__.py       # User, Task SQLAlchemy models
│   │   ├── routes/auth.py           # Register, login, profile
│   │   ├── routes/tasks.py          # Task CRUD with pagination
│   │   └── utils/                   # jwt_utils, audit_logger, dependencies, task_helpers
│   │
│   ├── task_executor/               # ── Task claiming & completion ──
│   │   ├── app/main.py
│   │   ├── models/__init__.py       # Re-exports Task
│   │   └── routes/execute.py
│   │
│   ├── workflow_manager/            # ── Workflow definition & execution ──
│   │   ├── app/main.py
│   │   ├── models/__init__.py       # Workflow model
│   │   └── routes/workflows.py
│   │
│   └── audit_service/               # ── Audit event logging ──
│       ├── app/main.py
│       ├── models/__init__.py       # AuditLog model
│       └── routes/events.py
│
└── tests/                           # Integration tests
    ├── conftest.py                  # Fixtures (test DB, client, auth headers)
    ├── test_agent_core.py
    ├── test_task_executor.py
    ├── test_workflow_manager.py
    └── test_audit_service.py
```

---

## Testing

```bash
# Standalone (requires PostgreSQL on localhost:5432):
pytest -v --cov=services --cov=shared

# With Docker (spins up a disposable PostgreSQL):
docker compose -f docker-compose.test.yml up --abort-on-container-exit
```

### What's Covered

- **Agent Core**: Registration, login, JWT validation, task CRUD, pagination, error handling.
- **Task Executor**: Claim pending task, mark complete, validation (not found, already claimed).
- **Workflow Manager**: Create/list workflows, execute, step advancement, status tracking.
- **Audit Service**: Log event, list with filters, pagination, single event retrieval.
- **Shared**: Error handler registration, schema validation, DB init / close.

---

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `POSTGRES_USER` | `agentic` | DB user |
| `POSTGRES_PASSWORD` | `agentic_secret` | DB password |
| `POSTGRES_DB` | `agentic_cicd` | DB name |
| `DATABASE_URL` | *(see .env.example)* | Async PostgreSQL connection string |
| `JWT_SECRET_KEY` | *(required)* | Secret for signing JWTs |
| `JWT_ALGORITHM` | `HS256` | Signing algorithm |
| `JWT_EXPIRATION_HOURS` | `24` | Token expiration |
| `APP_VERSION` | `1.0.0` | Version reported in health checks |
| `AUDIT_SERVICE_URL` | `http://audit_service:8000` | Internal URL for audit HTTP client |
| `LOG_LEVEL` | `INFO` | Logging verbosity |

---

## Contributing

1. Fork the repository.
2. Create a feature branch: `git checkout -b feat/my-feature`.
3. Commit changes: `git commit -m "feat: add my feature"`.
4. Push: `git push origin feat/my-feature`.
5. Open a Pull Request.

All PRs must pass lint, type-check, and test stages. The CI pipeline runs automatically.

---

## License

MIT
