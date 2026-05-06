"""JWT token creation and verification utilities."""

import os
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt

from shared.exceptions import UnauthorizedError
from shared.schemas import TokenPayload

SECRET_KEY: str = os.getenv("JWT_SECRET_KEY", "change-me-in-production")
ALGORITHM: str = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES: int = int(
    os.getenv("JWT_EXPIRE_MINUTES", "60")
)


def create_access_token(
    subject: str,
    role: str = "user",
    expires_delta: timedelta | None = None,
) -> str:
    """Create a signed JWT access token."""
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    payload: dict[str, Any] = {
        "sub": subject,
        "exp": int(expire.timestamp()),
        "role": role,
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def verify_token(token: str) -> TokenPayload:
    """Decode and validate a JWT token; raises UnauthorizedError on failure."""
    try:
        decoded: dict[str, Any] = jwt.decode(
            token, SECRET_KEY, algorithms=[ALGORITHM]
        )
        return TokenPayload(
            sub=str(decoded.get("sub", "")),
            exp=int(decoded.get("exp", 0)),
            role=str(decoded.get("role", "user")),
        )
    except jwt.ExpiredSignatureError:
        raise UnauthorizedError("Token has expired.")
    except jwt.InvalidTokenError:
        raise UnauthorizedError("Invalid token.")
