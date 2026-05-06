"""Shared Pydantic schemas used across all microservices."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Optional
from pydantic import BaseModel, Field


# ── Health ─────────────────────────────────────────────────────────────────


class HealthStatus(BaseModel):
    service: str
    status: str = "healthy"
    version: str = "1.0.0"
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    database: str = "connected"


# ── Auth ───────────────────────────────────────────────────────────────────


class TokenPayload(BaseModel):
    sub: str
    exp: int
    role: str = "user"


class LoginRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int = 3600


class UserCreate(BaseModel):
    username: str = Field(..., min_length=3, max_length=64)
    password: str = Field(..., min_length=8)
    role: str = "user"


class UserOut(BaseModel):
    id: int
    username: str
    role: str
    disabled: bool = False

    class Config:
        from_attributes = True


# ── Tasks ──────────────────────────────────────────────────────────────────


class TaskStatus(str, Enum):
    pending = "pending"
    running = "running"
    completed = "completed"
    failed = "failed"
    cancelled = "cancelled"


class TaskCreate(BaseModel):
    name: str = Field(..., max_length=255)
    description: str = ""
    payload: dict[str, Any] = Field(default_factory=dict)
    skill: str = "default"


class TaskOut(BaseModel):
    id: int
    name: str
    description: str
    status: TaskStatus
    skill: str
    payload: dict[str, Any]
    result: Optional[dict[str, Any]] = None
    error: Optional[str] = None
    created_by: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# ── Workflows ──────────────────────────────────────────────────────────────


class WorkflowStep(BaseModel):
    step_id: str
    action: str
    params: dict[str, Any] = Field(default_factory=dict)


class WorkflowCreate(BaseModel):
    name: str = Field(..., max_length=255)
    steps: list[WorkflowStep] = Field(..., min_length=1)


class WorkflowOut(BaseModel):
    id: int
    name: str
    steps: list[dict[str, Any]]
    status: str
    current_step: int = 0
    created_by: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# ── Audit ──────────────────────────────────────────────────────────────────


class AuditEvent(BaseModel):
    actor: str
    action: str
    resource: str
    resource_id: Optional[str] = None
    detail: dict[str, Any] = Field(default_factory=dict)
    ip_address: Optional[str] = None
    success: bool = True


class AuditLogEntry(AuditEvent):
    id: int
    timestamp: datetime

    class Config:
        from_attributes = True


# ── Pagination ─────────────────────────────────────────────────────────────


class PaginatedResponse(BaseModel):
    items: list[Any]
    total: int
    page: int = 1
    page_size: int = 50
