import unittest
from datetime import date
from unittest.mock import patch

from app import create_app
from services.business_intelligence import (
    _date_windows,
    compose_business_insights,
)


def summary(on_time_rate, shipment_count=12):
    return {
        "shipment_count": shipment_count,
        "delayed_shipments": 3,
        "delay_rate": 25.0,
        "completed_shipments": shipment_count,
        "on_time_delivery_rate": on_time_rate,
        "average_delivery_cost": 50.0,
    }


def route(route_id, name, rate, cost, shipment_count=4):
    return {
        "route_id": route_id,
        "route_name": name,
        "origin": "Chennai",
        "destination": "Bengaluru",
        "shipment_count": shipment_count,
        "completed_shipments": shipment_count,
        "delayed_shipments": 1,
        "average_delivery_cost": cost,
        "on_time_delivery_rate": rate,
    }


def warehouse(warehouse_id, name, processing_hours, shipment_count=4):
    return {
        "warehouse_id": warehouse_id,
        "warehouse_name": name,
        "city": "Chennai",
        "shipment_count": shipment_count,
        "processing_sample_count": shipment_count,
        "delayed_shipments": 1,
        "average_processing_hours": processing_hours,
    }


class BusinessIntelligenceTests(unittest.TestCase):
    def test_date_windows_compare_equal_length_periods(self):
        windows = _date_windows(
            {"start_date": "2026-03-01", "end_date": "2026-03-10"},
            date(2026, 3, 10),
        )

        self.assertEqual(windows["current"], (date(2026, 3, 1), date(2026, 3, 10)))
        self.assertEqual(windows["previous"], (date(2026, 2, 19), date(2026, 2, 28)))

    def test_insights_include_evidence_based_location_route_warehouse_and_cost_flags(self):
        insights = compose_business_insights(
            summary(70),
            summary(80),
            [{"location": "Chennai", "shipment_count": 8, "delayed_shipments": 4, "delay_rate": 50}],
            [{"location": "Chennai", "shipment_count": 8, "delayed_shipments": 2, "delay_rate": 25}],
            [
                route(1, "Route A", 50, 100),
                route(2, "Route B", 55, 70),
            ],
            [
                warehouse(1, "Central Hub", 15),
                warehouse(2, "South Hub", 8, shipment_count=8),
            ],
        )

        insight_types = {item["type"] for item in insights["insights"]}
        self.assertTrue({
            "on_time_rate_change",
            "location_delay_increase",
            "underperforming_route",
            "warehouse_processing",
            "route_cost_comparison",
        }.issubset(insight_types))
        cost_insight = next(
            item for item in insights["insights"]
            if item["type"] == "route_cost_comparison"
        )
        self.assertIn("not a guaranteed saving", cost_insight["message"])
        self.assertEqual(cost_insight["evidence"]["estimated_cost_gap"], 120)

    def test_small_samples_do_not_create_location_route_or_warehouse_flags(self):
        insights = compose_business_insights(
            summary(80, 2),
            summary(80, 2),
            [{"location": "Chennai", "shipment_count": 2, "delayed_shipments": 2, "delay_rate": 100}],
            [{"location": "Chennai", "shipment_count": 2, "delayed_shipments": 0, "delay_rate": 0}],
            [route(1, "Route A", 10, 100, shipment_count=2)],
            [warehouse(1, "Central Hub", 30, shipment_count=2)],
        )

        insight_types = {item["type"] for item in insights["insights"]}
        self.assertEqual(insight_types, set())
        self.assertEqual(insights["location_comparisons"][0]["change_percentage_points"], 100)

    def test_business_intelligence_endpoint_requires_authentication(self):
        app = create_app()
        app.config["TESTING"] = True
        response = app.test_client().get("/api/business-intelligence")

        self.assertEqual(response.status_code, 401)

    def test_business_intelligence_endpoint_validates_filters_before_loading(self):
        app = create_app()
        app.config["TESTING"] = True
        client = app.test_client()
        with client.session_transaction() as browser_session:
            browser_session["user"] = {"id": 7, "role": "user"}

        with patch("routes.business_intelligence.get_business_intelligence") as get_insights:
            response = client.get(
                "/api/business-intelligence",
                query_string={"start_date": "not-a-date"},
            )

        self.assertEqual(response.status_code, 400)
        self.assertIn("valid date", response.json["error"])
        get_insights.assert_not_called()

    def test_business_intelligence_endpoint_passes_filters(self):
        app = create_app()
        app.config["TESTING"] = True
        client = app.test_client()
        with client.session_transaction() as browser_session:
            browser_session["user"] = {"id": 7, "role": "user"}
        expected = {"has_data": True, "insights": []}

        with patch(
            "routes.business_intelligence.get_business_intelligence",
            return_value=expected,
        ) as get_insights:
            response = client.get(
                "/api/business-intelligence",
                query_string={
                    "start_date": "2026-01-01",
                    "end_date": "2026-01-31",
                    "location": "Chennai",
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, expected)
        get_insights.assert_called_once_with({
            "start_date": "2026-01-01",
            "end_date": "2026-01-31",
            "location": "Chennai",
        })


if __name__ == "__main__":
    unittest.main()
