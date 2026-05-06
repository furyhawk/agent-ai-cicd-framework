"""Workflow SQLAlchemy model."""

from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Integer, String, JSON, Text

from shared.database import Base


class Workflow(Base):
    __tablename__ = "workflows"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(255), nullable=False)
    steps = Column(JSON, nullable=False, default=list)
    status = Column(String(32), default="pending", index=True)
    current_step = Column(Integer, default=0)
    error = Column(Text, nullable=True)
    created_by = Column(String(64), nullable=False, index=True)
    created_at = Column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )
