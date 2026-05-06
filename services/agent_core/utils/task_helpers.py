"""Helper to convert ORM Task to Pydantic TaskOut schema."""

from shared.schemas import TaskOut
from services.agent_core.models import Task


def task_to_schema(task: Task) -> TaskOut:
    return TaskOut(
        id=task.id,
        name=task.name,
        description=task.description or "",
        status=task.status,
        skill=task.skill,
        payload=task.payload or {},
        result=task.result,
        error=task.error,
        created_by=task.created_by,
        created_at=task.created_at,
        updated_at=task.updated_at,
    )
