"""
Tests for restocking API endpoints.
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

import pytest

import mock_data


@pytest.fixture(autouse=True)
def isolated_restock_file(tmp_path, monkeypatch):
    """Point restock persistence at a temp file so tests never touch server/data."""
    path = tmp_path / "restock_orders.json"
    monkeypatch.setattr(mock_data, "RESTOCK_ORDERS_FILE", str(path))
    return path


TREND_PRIORITY = {"increasing": 0, "stable": 1, "decreasing": 2}


class TestRestockRecommendations:
    """Test suite for GET /api/restocking/recommendations."""

    def test_recommendations_structure(self, client):
        """Test the response contains totals and well-formed items."""
        response = client.get("/api/restocking/recommendations?budget=5000")
        assert response.status_code == 200

        data = response.json()
        for field in ["budget", "total_cost", "remaining", "max_useful_budget", "items"]:
            assert field in data

        assert len(data["items"]) > 0
        for item in data["items"]:
            for field in ["sku", "name", "quantity", "unit_cost", "line_total",
                          "lead_time_days", "trend", "shortfall"]:
                assert field in item
            assert isinstance(item["quantity"], int)
            assert 0 < item["quantity"] <= item["shortfall"]
            assert abs(item["line_total"] - item["quantity"] * item["unit_cost"]) < 0.01

    def test_zero_budget_returns_no_items(self, client):
        """Test that a zero budget recommends nothing."""
        data = client.get("/api/restocking/recommendations?budget=0").json()
        assert data["items"] == []
        assert data["total_cost"] == 0
        assert data["max_useful_budget"] > 0

    def test_large_budget_covers_every_shortfall(self, client):
        """Test that a budget at the useful maximum fully funds every line."""
        max_budget = client.get("/api/restocking/recommendations?budget=0").json()["max_useful_budget"]
        data = client.get(f"/api/restocking/recommendations?budget={max_budget}").json()

        assert all(item["quantity"] == item["shortfall"] for item in data["items"])
        assert abs(data["total_cost"] - max_budget) < 0.01

    def test_only_items_with_shortfall_recommended(self, client):
        """Test that items whose forecast doesn't exceed current demand are excluded."""
        forecasts = client.get("/api/demand").json()
        needed = {f["item_sku"] for f in forecasts if f["forecasted_demand"] > f["current_demand"]}

        data = client.get("/api/restocking/recommendations?budget=1000000").json()
        assert {item["sku"] for item in data["items"]} == needed

    def test_mid_budget_stays_within_budget(self, client):
        """Test that a partial budget never overspends and includes a partial line."""
        data = client.get("/api/restocking/recommendations?budget=5000").json()

        assert data["total_cost"] <= 5000
        assert abs(data["remaining"] - (5000 - data["total_cost"])) < 0.01
        assert any(item["quantity"] < item["shortfall"] for item in data["items"])

    def test_recommendations_priority_order(self, client):
        """Test items are ordered by trend, then by shortfall descending."""
        data = client.get("/api/restocking/recommendations?budget=1000000").json()
        keys = [(TREND_PRIORITY[i["trend"]], -i["shortfall"]) for i in data["items"]]
        assert keys == sorted(keys)

    @pytest.mark.parametrize("budget", ["nan", "inf", "-inf"])
    def test_non_finite_budget_rejected(self, client, budget):
        """Test that nan/inf budgets return 400 instead of crashing the greedy fill."""
        response = client.get(f"/api/restocking/recommendations?budget={budget}")
        assert response.status_code == 400

    def test_negative_budget_rejected(self, client):
        """Test that a negative budget returns 400."""
        response = client.get("/api/restocking/recommendations?budget=-1")
        assert response.status_code == 400
        assert "detail" in response.json()


class TestRestockOrders:
    """Test suite for restocking order submission and listing."""

    def test_list_orders_empty(self, client):
        """Test that no orders are listed before any are submitted."""
        response = client.get("/api/restocking/orders")
        assert response.status_code == 200
        assert response.json() == []

    def test_create_order(self, client, isolated_restock_file):
        """Test submitting an order computes totals and lead time from server data."""
        forecasts = {f["item_sku"]: f for f in client.get("/api/demand").json()}
        lines = [{"sku": "WDG-001", "quantity": 10}, {"sku": "FLT-405", "quantity": 20}]

        response = client.post("/api/restocking/orders", json={"budget": 5000, "lines": lines})
        assert response.status_code == 201

        order = response.json()
        assert order["status"] == "Submitted"
        assert order["order_number"].startswith("RST-")

        expected_total = sum(l["quantity"] * forecasts[l["sku"]]["unit_cost"] for l in lines)
        assert abs(order["total_cost"] - expected_total) < 0.01

        expected_lead = max(forecasts[l["sku"]]["lead_time_days"] for l in lines)
        assert order["lead_time_days"] == expected_lead

        created = datetime.fromisoformat(order["created_date"])
        delivery = datetime.fromisoformat(order["expected_delivery"])
        assert delivery - created == timedelta(days=expected_lead)

        assert isolated_restock_file.exists()

    def test_created_order_is_listed(self, client):
        """Test that a submitted order appears in the order list."""
        created = client.post(
            "/api/restocking/orders",
            json={"budget": 1000, "lines": [{"sku": "GSK-203", "quantity": 5}]},
        ).json()

        listed = client.get("/api/restocking/orders").json()
        assert [o["id"] for o in listed] == [created["id"]]

    def test_orders_listed_newest_first(self, client):
        """Test that the list is sorted by creation date, newest first."""
        for _ in range(2):
            client.post(
                "/api/restocking/orders",
                json={"budget": 1000, "lines": [{"sku": "GSK-203", "quantity": 1}]},
            )
        dates = [o["created_date"] for o in client.get("/api/restocking/orders").json()]
        assert dates == sorted(dates, reverse=True)

    def test_over_budget_order_rejected(self, client):
        """Test that an order costing more than the budget returns 400 and isn't saved."""
        response = client.post(
            "/api/restocking/orders",
            json={"budget": 10, "lines": [{"sku": "WDG-001", "quantity": 10}]},
        )
        assert response.status_code == 400
        assert "exceeds budget" in response.json()["detail"]
        assert client.get("/api/restocking/orders").json() == []

    def test_unknown_sku_rejected(self, client):
        """Test that an order for an SKU not in the forecast returns 400."""
        response = client.post(
            "/api/restocking/orders",
            json={"budget": 1000, "lines": [{"sku": "NOPE-999", "quantity": 1}]},
        )
        assert response.status_code == 400
        assert "NOPE-999" in response.json()["detail"]

    def test_empty_order_rejected(self, client):
        """Test that an order with no lines fails validation."""
        response = client.post("/api/restocking/orders", json={"budget": 1000, "lines": []})
        assert response.status_code == 422

    def test_non_positive_quantity_rejected(self, client):
        """Test that a zero quantity fails validation."""
        response = client.post(
            "/api/restocking/orders",
            json={"budget": 1000, "lines": [{"sku": "WDG-001", "quantity": 0}]},
        )
        assert response.status_code == 422

    @pytest.mark.parametrize("budget", ["Infinity", "NaN", "-1"])
    def test_invalid_budget_order_rejected(self, client, budget):
        """Test that non-finite or negative budgets can't bypass the budget check."""
        response = client.post(
            "/api/restocking/orders",
            content='{"budget": %s, "lines": [{"sku": "WDG-001", "quantity": 1}]}' % budget,
            headers={"Content-Type": "application/json"},
        )
        assert response.status_code == 400
        assert client.get("/api/restocking/orders").json() == []

    def test_concurrent_orders_get_unique_ids(self, client):
        """Test that overlapping submissions are all saved with distinct ids."""
        payload = {"budget": 1000, "lines": [{"sku": "GSK-203", "quantity": 1}]}
        with ThreadPoolExecutor(max_workers=8) as pool:
            responses = list(pool.map(
                lambda _: client.post("/api/restocking/orders", json=payload), range(8)
            ))

        assert all(r.status_code == 201 for r in responses)
        listed = client.get("/api/restocking/orders").json()
        assert len(listed) == 8
        assert len({o["id"] for o in listed}) == 8
        assert len({o["order_number"] for o in listed}) == 8


class TestRestockShortfallAfterOrders:
    """Submitted orders reduce what is still recommended."""

    def test_submitted_order_reduces_shortfall(self, client):
        """Test that ordered units are subtracted from the item's shortfall."""
        before = client.get("/api/restocking/recommendations?budget=1000000").json()
        wdg = next(i for i in before["items"] if i["sku"] == "WDG-001")

        client.post(
            "/api/restocking/orders",
            json={"budget": 1000000, "lines": [{"sku": "WDG-001", "quantity": 40}]},
        )

        after = client.get("/api/restocking/recommendations?budget=1000000").json()
        wdg_after = next(i for i in after["items"] if i["sku"] == "WDG-001")
        assert wdg_after["shortfall"] == wdg["shortfall"] - 40
        assert abs(after["max_useful_budget"] - (before["max_useful_budget"] - 40 * wdg["unit_cost"])) < 0.01

    def test_fully_ordered_item_no_longer_recommended(self, client):
        """Test that ordering the whole recommendation leaves nothing to restock."""
        full = client.get("/api/restocking/recommendations?budget=1000000").json()
        lines = [{"sku": i["sku"], "quantity": i["quantity"]} for i in full["items"]]
        client.post("/api/restocking/orders", json={"budget": 1000000, "lines": lines})

        after = client.get("/api/restocking/recommendations?budget=1000000").json()
        assert after["items"] == []
        assert after["max_useful_budget"] == 0
