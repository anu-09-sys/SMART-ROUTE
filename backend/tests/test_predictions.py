from datetime import date, timedelta
import unittest
from unittest.mock import patch

import pandas as pd

from services.predictions import predict_delivery


class PredictionModelTests(unittest.TestCase):
    def test_predict_delivery_trains_on_historical_records(self):
        history = pd.DataFrame([
            {
                "distance_km": 120 + index * 3,
                "warehouse_processing_hours": 1 + index % 4,
                "days_promised": 3 + index % 5,
                "order_weekday": index % 7,
                "origin": "Chennai" if index % 3 else "Pune",
                "destination": "Bengaluru" if index % 2 else "Hyderabad",
                "traffic_condition": "heavy" if index % 2 else "low",
                "weather_condition": "rain" if index % 4 == 0 else "clear",
                "is_delayed": int(index % 2 == 0),
                "delivery_days": 5 + index % 6,
            }
            for index in range(40)
        ])
        payload = {
            "distance_km": 240.0,
            "warehouse_processing_hours": 3.0,
            "days_promised": 5,
            "order_weekday": 2,
            "origin": "Chennai",
            "destination": "Bengaluru",
            "traffic_condition": "moderate",
            "weather_condition": "clear",
            "order_date": date(2026, 1, 1),
            "expected_delivery_date": date(2026, 1, 6),
        }

        with patch(
            "services.predictions._load_training_data",
            return_value=history,
        ):
            result = predict_delivery(payload)

        self.assertIn(result["risk_level"], {"Low", "Medium", "High"})
        self.assertGreaterEqual(result["delayed_probability"], 0)
        self.assertLessEqual(result["delayed_probability"], 100)
        self.assertGreaterEqual(result["estimated_delivery_days"], 0)
        expected_date = date(2026, 1, 1) + timedelta(
            days=round(result["estimated_delivery_days"]),
        )
        self.assertEqual(result["estimated_delivery_date"], expected_date.isoformat())
        self.assertTrue(result["feature_importance"])
        self.assertEqual(result["training"]["model"], "Random Forest")
        self.assertEqual(result["training"]["validation_shipments"], 10)


if __name__ == "__main__":
    unittest.main()
