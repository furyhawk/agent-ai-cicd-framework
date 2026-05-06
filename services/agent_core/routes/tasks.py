"""Task CRUD routes."""

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from services.agent_core.models import Task
from services.agent_core.utils.audit_logger import log_event
from services.agent_core.utils.dependencies import get_token_payload
from services.agent_core.utils.task_helpers import task_to_schema
from shared.database import get_session
from shared.exceptions import NotFoundError
from shared.schemas import (
    PaginatedResponse,
    TaskCreate,
    TaskOut,
    TokenPayload,
)

router = APIRouter(prefix="/tasks", tags=["Tasks"])


@router.post("/", response_model=TaskOut, status_code=201)
async def create_task(
    payload: TaskCreate,
    request: Request,
    token_payload: TokenPayload = Depends(get_token_payload),
    db: AsyncSession = Depends(get_session),
):
    """Create a new task."""
    task = Task(
        name=payload.name,
        description=payload.description,
        skill=payload.skill,
        status="pending",
        payload=payload.payload,
        created_by=token_payload.sub,
    )
    db.add(task)
    await db.commit()
    await db.refresh(task)

    await log_event(
        actor=token_payload.sub,
        action="TASK_CREATE",
        resource="task",
        resource_id=str(task.id),
        ip_address=request.client.host if request.client else None,
        success=True,
    )
    return task_to_schema(task)


@router.get("/", response_model=PaginatedResponse)
async def list_tasks(
    request: Request,
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    token_payload: TokenPayload = Depends(get_token_payload),
    db: AsyncSession = Depends(get_session),
):
    """List tasks owned by the current user with pagination."""
    query = (
        select(Task)
        .where(Task.created_by == token_payload.sub)
        .order_by(Task.created_at.desc())
    )
    count_query = (
        select(func.count())
        .select_from(Task)
        .where(Task.created_by == token_payload.sub)
    )

    total = (await db.execute(count_query)).scalar()
    offset = (page - 1) * per_page
    result = await db.execute(query.offset(offset).limit(per_page))
    tasks = result.scalars().all()

    return PaginatedResponse(
        items=[task_to_schema(t) for t in tasks],
        total=total,
        page=page,
        page_size=per_page,
    )


@router.get("/{task_id}", response_model=TaskOut)
async def get_task(
    task_id: int,
    request: Request,
    token_payload: TokenPayload = Depends(get_token_payload),
    db: AsyncSession = Depends(get_session),
):
    """Retrieve a single task by ID."""
    result = await db.execute(
        select(Task).where(
            Task.id == task_id, Task.created_by == token_payload.sub
        )
    )
    task = result.scalar_one_or_none()
    if not task:
        raise NotFoundError("Task", str(task_id))
    return task_to_schema(task)
