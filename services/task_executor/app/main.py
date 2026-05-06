"""Task executor service: picks up tasks and simulates execution."""

from contextlib import asynccontextmanager
import logging
import os
from datetime import datetime, timezone

from fastapi import FastAPI, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from shared.database import init_db, close_db, get_session
from shared.exceptions import register_error_handlers
from shared.schemas import HealthStatus, TaskOut, TaskStatus

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("task-executor")

SERVICE_NAME = "task-executor"
SERVICE_VERSION = os.getenv("APP_VERSION", "1.0.0")
POLL_INTERVAL = int(os.getenv("POLL_INTERVAL_SECONDS", "10"))


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting %s v%s ...", SERVICE_NAME, SERVICE_VERSION)
    await init_db()
    yield
    await close_db()


app = FastAPI(
    title=SERVICE_NAME,
    version=SERVICE_VERSION,
    lifespan=lifespan,
)

register_error_handlers(app)

from services.task_executor.routes.execute import router as execute_router
app.include_router(execute_router)


@app.get("/health", response_model=HealthStatus, tags=["System"])
async def health():
    return HealthStatus(
        service=SERVICE_NAME,
        version=SERVICE_VERSION,
    )
