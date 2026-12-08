"""
Tests for task and purchase order API endpoints.
"""
import pytest

import main


@pytest.fixture(autouse=True)
def restore_in_memory_state():
    """Tasks and purchase orders live in module-level lists; restore them after each test."""
    saved_tasks = list(main.tasks)
    saved_pos = list(main.purchase_orders)
    yield
    main.tasks[:] = saved_tasks
    main.purchase_orders[:] = saved_pos


def make_po(backlog_item_id="1", **overrides):
    payload = {
        "backlog_item_id": backlog_item_id,
        "supplier_name": "Acme Supply",
        "quantity": 100,
        "unit_cost": 12.5,
        "expected_delivery_date": "2026-12-20",
        "notes": "Rush",
    }
    payload.update(overrides)
    return payload


class TestTaskEndpoints:
    """Test suite for /api/tasks."""

    def test_get_tasks_empty(self, client):
        """Test that no API tasks exist initially."""
        response = client.get("/api/tasks")
        assert response.status_code == 200
        assert response.json() == []

    def test_create_task(self, client):
        """Test creating a task returns it as pending with a prefixed id."""
        response = client.post(
            "/api/tasks", json={"title": "  Count stock  ", "priority": "high", "dueDate": "2026-12-10"}
        )
        assert response.status_code == 201

        task = response.json()
        assert task["id"].startswith("task-")
        assert task["title"] == "Count stock"
        assert task["priority"] == "high"
        assert task["dueDate"] == "2026-12-10"
        assert task["status"] == "pending"

    def test_tasks_listed_newest_first(self, client):
        """Test that created tasks are listed newest first."""
        first = client.post("/api/tasks", json={"title": "A", "dueDate": "2026-12-10"}).json()
        second = client.post("/api/tasks", json={"title": "B", "dueDate": "2026-12-11"}).json()

        listed = client.get("/api/tasks").json()
        assert [t["id"] for t in listed] == [second["id"], first["id"]]

    def test_toggle_task(self, client):
        """Test that PATCH toggles between pending and completed."""
        task = client.post("/api/tasks", json={"title": "A", "dueDate": "2026-12-10"}).json()

        toggled = client.patch(f"/api/tasks/{task['id']}").json()
        assert toggled["status"] == "completed"
        toggled = client.patch(f"/api/tasks/{task['id']}").json()
        assert toggled["status"] == "pending"

    def test_delete_task(self, client):
        """Test that a deleted task no longer appears."""
        task = client.post("/api/tasks", json={"title": "A", "dueDate": "2026-12-10"}).json()

        response = client.delete(f"/api/tasks/{task['id']}")
        assert response.status_code == 200
        assert client.get("/api/tasks").json() == []

    def test_ids_unique_after_delete(self, client):
        """Test that deleting a task doesn't cause the next id to be reused."""
        first = client.post("/api/tasks", json={"title": "A", "dueDate": "2026-12-10"}).json()
        second = client.post("/api/tasks", json={"title": "B", "dueDate": "2026-12-10"}).json()
        client.delete(f"/api/tasks/{first['id']}")
        third = client.post("/api/tasks", json={"title": "C", "dueDate": "2026-12-10"}).json()

        assert third["id"] != second["id"]

    @pytest.mark.parametrize("method", ["patch", "delete"])
    def test_nonexistent_task(self, client, method):
        """Test that toggling or deleting a missing task returns 404."""
        response = getattr(client, method)("/api/tasks/task-999")
        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()

    @pytest.mark.parametrize("payload", [
        {"title": "   ", "dueDate": "2026-12-10"},
        {"title": "A", "dueDate": "not-a-date"},
        {"title": "A", "dueDate": "2026-12-10", "priority": "urgent"},
        {"dueDate": "2026-12-10"},
    ])
    def test_invalid_task_rejected(self, client, payload):
        """Test that blank titles, bad dates and unknown priorities fail validation."""
        response = client.post("/api/tasks", json=payload)
        assert response.status_code == 422


class TestPurchaseOrderEndpoints:
    """Test suite for /api/purchase-orders."""

    def test_create_purchase_order(self, client):
        """Test creating a purchase order for a backlog item."""
        response = client.post("/api/purchase-orders", json=make_po("1"))
        assert response.status_code == 201

        po = response.json()
        assert po["backlog_item_id"] == "1"
        assert po["supplier_name"] == "Acme Supply"
        assert po["status"] == "Pending"
        assert po["expected_delivery_date"] == "2026-12-20"
        assert "T" in po["created_date"]

    def test_get_purchase_order_by_backlog_item(self, client):
        """Test fetching the purchase order created for a backlog item."""
        created = client.post("/api/purchase-orders", json=make_po("2")).json()

        response = client.get("/api/purchase-orders/2")
        assert response.status_code == 200
        assert response.json()["id"] == created["id"]

    def test_get_missing_purchase_order(self, client):
        """Test that a backlog item without a PO returns 404."""
        response = client.get("/api/purchase-orders/3")
        assert response.status_code == 404
        assert "detail" in response.json()

    def test_backlog_reports_purchase_order(self, client):
        """Test that the backlog exposes the PO id so the UI can show View PO after reload."""
        created = client.post("/api/purchase-orders", json=make_po("1")).json()

        backlog = {b["id"]: b for b in client.get("/api/backlog").json()}
        assert backlog["1"]["has_purchase_order"] is True
        assert backlog["1"]["purchase_order_id"] == created["id"]
        assert backlog["2"]["has_purchase_order"] is False
        assert backlog["2"]["purchase_order_id"] is None

    def test_duplicate_purchase_order_rejected(self, client):
        """Test that a second PO for the same backlog item returns 409."""
        client.post("/api/purchase-orders", json=make_po("1"))
        response = client.post("/api/purchase-orders", json=make_po("1"))
        assert response.status_code == 409

    def test_unknown_backlog_item_rejected(self, client):
        """Test that a PO for a nonexistent backlog item returns 404."""
        response = client.post("/api/purchase-orders", json=make_po("999"))
        assert response.status_code == 404

    @pytest.mark.parametrize("overrides", [
        {"quantity": 0},
        {"unit_cost": -1},
        {"supplier_name": "  "},
        {"expected_delivery_date": "soon"},
    ])
    def test_invalid_purchase_order_rejected(self, client, overrides):
        """Test that invalid quantities, costs, suppliers and dates fail validation."""
        response = client.post("/api/purchase-orders", json=make_po("1", **overrides))
        assert response.status_code == 422

    @pytest.mark.parametrize("value", ["NaN", "Infinity"])
    def test_non_finite_unit_cost_rejected(self, client, value):
        """Test that NaN/Infinity get a 422, not a 500 from encoding the error body."""
        body = (
            '{"backlog_item_id": "1", "supplier_name": "A", "quantity": 1, '
            '"unit_cost": %s, "expected_delivery_date": "2026-12-20"}' % value
        )
        response = client.post(
            "/api/purchase-orders", content=body, headers={"Content-Type": "application/json"}
        )
        assert response.status_code == 422
        assert client.get("/api/purchase-orders/1").status_code == 404
