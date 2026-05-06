"""Tests for the Workflow Manager service — CRUD, execution, step advancement."""

import pytest


class TestWorkflowCRUD:
    """Create, list, get workflows."""

    @pytest.fixture(autouse=True)
    async def _setup(self, workflow_manager_client, auth_headers):
        self.client = workflow_manager_client
        self.headers = auth_headers

    def _steps(self, n=3):
        return [
            {"step_id": f"s{i}", "action": f"action_{i}", "params": {}}
            for i in range(n)
        ]

    async def test_create_workflow(self):
        resp = await self.client.post(
            "/workflows/",
            headers=self.headers,
            json={"name": "My Workflow", "steps": self._steps(2)},
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["name"] == "My Workflow"
        assert data["status"] == "pending"
        assert data["current_step"] == 0

    async def test_create_workflow_no_steps(self):
        resp = await self.client.post(
            "/workflows/",
            headers=self.headers,
            json={"name": "Empty", "steps": []},
        )
        assert resp.status_code == 422  # min_length=1

    async def test_list_workflows_empty(self):
        resp = await self.client.get("/workflows/", headers=self.headers)
        assert resp.status_code == 200
        assert resp.json()["total"] == 0
        assert resp.json()["items"] == []

    async def test_list_workflows_with_data(self):
        await self.client.post(
            "/workflows/",
            headers=self.headers,
            json={"name": "A", "steps": self._steps(1)},
        )
        await self.client.post(
            "/workflows/",
            headers=self.headers,
            json={"name": "B", "steps": self._steps(1)},
        )
        resp = await self.client.get("/workflows/", headers=self.headers)
        assert resp.status_code == 200
        assert resp.json()["total"] == 2

    async def test_list_workflows_scoped_to_user(self):
        # Only the authenticated user's workflows should be returned
        await self.client.post(
            "/workflows/",
            headers=self.headers,
            json={"name": "Mine", "steps": self._steps(1)},
        )
        resp = await self.client.get("/workflows/", headers=self.headers)
        assert resp.json()["total"] == 1

    async def test_get_workflow_by_id(self):
        create_resp = await self.client.post(
            "/workflows/",
            headers=self.headers,
            json={"name": "Find Me", "steps": self._steps(3)},
        )
        wf_id = create_resp.json()["id"]

        resp = await self.client.get(f"/workflows/{wf_id}", headers=self.headers)
        assert resp.status_code == 200
        assert resp.json()["name"] == "Find Me"
        assert len(resp.json()["steps"]) == 3

    async def test_get_workflow_not_found(self):
        resp = await self.client.get("/workflows/99999", headers=self.headers)
        assert resp.status_code == 404

    async def test_workflow_no_auth(self):
        resp = await self.client.post(
            "/workflows/",
            json={"name": "Hack", "steps": self._steps(1)},
        )
        assert resp.status_code == 401


class TestWorkflowExecution:
    """Execute and advance workflows."""

    @pytest.fixture(autouse=True)
    async def _setup(self, workflow_manager_client, auth_headers):
        self.client = workflow_manager_client
        self.headers = auth_headers

    async def _create_workflow(self, name="Test Wf", step_count=3):
        steps = [
            {"step_id": f"s{i}", "action": f"step_{i}", "params": {}}
            for i in range(step_count)
        ]
        resp = await self.client.post(
            "/workflows/",
            headers=self.headers,
            json={"name": name, "steps": steps},
        )
        assert resp.status_code == 201
        return resp.json()["id"]

    async def test_execute_workflow(self):
        wf_id = await self._create_workflow("Executable")
        resp = await self.client.post(
            f"/workflows/{wf_id}/execute", headers=self.headers
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "running"
        assert data["current_step"] == 0

    async def test_execute_already_running_fails(self):
        wf_id = await self._create_workflow("Already Running")
        await self.client.post(f"/workflows/{wf_id}/execute", headers=self.headers)
        # Second execute should fail
        resp = await self.client.post(
            f"/workflows/{wf_id}/execute", headers=self.headers
        )
        assert resp.status_code == 409
        assert resp.json()["code"] == "CONFLICT"

    async def test_execute_nonexistent(self):
        resp = await self.client.post("/workflows/99999/execute", headers=self.headers)
        assert resp.status_code == 404

    async def test_advance_step(self):
        wf_id = await self._create_workflow("Advancer")
        await self.client.post(f"/workflows/{wf_id}/execute", headers=self.headers)

        resp = await self.client.post(
            f"/workflows/{wf_id}/step", headers=self.headers
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["current_step"] == 1
        assert data["status"] == "running"

    async def test_advance_full_cycle(self):
        wf_id = await self._create_workflow("Full Cycle", step_count=3)
        await self.client.post(f"/workflows/{wf_id}/execute", headers=self.headers)

        for expected_step in [1, 2]:
            resp = await self.client.post(
                f"/workflows/{wf_id}/step", headers=self.headers
            )
            assert resp.json()["current_step"] == expected_step

        # Final advance should complete the workflow
        resp = await self.client.post(
            f"/workflows/{wf_id}/step", headers=self.headers
        )
        data = resp.json()
        assert data["status"] == "completed"
        assert data["current_step"] == 3

    async def test_advance_not_running(self):
        wf_id = await self._create_workflow("Not Running")
        resp = await self.client.post(
            f"/workflows/{wf_id}/step", headers=self.headers
        )
        assert resp.status_code == 409

    async def test_advance_nonexistent(self):
        resp = await self.client.post("/workflows/99999/step", headers=self.headers)
        assert resp.status_code == 404


class TestHealth:
    async def test_health(self, workflow_manager_client):
        resp = await workflow_manager_client.get("/health")
        assert resp.status_code == 200
        assert resp.json()["service"] == "workflow-manager"
