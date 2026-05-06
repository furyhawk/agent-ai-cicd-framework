"""Tests for the Agent Core service — auth and task CRUD."""

import pytest


class TestAuth:
    """Registration, login, and profile retrieval."""

    async def test_register(self, agent_core_client):
        resp = await agent_core_client.post(
            "/auth/register",
            json={"username": "alice", "password": "alicepass123"},
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["username"] == "alice"
        assert "id" in data
        assert data["role"] == "user"

    async def test_register_duplicate(self, agent_core_client):
        await agent_core_client.post(
            "/auth/register",
            json={"username": "bob", "password": "bobpass1234"},
        )
        resp = await agent_core_client.post(
            "/auth/register",
            json={"username": "bob", "password": "bobpass1234"},
        )
        assert resp.status_code == 409
        assert resp.json()["code"] == "CONFLICT"

    async def test_register_short_password(self, agent_core_client):
        resp = await agent_core_client.post(
            "/auth/register",
            json={"username": "shortpw", "password": "1234567"},
        )
        assert resp.status_code == 422

    async def test_login_success(self, agent_core_client):
        await agent_core_client.post(
            "/auth/register",
            json={"username": "carol", "password": "carolpass123"},
        )
        resp = await agent_core_client.post(
            "/auth/login",
            json={"username": "carol", "password": "carolpass123"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"

    async def test_login_wrong_password(self, agent_core_client):
        await agent_core_client.post(
            "/auth/register",
            json={"username": "dave", "password": "davepass123"},
        )
        resp = await agent_core_client.post(
            "/auth/login",
            json={"username": "dave", "password": "wrongpassword"},
        )
        assert resp.status_code == 401

    async def test_login_nonexistent_user(self, agent_core_client):
        resp = await agent_core_client.post(
            "/auth/login",
            json={"username": "nobody", "password": "somepassword"},
        )
        assert resp.status_code == 401

    async def test_get_me(self, agent_core_client, auth_headers):
        resp = await agent_core_client.get("/auth/me", headers=auth_headers)
        assert resp.status_code == 200
        assert resp.json()["username"] == "testuser"

    async def test_get_me_no_auth(self, agent_core_client):
        resp = await agent_core_client.get("/auth/me")
        # HTTPBearer returns 401 when no Authorization header is sent
        assert resp.status_code == 401


class TestTasks:
    """Task CRUD with pagination."""

    @pytest.fixture(autouse=True)
    async def _setup(self, agent_core_client, auth_token, auth_headers, db_session):
        self.client = agent_core_client
        self.token = auth_token
        self.headers = auth_headers
        # Clear tasks table to ensure test isolation
        from sqlalchemy import text
        await db_session.execute(text("DELETE FROM tasks"))
        await db_session.commit()

    async def test_create_task(self):
        resp = await self.client.post(
            "/tasks/",
            headers=self.headers,
            json={"name": "Test Task", "description": "A simple task", "skill": "test"},
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["name"] == "Test Task"
        assert data["status"] == "pending"

    async def test_list_tasks_empty(self):
        resp = await self.client.get("/tasks/", headers=self.headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 0
        assert data["items"] == []

    async def test_list_tasks_with_data(self):
        # Create two tasks
        await self.client.post(
            "/tasks/",
            headers=self.headers,
            json={"name": "Task A", "skill": "code"},
        )
        await self.client.post(
            "/tasks/",
            headers=self.headers,
            json={"name": "Task B", "skill": "review"},
        )

        resp = await self.client.get("/tasks/", headers=self.headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 2
        assert len(data["items"]) == 2

    async def test_list_tasks_pagination(self):
        # Create 5 tasks
        for i in range(5):
            await self.client.post(
                "/tasks/",
                headers=self.headers,
                json={"name": f"Task {i}", "skill": "default"},
            )

        # Page 1 with 2 per page
        resp = await self.client.get(
            "/tasks/", headers=self.headers, params={"page": 1, "per_page": 2}
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 5
        assert len(data["items"]) == 2
        assert data["page"] == 1

        # Page 3
        resp = await self.client.get(
            "/tasks/", headers=self.headers, params={"page": 3, "per_page": 2}
        )
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["items"]) == 1  # Only 1 on page 3
        assert data["page"] == 3

    async def test_get_task_by_id(self):
        create_resp = await self.client.post(
            "/tasks/",
            headers=self.headers,
            json={"name": "Findable Task", "skill": "search"},
        )
        task_id = create_resp.json()["id"]

        resp = await self.client.get(f"/tasks/{task_id}", headers=self.headers)
        assert resp.status_code == 200
        assert resp.json()["name"] == "Findable Task"

    async def test_get_task_not_found(self):
        resp = await self.client.get("/tasks/99999", headers=self.headers)
        assert resp.status_code == 404
        assert resp.json()["code"] == "NOT_FOUND"

    async def test_create_task_no_auth(self):
        resp = await self.client.post(
            "/tasks/",
            json={"name": "No Auth Task", "skill": "test"},
        )
        assert resp.status_code == 401

    async def test_task_with_payload(self):
        resp = await self.client.post(
            "/tasks/",
            headers=self.headers,
            json={
                "name": "Payload Task",
                "skill": "data",
                "payload": {"key": "value", "count": 42},
            },
        )
        assert resp.status_code == 201
        assert resp.json()["payload"] == {"key": "value", "count": 42}


class TestHealth:
    """Health check endpoint."""

    async def test_health(self, agent_core_client):
        resp = await agent_core_client.get("/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["service"] == "agent-core"
        assert data["status"] == "healthy"
