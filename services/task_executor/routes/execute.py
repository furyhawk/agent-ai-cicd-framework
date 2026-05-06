"""Task executor routes — claim and execute tasks."""

import asyncio
import logging

from fastapi import APIRouter, Body, Depends
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from shared.database import get_session
from shared.schemas import TaskOut, TaskStatus, TokenPayload
from services.agent_core.utils.dependencies import get_token_payload
from services.task_executor.models import Task

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/execute", tags=["Execution"])


@router.post("/claim", response_model=TaskOut | None)
async def claim_next_pending_task(db: AsyncSession = Depends(get_session)):
    """Claim one pending task (set to running) and return it."""
    result = await db.execute(
        select(Task)
        .where(Task.status == TaskStatus.pending.value)
        .order_by(Task.created_at.asc())
        .limit(1)
    )
    task = result.scalar_one_or_none()
    if not task:
        return None

    task.status = TaskStatus.running.value
    await db.commit()
    await db.refresh(task)
    logger.info("Claimed task %d: %s", task.id, task.name)
    return task


@router.post("/{task_id}/complete", response_model=TaskOut)
async def complete_task(
    task_id: int,
    result_data: dict = Body(default={}),
    error: str | None = Body(default=None),
    db: AsyncSession = Depends(get_session),
    token_payload: TokenPayload = Depends(get_token_payload),
):
    """Mark a task as completed or failed."""
    result = await db.execute(select(Task).where(Task.id == task_id))
    task = result.scalar_one_or_none()
    if not task:
        from shared.exceptions import NotFoundError
        raise NotFoundError("Task", str(task_id))

    if error:
        task.status = TaskStatus.failed.value
        task.error = error
    else:
        task.status = TaskStatus.completed.value
        task.result = result_data

    await db.commit()
    await db.refresh(task)
    logger.info("Task %d completed with status=%s", task_id, task.status)
    return task
