"""Workflow CRUD and execution routes."""

import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from services.agent_core.utils.dependencies import get_token_payload
from services.workflow_manager.models import Workflow
from shared.database import get_session
from shared.exceptions import NotFoundError
from shared.schemas import (
    PaginatedResponse,
    TokenPayload,
    WorkflowCreate,
    WorkflowOut,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/workflows", tags=["Workflows"])


def _workflow_to_schema(wf: Workflow) -> WorkflowOut:
    return WorkflowOut(
        id=wf.id,
        name=wf.name,
        steps=wf.steps,
        status=wf.status,
        current_step=wf.current_step,
        created_by=wf.created_by,
        created_at=wf.created_at,
        updated_at=wf.updated_at,
    )


@router.post("/", response_model=WorkflowOut, status_code=201)
async def create_workflow(
    payload: WorkflowCreate,
    request: Request,
    token_payload: TokenPayload = Depends(get_token_payload),
    db: AsyncSession = Depends(get_session),
):
    """Create a new workflow with defined steps."""
    workflow = Workflow(
        name=payload.name,
        steps=[s.model_dump() for s in payload.steps],
        status="pending",
        current_step=0,
        created_by=token_payload.sub,
    )
    db.add(workflow)
    await db.commit()
    await db.refresh(workflow)
    logger.info("Workflow %d created by %s", workflow.id, token_payload.sub)
    return _workflow_to_schema(workflow)


@router.get("/", response_model=PaginatedResponse)
async def list_workflows(
    request: Request,
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    token_payload: TokenPayload = Depends(get_token_payload),
    db: AsyncSession = Depends(get_session),
):
    """List workflows owned by the current user with pagination."""
    query = (
        select(Workflow)
        .where(Workflow.created_by == token_payload.sub)
        .order_by(Workflow.created_at.desc())
    )
    count_query = (
        select(func.count())
        .select_from(Workflow)
        .where(Workflow.created_by == token_payload.sub)
    )

    total = (await db.execute(count_query)).scalar()
    offset = (page - 1) * per_page
    result = await db.execute(query.offset(offset).limit(per_page))
    workflows = result.scalars().all()

    return PaginatedResponse(
        items=[_workflow_to_schema(w) for w in workflows],
        total=total,
        page=page,
        page_size=per_page,
    )


@router.get("/{workflow_id}", response_model=WorkflowOut)
async def get_workflow(
    workflow_id: int,
    request: Request,
    token_payload: TokenPayload = Depends(get_token_payload),
    db: AsyncSession = Depends(get_session),
):
    """Retrieve a single workflow by ID."""
    result = await db.execute(
        select(Workflow).where(
            Workflow.id == workflow_id,
            Workflow.created_by == token_payload.sub,
        )
    )
    workflow = result.scalar_one_or_none()
    if not workflow:
        raise NotFoundError("Workflow", str(workflow_id))
    return _workflow_to_schema(workflow)


@router.post("/{workflow_id}/execute", response_model=WorkflowOut)
async def execute_workflow(
    workflow_id: int,
    request: Request,
    token_payload: TokenPayload = Depends(get_token_payload),
    db: AsyncSession = Depends(get_session),
):
    """Start execution of a workflow by setting status to 'running'."""
    result = await db.execute(
        select(Workflow).where(
            Workflow.id == workflow_id,
            Workflow.created_by == token_payload.sub,
        )
    )
    workflow = result.scalar_one_or_none()
    if not workflow:
        raise NotFoundError("Workflow", str(workflow_id))

    if workflow.status not in ("pending", "failed", "cancelled"):
        from shared.exceptions import ConflictError
        raise ConflictError(
            f"Cannot execute workflow in status '{workflow.status}'."
        )

    workflow.status = "running"
    workflow.current_step = 0
    workflow.error = None
    workflow.updated_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(workflow)
    logger.info(
        "Workflow %d execution started by %s",
        workflow_id,
        token_payload.sub,
    )
    return _workflow_to_schema(workflow)


@router.post("/{workflow_id}/step", response_model=WorkflowOut)
async def advance_step(
    workflow_id: int,
    request: Request,
    token_payload: TokenPayload = Depends(get_token_payload),
    db: AsyncSession = Depends(get_session),
):
    """Advance the workflow to the next step."""
    result = await db.execute(
        select(Workflow).where(
            Workflow.id == workflow_id,
            Workflow.created_by == token_payload.sub,
        )
    )
    workflow = result.scalar_one_or_none()
    if not workflow:
        raise NotFoundError("Workflow", str(workflow_id))

    if workflow.status != "running":
        from shared.exceptions import ConflictError
        raise ConflictError("Workflow is not currently running.")

    next_step = workflow.current_step + 1
    if next_step >= len(workflow.steps):
        workflow.status = "completed"
        workflow.current_step = len(workflow.steps)
        logger.info("Workflow %d completed", workflow_id)
    else:
        workflow.current_step = next_step
        logger.info(
            "Workflow %d advanced to step %d",
            workflow_id,
            next_step,
        )

    workflow.updated_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(workflow)
    return _workflow_to_schema(workflow)
