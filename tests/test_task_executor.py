"""Tests for the Task Executor service — claim and complete tasks."""

import pytest

from shared.schemas import TaskStatus


class TestClaim:
    """Claim pending tasks."""

    @pytest.fixture(autouse=True)
    async def _setup(
        self,
        agent_core_client,
        auth_headers,
        task_executor_client,
    ):
        self.agent = agent_core_client
        self.executor = task_executor_client
        self.headers = auth_headers

    async def _create_task(self, name: str = "Pending Task"):
        resp = await self.agent.post(
            "/tasks/",
            headers=self.headers,
            json={"name": name, "skill": "worker", "description": "desc"},
        )
        assert resp.status_code == 201
        return resp.json()

    async def test_claim_pending_task(self):
        await self._create_task("Claim Me")
        resp = await self.executor.post("/execute/claim", headers=self.headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["name"] == "Claim Me"
        assert data["status"] == TaskStatus.running.value

    async def test_claim_no_pending_tasks(self):
        resp = await self.executor.post("/execute/claim", headers=self.headers)
        assert resp.status_code == 200
        # Should return null/None when no pending tasks
        assert resp.json() is None

    async def test_claim_returns_oldest_first(self):
        await self._create_task("Second")
        await self._create_task("First")
        # First claim should get "Second" (created first)
        resp = await self.executor.post("/execute/claim", headers=self.headers)
        assert resp.json()["name"] == "Second"

    async def test_claim_already_running_not_returned(self):
        await self._create_task("Only One")
        # Claim it
        await self.executor.post("/execute/claim", headers=self.headers)
        # Should return None (nothing pending left)
        resp = await self.executor.post("/execute/claim", headers=self.headers)
        assert resp.json() is None


class TestComplete:
    """Mark tasks as completed or failed."""

    @pytest.fixture(autouse=True)
    async def _setup(
        self,
        agent_core_client,
        auth_headers,
        task_executor_client,
    ):
        self.agent = agent_core_client
        self.executor = task_executor_client
        self.headers = auth_headers

    async def _create_and_claim(self, name="Completable Task"):
        await self.agent.post(
            "/tasks/",
            headers=self.headers,
            json={"name": name, "skill": "worker"},
        )
        claim_resp = await self.executor.post("/execute/claim", headers=self.headers)
        assert claim_resp.status_code == 200
        return claim_resp.json()["id"]

    async def test_complete_task_success(self):
        task_id = await self._create_and_claim("Success Task")
        resp = await self.executor.post(
            f"/execute/{task_id}/complete",
            headers=self.headers,
            json={"result_data": {"output": "done"}},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == TaskStatus.completed.value
        assert data["result"] == {"output": "done"}

    async def test_complete_task_failed(self):
        task_id = await self._create_and_claim("Fail Task")
        resp = await self.executor.post(
            f"/execute/{task_id}/complete",
            headers=self.headers,
            json={"error": "Something went wrong"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == TaskStatus.failed.value
        assert data["error"] == "Something went wrong"

    async def test_complete_nonexistent_task(self):
        resp = await self.executor.post(
            "/execute/99999/complete",
            headers=self.headers,
            json={},
        )
        assert resp.status_code == 404
        assert resp.json()["code"] == "NOT_FOUND"

    async def test_complete_task_no_auth(self):
        resp = await self.executor.post(
            "/execute/1/complete",
            json={},
        )
        assert resp.status_code == 401


class TestHealth:
    async def test_health(self, task_executor_client):
        resp = await task_executor_client.get("/health")
        assert resp.status_code == 200
        assert resp.json()["service"] == "task-executor"
