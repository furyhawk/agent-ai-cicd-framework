"""FastAPI dependencies shared across agent-core routes."""

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from services.agent_core.utils.jwt_utils import verify_token
from shared.schemas import TokenPayload

_security = HTTPBearer()


async def get_token_payload(
    credentials: HTTPAuthorizationCredentials = Depends(_security),
) -> TokenPayload:
    """Extract and validate JWT from Bearer token."""
    return verify_token(credentials.credentials)
