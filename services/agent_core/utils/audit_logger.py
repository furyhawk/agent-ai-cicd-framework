"""Audit logging utility — sends structured events to the audit-service via HTTP."""

import json
import logging
import os
from typing import Any

import httpx

AUDIT_SERVICE_URL: str = os.getenv(
    "AUDIT_SERVICE_URL", "http://audit-service:8004"
)
_audit_client: httpx.AsyncClient | None = None

logger = logging.getLogger("audit_logger")


async def _get_client() -> httpx.AsyncClient:
    global _audit_client
    if _audit_client is None:
        _audit_client = httpx.AsyncClient(base_url=AUDIT_SERVICE_URL, timeout=5.0)
    return _audit_client


async def log_event(
    actor: str,
    action: str,
    resource: str,
    resource_id: str | None = None,
    detail: dict[str, Any] | None = None,
    ip_address: str | None = None,
    success: bool = True,
) -> None:
    """Fire-and-forget audit event to the audit-service."""
    payload = {
        "actor": actor,
        "action": action,
        "resource": resource,
        "resource_id": resource_id,
        "detail": detail or {},
        "ip_address": ip_address,
        "success": success,
    }
    try:
        client = await _get_client()
        resp = await client.post("/audit/events", json=payload)
        if resp.is_error:
            logger.warning("audit-service returned %s: %s", resp.status_code, resp.text)
    except Exception:
        logger.exception("Failed to send audit event (non-blocking).")
