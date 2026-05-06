"""Shared test fixtures for all microservice tests."""

import os
import asyncio
import pytest
import pytest_asyncio

from typing import AsyncGenerator
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
    AsyncEngine,
)

from shared.database import Base, get_session

# ── Import ALL model classes so they register on Base.metadata ────────────
# Without these imports, Base.metadata.create_all creates zero tables.
from services.agent_core.models import User, Task          # noqa: F401
from services.audit_service.models import AuditLog          # noqa: F401
from services.workflow_manager.models import Workflow       # noqa: F401

# ── Test database ──────────────────────────────────────────────────────────
TEST_DATABASE_URL: str = os.getenv(
    "DATABASE_URL",
    "sqlite+aiosqlite://",
)

# JWT secret for test tokens
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-ci")


@pytest.fixture(scope="session")
def event_loop():
    """Single event loop for the entire session."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture(scope="session")
async def db_engine() -> AsyncGenerator[AsyncEngine, None]:
    """Create all tables once per session, drop after."""
    engine = create_async_engine(TEST_DATABASE_URL, echo=False, connect_args={"check_same_thread": False})
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture
async def db_session(
    db_engine: AsyncEngine,
) -> AsyncGenerator[AsyncSession, None]:
    """Provide a clean session per test using a transaction that rolls back."""
    connection = await db_engine.connect()
    transaction = await connection.begin()

    session_factory = async_sessionmaker(
        bind=connection, class_=AsyncSession, expire_on_commit=False
    )
    session = session_factory()

    # Nest a savepoint for test isolation
    await session.begin_nested()

    # Patch commit → flush so endpoint code doesn't release the savepoint.
    # This keeps all changes inside the outer transaction, which the fixture
    # rollback at teardown will truly undo — preventing test-to-test leakage.
    original_commit = session.commit

    async def _commit_is_flush():  # type: ignore[valid-type]
        await session.flush()

    session.commit = _commit_is_flush  # type: ignore[method-assign]

    yield session

    # Restore before teardown so the async generator can finish cleanly
    session.commit = original_commit  # type: ignore[method-assign]

    await session.close()
    await transaction.rollback()
    await connection.close()


# ── Helpers ────────────────────────────────────────────────────────────────


def override_get_session(session: AsyncSession):
    """Return a dependency override callable for get_session."""

    async def _override():
        yield session

    return _override


@pytest_asyncio.fixture
async def agent_core_client(
    db_session: AsyncSession,
) -> AsyncGenerator[AsyncClient, None]:
    """Test client for agent-core service with DB override."""
    from services.agent_core.app.main import app

    app.dependency_overrides[get_session] = override_get_session(db_session)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def task_executor_client(
    db_session: AsyncSession,
) -> AsyncGenerator[AsyncClient, None]:
    """Test client for task-executor service with DB override."""
    from services.task_executor.app.main import app

    app.dependency_overrides[get_session] = override_get_session(db_session)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def workflow_manager_client(
    db_session: AsyncSession,
) -> AsyncGenerator[AsyncClient, None]:
    """Test client for workflow-manager service with DB override."""
    from services.workflow_manager.app.main import app

    app.dependency_overrides[get_session] = override_get_session(db_session)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def audit_service_client(
    db_session: AsyncSession,
) -> AsyncGenerator[AsyncClient, None]:
    """Test client for audit-service with DB override."""
    from services.audit_service.app.main import app

    app.dependency_overrides[get_session] = override_get_session(db_session)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def auth_token(
    agent_core_client: AsyncClient,
) -> str:
    """Register + login a test user, return a valid JWT token.
    If the user already exists (e.g. on test re-runs), just log in.
    """
    # Try to register; if user already exists, fall back to login
    reg_resp = await agent_core_client.post(
        "/auth/register",
        json={"username": "testuser", "password": "testpassword123"},
    )
    if reg_resp.status_code == 409:
        # User already exists from a previous test run, just log in
        login_resp = await agent_core_client.post(
            "/auth/login",
            json={"username": "testuser", "password": "testpassword123"},
        )
        assert login_resp.status_code == 200, f"Login failed: {login_resp.text}"
        return login_resp.json()["access_token"]

    assert reg_resp.status_code == 201, f"Registration failed: {reg_resp.text}"

    # Login
    login_resp = await agent_core_client.post(
        "/auth/login",
        json={"username": "testuser", "password": "testpassword123"},
    )
    assert login_resp.status_code == 200, f"Login failed: {login_resp.text}"
    return login_resp.json()["access_token"]


@pytest_asyncio.fixture
async def auth_headers(auth_token: str) -> dict[str, str]:
    """Return Bearer auth headers."""
    return {"Authorization": f"Bearer {auth_token}"}
