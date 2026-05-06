"""Tests for the Audit Service — event logging, filtering, pagination."""

import pytest


class TestLogEvent:
    """Logging audit events."""

    @pytest.fixture(autouse=True)
    async def _setup(self, audit_service_client):
        self.client = audit_service_client

    async def test_log_event_minimal(self):
        resp = await self.client.post(
            "/audit/events",
            json={"actor": "alice", "action": "LOGIN", "resource": "user"},
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["actor"] == "alice"
        assert data["action"] == "LOGIN"
        assert data["resource"] == "user"
        assert data["success"] is True
        assert "id" in data
        assert "timestamp" in data

    async def test_log_event_full(self):
        resp = await self.client.post(
            "/audit/events",
            json={
                "actor": "bob",
                "action": "DELETE",
                "resource": "task",
                "resource_id": "42",
                "detail": {"reason": "cleanup"},
                "ip_address": "10.0.0.1",
                "success": False,
            },
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["actor"] == "bob"
        assert data["resource_id"] == "42"
        assert data["detail"] == {"reason": "cleanup"}
        assert data["ip_address"] == "10.0.0.1"
        assert data["success"] is False

    async def test_log_event_no_auth_required(self):
        """Audit event ingestion should be unauthenticated."""
        resp = await self.client.post(
            "/audit/events",
            json={"actor": "system", "action": "PING", "resource": "service"},
        )
        assert resp.status_code == 201


class TestListEvents:
    """Listing and filtering audit events."""

    @pytest.fixture(autouse=True)
    async def _setup(self, audit_service_client, db_session):
        self.client = audit_service_client
        # Clear any residual audit events from other tests (e.g. auth_token login/register)
        from sqlalchemy import text
        await db_session.execute(text("DELETE FROM audit_logs"))
        await db_session.commit()
        # Seed events
        events = [
            {"actor": "alice", "action": "LOGIN", "resource": "user", "success": True},
            {"actor": "bob", "action": "CREATE", "resource": "task", "success": True},
            {"actor": "alice", "action": "DELETE", "resource": "task", "success": False},
            {"actor": "carol", "action": "LOGIN", "resource": "user", "success": True},
        ]
        for ev in events:
            await self.client.post("/audit/events", json=ev)

    async def test_list_all_events(self):
        resp = await self.client.get("/audit/events")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 4
        assert len(data["items"]) == 4

    async def test_filter_by_actor(self):
        resp = await self.client.get("/audit/events", params={"actor": "alice"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 2
        for item in data["items"]:
            assert item["actor"] == "alice"

    async def test_filter_by_resource(self):
        resp = await self.client.get("/audit/events", params={"resource": "task"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 2
        for item in data["items"]:
            assert item["resource"] == "task"

    async def test_filter_by_action(self):
        resp = await self.client.get("/audit/events", params={"action": "LOGIN"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 2
        for item in data["items"]:
            assert item["action"] == "LOGIN"

    async def test_filter_by_success(self):
        resp = await self.client.get("/audit/events", params={"success": "false"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 1
        assert data["items"][0]["success"] is False

    async def test_filter_combination(self):
        resp = await self.client.get(
            "/audit/events", params={"actor": "alice", "resource": "task"}
        )
        assert resp.status_code == 200
        assert resp.json()["total"] == 1
        assert resp.json()["items"][0]["action"] == "DELETE"

    async def test_pagination(self):
        resp = await self.client.get(
            "/audit/events", params={"page": 1, "per_page": 2}
        )
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["items"]) == 2
        assert data["total"] == 4
        assert data["page"] == 1
        assert data["page_size"] == 2

    async def test_pagination_page_2(self):
        resp = await self.client.get(
            "/audit/events", params={"page": 2, "per_page": 2}
        )
        assert resp.status_code == 200
        assert len(resp.json()["items"]) == 2

    async def test_no_match_filter(self):
        resp = await self.client.get(
            "/audit/events", params={"actor": "nonexistent"}
        )
        assert resp.status_code == 200
        assert resp.json()["total"] == 0

    async def test_get_event_by_id(self):
        # Create one event and capture its ID
        create_resp = await self.client.post(
            "/audit/events",
            json={"actor": "finder", "action": "VIEW", "resource": "log"},
        )
        event_id = create_resp.json()["id"]

        resp = await self.client.get(f"/audit/events/{event_id}")
        assert resp.status_code == 200
        assert resp.json()["actor"] == "finder"

    async def test_get_event_not_found(self):
        resp = await self.client.get("/audit/events/99999")
        assert resp.status_code == 404
        assert resp.json()["code"] == "NOT_FOUND"


class TestHealth:
    async def test_health(self, audit_service_client):
        resp = await audit_service_client.get("/health")
        assert resp.status_code == 200
        assert resp.json()["service"] == "audit-service"
