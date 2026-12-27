import unittest
from datetime import date

from services.tracking import build_simulated_tracking


class SimulatedTrackingTests(unittest.TestCase):
    def setUp(self):
        self.shipment = {
            "shipment_id": 41,
            "shipment_code": "SR-100",
            "delivery_status": "in_transit",
            "origin": "Chennai",
            "destination": "Bengaluru",
            "order_date": "2026-04-01",
            "dispatch_date": "2026-04-02",
            "expected_delivery_date": "2026-04-12",
            "actual_delivery_date": None,
        }

    def test_in_transit_progress_uses_schedule_and_is_labeled_simulated(self):
        tracking = build_simulated_tracking(self.shipment, date(2026, 4, 7))

        self.assertEqual(tracking["progress_percent"], 50)
        self.assertEqual(tracking["current_location"], "En route to Bengaluru")
        self.assertIn("not live GPS", tracking["simulation_note"])
        self.assertEqual(tracking["milestones"][2]["state"], "current")

    def test_delivered_shipment_is_complete_at_destination(self):
        delivered = {
            **self.shipment,
            "delivery_status": "delivered",
            "actual_delivery_date": "2026-04-10",
        }

        tracking = build_simulated_tracking(delivered, date(2026, 4, 11))

        self.assertEqual(tracking["progress_percent"], 100)
        self.assertEqual(tracking["current_location"], "Bengaluru")
        self.assertEqual(tracking["milestones"][-1]["state"], "completed")

    def test_pending_shipment_has_no_claimed_route_progress(self):
        pending = {**self.shipment, "delivery_status": "pending", "dispatch_date": None}

        tracking = build_simulated_tracking(pending, date(2026, 4, 7))

        self.assertEqual(tracking["progress_percent"], 0)
        self.assertEqual(tracking["current_location"], "Awaiting dispatch from Chennai")
        self.assertEqual(tracking["milestones"][1]["state"], "upcoming")


if __name__ == "__main__":
    unittest.main()
