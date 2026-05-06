"""Authentication routes — login, register, token refresh."""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
import bcrypt as _bcrypt

from shared.database import get_session
from shared.schemas import LoginRequest, TokenResponse, UserCreate, UserOut
from shared.exceptions import ConflictError, UnauthorizedError, ValidationError
from services.agent_core.utils.jwt_utils import create_access_token, verify_token
from services.agent_core.utils.audit_logger import log_event
from services.agent_core.utils.dependencies import get_token_payload
from shared.schemas import TokenPayload
from services.agent_core.models import User

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def register(payload: UserCreate, db: AsyncSession = Depends(get_session)):
    """Register a new user."""
    # Check existing
    result = await db.execute(select(User).where(User.username == payload.username))
    if result.scalar_one_or_none():
        raise ConflictError(f"User '{payload.username}' already exists.")

    if len(payload.password) < 8:
        raise ValidationError("Password must be at least 8 characters.")
    if len(payload.password.encode("utf-8")) > 72:
        raise ValidationError("Password must not exceed 72 bytes.")

    user = User(
        username=payload.username,
        hashed_password=_bcrypt.hashpw(
            payload.password.encode("utf-8"), _bcrypt.gensalt()
        ).decode("utf-8"),
        role=payload.role or "user",
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)

    await log_event(
        actor=user.username, action="REGISTER", resource="user",
        resource_id=str(user.id), success=True,
    )
    return user


@router.post("/login", response_model=TokenResponse)
async def login(payload: LoginRequest, db: AsyncSession = Depends(get_session)):
    """Authenticate and return a JWT access token."""
    result = await db.execute(select(User).where(User.username == payload.username))
    user = result.scalar_one_or_none()

    if not user or not _bcrypt.checkpw(
        payload.password.encode("utf-8"), user.hashed_password.encode("utf-8")
    ):
        await log_event(
            actor=payload.username, action="LOGIN_FAILED", resource="user",
            detail={"reason": "invalid_credentials"}, success=False,
        )
        raise UnauthorizedError("Invalid username or password.")

    if user.disabled:
        raise UnauthorizedError("Account is disabled.")

    token = create_access_token(subject=str(user.id), role=user.role)

    await log_event(
        actor=user.username, action="LOGIN", resource="user",
        resource_id=str(user.id), success=True,
    )
    return TokenResponse(
        access_token=token,
        token_type="bearer",
        expires_in=60,  # placeholder; real value from JWT issuer
    )


@router.get("/me", response_model=UserOut)
async def get_current_user(
    token_payload: TokenPayload = Depends(get_token_payload),
    db: AsyncSession = Depends(get_session),
):
    """Return the authenticated user's profile."""
    result = await db.execute(
        select(User).where(User.id == int(token_payload.sub))
    )
    user = result.scalar_one_or_none()
    if not user:
        raise UnauthorizedError("User not found.")
    return user
