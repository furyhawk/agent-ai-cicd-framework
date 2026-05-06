"""Audit event ingestion and query routes."""

import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from services.audit_service.models import AuditLog
from shared.database import get_session
from shared.exceptions import ValidationError
from shared.schemas import AuditEvent, AuditLogEntry, PaginatedResponse

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/audit", tags=["Audit"])


def _row_to_entry(row: AuditLog) -> AuditLogEntry:
    return AuditLogEntry(
        id=row.id,
        actor=row.actor,
        action=row.action,
        resource=row.resource,
        resource_id=row.resource_id,
        detail=row.detail or {},
        ip_address=row.ip_address,
        success=row.success,
        timestamp=row.timestamp,
    )


@router.post("/events", response_model=AuditLogEntry, status_code=201)
async def log_event(
    event: AuditEvent,
    request: Request,
    db: AsyncSession = Depends(get_session),
):
    """Ingest a single audit event."""
    ip = event.ip_address or request.client.host if request.client else None
    row = AuditLog(
        actor=event.actor,
        action=event.action,
        resource=event.resource,
        resource_id=event.resource_id,
        detail=event.detail,
        ip_address=ip,
        success=event.success,
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    logger.debug("Audit event logged: %s %s/%s", event.actor, event.action, event.resource)
    return _row_to_entry(row)


@router.get("/events", response_model=PaginatedResponse)
async def list_events(
    request: Request,
    actor: str | None = Query(None),
    resource: str | None = Query(None),
    action: str | None = Query(None),
    success: bool | None = Query(None),
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_session),
):
    """List audit events with optional filters and pagination."""
    filters = []
    if actor:
        filters.append(AuditLog.actor == actor)
    if resource:
        filters.append(AuditLog.resource == resource)
    if action:
        filters.append(AuditLog.action == action)
    if success is not None:
        filters.append(AuditLog.success == success)

    where = and_(*filters) if filters else True

    query = (
        select(AuditLog)
        .where(where)
        .order_by(AuditLog.timestamp.desc())
    )
    count_query = select(func.count()).select_from(AuditLog).where(where)

    total = (await db.execute(count_query)).scalar()
    offset = (page - 1) * per_page
    result = await db.execute(query.offset(offset).limit(per_page))
    rows = result.scalars().all()

    return PaginatedResponse(
        items=[_row_to_entry(r) for r in rows],
        total=total,
        page=page,
        page_size=per_page,
    )


@router.get("/events/{event_id}", response_model=AuditLogEntry)
async def get_event(
    event_id: int,
    request: Request,
    db: AsyncSession = Depends(get_session),
):
    """Retrieve a single audit event by ID."""
    from shared.exceptions import NotFoundError

    result = await db.execute(select(AuditLog).where(AuditLog.id == event_id))
    row = result.scalar_one_or_none()
    if not row:
        raise NotFoundError("AuditLog", str(event_id))
    return _row_to_entry(row)
