"""
Tests for the Restocking feature: budget-based recommendations and restock orders.
"""
import pytest

import main


@pytest.fixture(autouse=True)
def clear_restock_orders():
    """Restock orders are stored in a module-level list; isolate each test."""
    main.restock_orders.clear()
    yield
    main.restock_orders.clear()


def _recommend(client, budget=None):
    url = "/api/restocking/recommendations"
    if budget is not None:
        url += f"?budget={budget}"
    response = client.get(url)
    assert response.status_code == 200
    return response.json()


class TestRestockRecommendations:
    def test_default_budget_is_half_of_max_on_step(self, client):
        data = _recommend(client)
        assert data["budget_min"] == 0
        assert data["budget_max"] % data["budget_step"] == 0
        assert data["budget"] <= data["budget_max"] / 2
        assert data["budget"] % data["budget_step"] == 0

    def test_budget_max_covers_every_item(self, client):
        data = _recommend(client, budget=10**9)
        assert data["skipped"] == []
        assert data["total_cost"] <= data["budget_max"]
        assert data["budget_max"] - data["total_cost"] < data["budget_step"]

    @pytest.mark.parametrize("budget", [0, 1000, 5000, 20000, 36500, 73500])
    def test_never_exceeds_budget(self, client, budget):
        data = _recommend(client, budget=budget)
        assert data["total_cost"] <= budget
        assert data["remaining_budget"] == pytest.approx(budget - data["total_cost"])
        assert data["total_cost"] == pytest.approx(sum(i["line_total"] for i in data["recommended"]))

    def test_every_item_is_recommended_or_skipped_once(self, client):
        data = _recommend(client, budget=20000)
        skus = [i["item_sku"] for i in data["recommended"] + data["skipped"]]
        assert len(skus) == len(set(skus)) == len(main.demand_forecasts)

    def test_whole_items_only(self, client):
        """Quantities always equal the full 30-day forecast: no partial lines."""
        forecast = {f["item_sku"]: f["forecasted_demand"] for f in main.demand_forecasts}
        data = _recommend(client, budget=20000)
        for item in data["recommended"] + data["skipped"]:
            assert item["quantity"] == forecast[item["item_sku"]]

    def test_skipped_items_do_not_fit_remaining_budget(self, client):
        data = _recommend(client, budget=20000)
        for item in data["skipped"]:
            assert item["line_total"] > data["remaining_budget"]

    def test_increasing_trend_ranked_first(self, client):
        data = _recommend(client, budget=10**9)
        trends = [i["trend"] for i in data["recommended"]]
        order = {"increasing": 0, "stable": 1, "decreasing": 2}
        assert trends == sorted(trends, key=order.get)

    def test_zero_budget_recommends_nothing(self, client):
        data = _recommend(client, budget=0)
        assert data["recommended"] == []
        assert data["total_cost"] == 0

    def test_negative_budget_rejected(self, client):
        assert client.get("/api/restocking/recommendations?budget=-1").status_code == 400


class TestRestockOrders:
    def test_place_order_and_list_it(self, client):
        rec = _recommend(client, budget=20000)
        skus = [i["item_sku"] for i in rec["recommended"]]

        response = client.post("/api/restock-orders", json={"budget": 20000, "item_skus": skus})
        assert response.status_code == 201
        order = response.json()
        assert order["order_number"] == "RST-0001"
        assert order["status"] == "Submitted"
        assert order["total_value"] == pytest.approx(rec["total_cost"])
        assert order["lead_time_days"] == max(i["lead_time_days"] for i in rec["recommended"])
        assert order["expected_delivery"] > order["submitted_date"]

        listed = client.get("/api/restock-orders").json()
        assert [o["order_number"] for o in listed] == ["RST-0001"]

    def test_orders_listed_newest_first(self, client):
        for _ in range(2):
            client.post("/api/restock-orders", json={"budget": 10000, "item_skus": ["GSK-203"]})
        listed = client.get("/api/restock-orders").json()
        assert [o["order_number"] for o in listed] == ["RST-0002", "RST-0001"]

    def test_server_reprices_and_rejects_over_budget(self, client):
        # MTR-304 alone costs 35 x $420 = $14,700
        response = client.post("/api/restock-orders", json={"budget": 1000, "item_skus": ["MTR-304"]})
        assert response.status_code == 400
        assert client.get("/api/restock-orders").json() == []

    @pytest.mark.parametrize("skus", [[], ["NOPE-000"], ["GSK-203", "GSK-203"]])
    def test_invalid_item_lists_rejected(self, client, skus):
        response = client.post("/api/restock-orders", json={"budget": 50000, "item_skus": skus})
        assert response.status_code == 400

    def test_submitted_orders_do_not_change_customer_orders(self, client):
        before = len(client.get("/api/orders").json())
        client.post("/api/restock-orders", json={"budget": 10000, "item_skus": ["GSK-203"]})
        assert len(client.get("/api/orders").json()) == before


class TestReviewRegressions:
    """Cases found by code review on PR #2."""

    @pytest.mark.parametrize("budget", ["nan", "inf", "-inf"])
    def test_non_finite_budget_rejected_on_recommendations(self, client, budget):
        assert client.get(f"/api/restocking/recommendations?budget={budget}").status_code == 400

    def test_nan_budget_order_rejected_and_list_still_works(self, client):
        # JSON has no NaN literal but Python's json (and FastAPI) accept it
        r = client.post("/api/restock-orders", content='{"budget": NaN, "item_skus": ["WDG-001"]}',
                        headers={"Content-Type": "application/json"})
        assert r.status_code == 400
        assert client.get("/api/restock-orders").status_code == 200

    def test_negative_budget_order_rejected(self, client):
        assert client.post("/api/restock-orders", json={"budget": -1, "item_skus": ["WDG-001"]}).status_code == 400

    def test_item_that_fits_exactly_is_included(self, client):
        lines = client.get("/api/restocking/recommendations?budget=0").json()["skipped"]
        # Budget = exact sum of the first few ranked lines (sums of 2-decimal floats drift)
        exact = round(sum(l["line_total"] for l in lines[:6]), 2)
        data = client.get(f"/api/restocking/recommendations?budget={exact}").json()
        assert [l["item_sku"] for l in data["recommended"][:6]] == [l["item_sku"] for l in lines[:6]]
