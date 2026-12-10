"""Tests for the endpoints the frontend already called but the backend was missing:
/api/tasks (profile task list) and /api/purchase-orders (dashboard Create/View PO),
plus the dashboard backlog count that now follows the filters."""
import pytest

import main


@pytest.fixture(autouse=True)
def reset_state():
    """Both stores are in-memory module lists: restore them after each test."""
    saved_pos = list(main.purchase_orders)
    main.tasks.clear()
    yield
    main.purchase_orders[:] = saved_pos
    main.tasks.clear()


PO_BODY = {
    "backlog_item_id": "1",
    "supplier_name": "Acme Filters",
    "quantity": 350,
    "unit_cost": 6.2,
    "expected_delivery_date": "2026-12-20",
    "notes": "rush",
}


class TestTasks:
    def test_starts_empty(self, client):
        assert client.get("/api/tasks").json() == []

    def test_create_list_toggle_delete(self, client):
        r = client.post("/api/tasks", json={"title": " Check stock ", "priority": "high", "dueDate": "2026-12-12"})
        assert r.status_code == 201
        task = r.json()
        assert task["title"] == "Check stock"
        assert task["status"] == "pending"
        assert isinstance(task["id"], str)

        assert client.get("/api/tasks").json() == [task]

        toggled = client.patch(f"/api/tasks/{task['id']}").json()
        assert toggled["status"] == "completed"
        assert client.patch(f"/api/tasks/{task['id']}").json()["status"] == "pending"

        assert client.delete(f"/api/tasks/{task['id']}").status_code == 200
        assert client.get("/api/tasks").json() == []

    def test_newest_first_and_ids_unique_after_delete(self, client):
        a = client.post("/api/tasks", json={"title": "a", "dueDate": "2026-12-12"}).json()
        b = client.post("/api/tasks", json={"title": "b", "dueDate": "2026-12-12"}).json()
        client.delete(f"/api/tasks/{a['id']}")
        c = client.post("/api/tasks", json={"title": "c", "dueDate": "2026-12-12"}).json()
        assert [t["id"] for t in client.get("/api/tasks").json()] == [c["id"], b["id"]]
        assert c["id"] not in (a["id"], b["id"])

    @pytest.mark.parametrize("body", [
        {"title": "  ", "dueDate": "2026-12-12"},
        {"title": "x", "priority": "urgent", "dueDate": "2026-12-12"},
    ])
    def test_invalid_task_rejected(self, client, body):
        assert client.post("/api/tasks", json=body).status_code == 400

    def test_unknown_task_404(self, client):
        assert client.patch("/api/tasks/task-999").status_code == 404
        assert client.delete("/api/tasks/task-999").status_code == 404


class TestPurchaseOrders:
    def test_create_then_view_and_backlog_flag(self, client):
        r = client.post("/api/purchase-orders", json=PO_BODY)
        assert r.status_code == 201
        po = r.json()
        assert po["backlog_item_id"] == "1"
        assert po["status"] == "Pending"
        assert po["id"]

        assert client.get("/api/purchase-orders/1").json() == po

        backlog = {b["id"]: b for b in client.get("/api/backlog").json()}
        assert backlog["1"]["has_purchase_order"] is True
        assert backlog["1"]["purchase_order_id"] == po["id"]
        assert backlog["2"]["purchase_order_id"] is None

    def test_one_po_per_backlog_item(self, client):
        client.post("/api/purchase-orders", json=PO_BODY)
        assert client.post("/api/purchase-orders", json=PO_BODY).status_code == 409

    def test_unknown_backlog_item(self, client):
        assert client.post("/api/purchase-orders", json={**PO_BODY, "backlog_item_id": "nope"}).status_code == 404
        assert client.get("/api/purchase-orders/nope").status_code == 404

    @pytest.mark.parametrize("override", [{"quantity": 0}, {"unit_cost": -1}, {"supplier_name": " "}])
    def test_invalid_po_rejected(self, client, override):
        assert client.post("/api/purchase-orders", json={**PO_BODY, **override}).status_code == 400


class TestDashboardBacklogCount:
    def test_unfiltered_counts_all(self, client):
        assert client.get("/api/dashboard/summary").json()["total_backlog_items"] == len(main.backlog_items)

    def test_follows_inventory_filters(self, client):
        for params in ({"warehouse": "Tokyo"}, {"category": "Sensors"}):
            skus = {i["sku"] for i in client.get("/api/inventory", params=params).json()}
            expected = len([b for b in main.backlog_items if b["item_sku"] in skus])
            assert client.get("/api/dashboard/summary", params=params).json()["total_backlog_items"] == expected


class TestInputValidation:
    """Dates must be ISO 8601 and money must be finite (server/CLAUDE.md, review on PR #2)."""

    def test_po_rejects_bad_date(self, client):
        assert client.post("/api/purchase-orders", json={**PO_BODY, "expected_delivery_date": "tomorrow"}).status_code == 422

    def test_po_rejects_nan_unit_cost(self, client):
        body = '{"backlog_item_id": "1", "supplier_name": "x", "quantity": 1, "unit_cost": NaN, "expected_delivery_date": "2026-12-20"}'
        r = client.post("/api/purchase-orders", content=body, headers={"Content-Type": "application/json"})
        assert r.status_code == 400

    def test_po_date_stored_as_iso_string(self, client):
        assert client.post("/api/purchase-orders", json=PO_BODY).json()["expected_delivery_date"] == "2026-12-20"

    def test_task_rejects_bad_date(self, client):
        assert client.post("/api/tasks", json={"title": "x", "dueDate": ""}).status_code == 422
