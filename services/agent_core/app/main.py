"""Agent-core FastAPI application: auth and task management."""

import os
import logging

from fastapi import FastAPI
from contextlib import asynccontextmanager

from shared.database import init_db, close_db
from shared.exceptions import register_error_handlers
from shared.schemas import HealthStatus

from services.agent_core.utils.rate_limiter import RateLimitMiddleware

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("agent-core")

SERVICE_NAME = "agent-core"
SERVICE_VERSION = os.getenv("APP_VERSION", "1.0.0")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup: initialize DB tables. Shutdown: close DB connections."""
    logger.info("Starting %s v%s ...", SERVICE_NAME, SERVICE_VERSION)
    await init_db()
    logger.info("Database tables created / confirmed.")
    yield
    logger.info("Shutting down %s ...", SERVICE_NAME)
    await close_db()


app = FastAPI(
    title=SERVICE_NAME,
    version=SERVICE_VERSION,
    lifespan=lifespan,
)

# ── Global middleware ───────────────────────────────────────────────────────
app.add_middleware(RateLimitMiddleware)

# ── Global exception handlers ──────────────────────────────────────────────
register_error_handlers(app)

# ── Routers ────────────────────────────────────────────────────────────────
from services.agent_core.routes.auth import router as auth_router
from services.agent_core.routes.tasks import router as task_router

app.include_router(auth_router)
app.include_router(task_router)


# ── Health check ───────────────────────────────────────────────────────────


@app.get("/health", response_model=HealthStatus, tags=["System"])
async def health():
    return HealthStatus(
        service=SERVICE_NAME,
        version=SERVICE_VERSION,
    )
