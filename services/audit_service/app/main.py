"""Audit service: ingest and query structured audit events."""

import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI

from shared.database import close_db, init_db
from shared.exceptions import register_error_handlers
from shared.schemas import HealthStatus

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("audit-service")

SERVICE_NAME = "audit-service"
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

# ── Global exception handlers ──────────────────────────────────────────────
register_error_handlers(app)

# ── Routers ────────────────────────────────────────────────────────────────
from services.audit_service.routes.events import router as audit_router

app.include_router(audit_router)


# ── Health check ───────────────────────────────────────────────────────────


@app.get("/health", response_model=HealthStatus, tags=["System"])
async def health():
    return HealthStatus(
        service=SERVICE_NAME,
        version=SERVICE_VERSION,
    )
