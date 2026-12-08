"""Tests for the /api/reports endpoints."""
import pytest

QUARTER_KEYS = {
    "quarter", "total_orders", "total_revenue", "delivered_orders",
    "avg_order_value", "fulfillment_rate",
}


class TestQuarterlyReports:
    def test_structure_and_order(self, client):
        response = client.get("/api/reports/quarterly")
        assert response.status_code == 200
        data = response.json()
        assert len(data) > 0
        for row in data:
            assert QUARTER_KEYS <= set(row)
        labels = [r["quarter"] for r in data]
        assert labels == sorted(labels)

    def test_totals_match_orders(self, client):
        orders = client.get("/api/orders").json()
        data = client.get("/api/reports/quarterly").json()
        assert sum(r["total_orders"] for r in data) == len(orders)

    def test_month_filter_limits_to_one_quarter(self, client):
        data = client.get("/api/reports/quarterly?month=2025-02").json()
        assert [r["quarter"] for r in data] == ["Q1-2025"]
        orders = client.get("/api/orders?month=2025-02").json()
        assert data[0]["total_orders"] == len(orders)

    def test_quarter_filter(self, client):
        data = client.get("/api/reports/quarterly?month=Q3-2025").json()
        assert [r["quarter"] for r in data] == ["Q3-2025"]

    def test_status_filter_changes_fulfillment(self, client):
        data = client.get("/api/reports/quarterly?status=Shipped").json()
        assert all(r["fulfillment_rate"] == 0 for r in data)

    def test_warehouse_and_category_filters(self, client):
        orders = client.get("/api/orders?warehouse=Tokyo&category=Sensors").json()
        data = client.get("/api/reports/quarterly?warehouse=Tokyo&category=Sensors").json()
        assert sum(r["total_orders"] for r in data) == len(orders)

    def test_no_matches_returns_empty_list(self, client):
        response = client.get("/api/reports/quarterly?warehouse=Nowhere")
        assert response.status_code == 200
        assert response.json() == []

    def test_all_values_are_ignored(self, client):
        base = client.get("/api/reports/quarterly").json()
        filtered = client.get(
            "/api/reports/quarterly?warehouse=all&category=all&status=all&month=all"
        ).json()
        assert base == filtered


class TestQuarterLabel:
    @pytest.mark.parametrize("value,expected", [
        ("2025-01-08T10:19:00", "Q1-2025"),
        ("2025-03-31", "Q1-2025"),
        ("2025-04-01", "Q2-2025"),
        ("2025-12-31T23:59:59", "Q4-2025"),
        ("2026-07-15", "Q3-2026"),
        ("", None),
        ("not-a-date", None),
        (None, None),
    ])
    def test_quarter_label(self, value, expected):
        from main import quarter_label
        assert quarter_label(value) == expected


class TestMonthlyTrends:
    def test_structure_and_order(self, client):
        response = client.get("/api/reports/monthly-trends")
        assert response.status_code == 200
        data = response.json()
        assert len(data) > 0
        months = [r["month"] for r in data]
        assert months == sorted(months)
        for row in data:
            assert {"month", "order_count", "revenue", "delivered_count"} <= set(row)

    def test_month_filter(self, client):
        data = client.get("/api/reports/monthly-trends?month=2025-03").json()
        assert [r["month"] for r in data] == ["2025-03"]

    def test_quarter_filter(self, client):
        data = client.get("/api/reports/monthly-trends?month=Q2-2025").json()
        assert [r["month"] for r in data] == ["2025-04", "2025-05", "2025-06"]

    def test_filters_match_orders_endpoint(self, client):
        orders = client.get("/api/orders?warehouse=London&status=Delivered").json()
        data = client.get("/api/reports/monthly-trends?warehouse=London&status=Delivered").json()
        assert sum(r["order_count"] for r in data) == len(orders)
        assert sum(r["revenue"] for r in data) == pytest.approx(sum(o["total_value"] for o in orders))

    def test_no_matches_returns_empty_list(self, client):
        assert client.get("/api/reports/monthly-trends?category=Nope").json() == []
