import csv
from datetime import date
from io import BytesIO, StringIO
import unittest
from unittest.mock import MagicMock, patch

from app import create_app
from services.datasets import (
    DATASET_HEADERS,
    SAMPLE_DATASET_ROW_COUNT,
    generate_sample_dataset_csv,
    generate_sample_rows,
    get_dataset_export_csv,
)
from services.shipments import _insert_shipment


class DatasetGeneratorTests(unittest.TestCase):
    def test_sample_dataset_has_one_thousand_valid_realistic_rows(self):
        rows = generate_sample_rows(
            driver_ids=[12, 14],
            warehouse_ids=[3, 5],
            anchor_date=date(2026, 12, 6),
        )

        self.assertEqual(len(rows), SAMPLE_DATASET_ROW_COUNT)
        self.assertTrue({"delivered", "delayed"}.issubset({
            row[15] for row in rows
        }))
        self.assertEqual(len({row[0] for row in rows}), SAMPLE_DATASET_ROW_COUNT)
        self.assertEqual(len(rows[0]), len(DATASET_HEADERS))
        self.assertTrue(all(row[9] in (12, 14) for row in rows))
        self.assertTrue(all(row[10] in (3, 5) for row in rows))

        for row in rows:
            order_date = date.fromisoformat(row[2])
            dispatch_date = date.fromisoformat(row[3])
            expected_date = date.fromisoformat(row[4])
            self.assertLessEqual(order_date, dispatch_date)
            self.assertLess(dispatch_date, expected_date)
            if row[15] == "delivered":
                actual_date = date.fromisoformat(row[5])
                self.assertGreaterEqual(actual_date, dispatch_date)
                self.assertLessEqual(actual_date, date(2026, 12, 6))
                if row[16]:
                    self.assertLessEqual(int(row[16]), 5)
                    self.assertGreaterEqual(int(row[16]), 1)
            else:
                self.assertEqual(row[5], "")
                self.assertEqual(row[16], "")

    def test_sample_csv_has_importable_headers_and_expected_row_count(self):
        content = generate_sample_dataset_csv(
            anchor_date=date(2026, 12, 6),
            driver_ids=[1],
            warehouse_ids=[2],
        )
        rows = list(csv.reader(StringIO(content)))

        self.assertEqual(rows[0], DATASET_HEADERS)
        self.assertEqual(len(rows), SAMPLE_DATASET_ROW_COUNT + 1)
        self.assertIn("Customer Rating", rows[0])

    def test_import_persists_a_valid_customer_rating_with_its_shipment(self):
        cursor = MagicMock()
        cursor.lastrowid = 501
        shipment = {
            "shipment_code": "SAMPLE-1",
            "customer_name": "Sample Customer",
            "order_date": date(2026, 1, 1),
            "dispatch_date": None,
            "expected_delivery_date": date(2026, 1, 3),
            "actual_delivery_date": date(2026, 1, 2),
            "origin": "Chennai",
            "destination": "Bengaluru",
            "distance_km": 350,
            "driver_id": None,
            "warehouse_id": None,
            "traffic_condition": "moderate",
            "weather_condition": "clear",
            "warehouse_processing_hours": 2,
            "transportation_cost": 500,
            "delivery_status": "delivered",
            "customer_rating": 5,
        }

        with (
            patch("services.shipments._validate_references"),
            patch("services.shipments._find_or_create_customer", return_value=29),
            patch("services.shipments._find_or_create_route", return_value=42),
        ):
            shipment_id = _insert_shipment(cursor, shipment)

        self.assertEqual(shipment_id, 501)
        self.assertIn("customer_feedback", cursor.execute.call_args.args[0])
        self.assertEqual(cursor.execute.call_args.args[1], (29, 501, 5))

    def test_database_export_neutralizes_spreadsheet_formulas(self):
        cursor = MagicMock()
        cursor.fetchall.return_value = [(
            "SR-1",
            " =1+1",
            date(2026, 1, 1),
            None,
            date(2026, 1, 3),
            date(2026, 1, 2),
            "Chennai",
            "Bengaluru",
            350,
            None,
            None,
            "moderate",
            "clear",
            2,
            500,
            "delivered",
            5,
        )]
        connection = MagicMock()
        connection.cursor.return_value = cursor

        with patch("services.datasets.get_db_connection", return_value=connection):
            exported = get_dataset_export_csv()

        self.assertIn("' =1+1", exported)


class DatasetApiTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    def authenticate(self):
        with self.client.session_transaction() as browser_session:
            browser_session["user"] = {"id": 7, "role": "user"}

    def test_dataset_summary_requires_authentication(self):
        with patch("routes.datasets.get_dataset_summary") as get_summary:
            response = self.client.get("/api/datasets/summary")

        self.assertEqual(response.status_code, 401)
        get_summary.assert_not_called()

    def test_sample_download_is_authenticated_and_returns_one_thousand_rows(self):
        self.authenticate()
        with patch(
            "routes.datasets.get_sample_reference_ids",
            return_value=([], []),
        ):
            response = self.client.get("/api/datasets/sample.csv")

        self.assertEqual(response.status_code, 200)
        self.assertIn("attachment; filename=", response.headers["Content-Disposition"])
        self.assertEqual(response.mimetype, "text/csv")
        rows = list(csv.reader(StringIO(response.get_data(as_text=True))))
        self.assertEqual(rows[0], DATASET_HEADERS)
        self.assertEqual(len(rows) - 1, SAMPLE_DATASET_ROW_COUNT)
        self.assertTrue({"delivered", "delayed"}.issubset({
            row[15] for row in rows[1:]
        }))

    def test_export_download_returns_csv(self):
        self.authenticate()
        with patch(
            "routes.datasets.get_dataset_export_csv",
            return_value="Shipment ID,Customer Rating\nSR-1,5\n",
        ):
            response = self.client.get("/api/datasets/export.csv")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.mimetype, "text/csv")
        self.assertIn("Customer Rating", response.get_data(as_text=True))

    def test_shipment_import_accepts_and_validates_customer_rating(self):
        self.authenticate()
        csv_content = (
            "Shipment ID,Customer Name,Order Date,Expected Delivery Date,Origin,"
            "Destination,Distance,Delivery Status,Actual Delivery Date,Customer Rating\n"
            "SAMPLE-1,Sample Customer,2026-01-01,2026-01-03,Chennai,Bengaluru,"
            "350,delivered,2026-01-02,5\n"
        )
        with patch("routes.shipments.import_shipments", return_value=1) as import_rows:
            response = self.client.post(
                "/api/shipments/import",
                data={"file": (BytesIO(csv_content.encode("utf-8")), "sample.csv")},
                content_type="multipart/form-data",
            )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(import_rows.call_args.args[0][0][1]["customer_rating"], 5)

        invalid_content = csv_content.replace(",5\n", ",6\n")
        with patch("routes.shipments.import_shipments") as import_invalid:
            invalid_response = self.client.post(
                "/api/shipments/import",
                data={"file": (BytesIO(invalid_content.encode("utf-8")), "invalid.csv")},
                content_type="multipart/form-data",
            )

        self.assertEqual(invalid_response.status_code, 400)
        self.assertIn("Customer rating", invalid_response.json["error"])
        import_invalid.assert_not_called()

    def test_generated_sample_passes_the_complete_shipment_import_validator(self):
        self.authenticate()
        content = generate_sample_dataset_csv(anchor_date=date(2026, 12, 6))
        with patch(
            "routes.shipments.import_shipments",
            return_value=SAMPLE_DATASET_ROW_COUNT,
        ) as import_rows:
            response = self.client.post(
                "/api/shipments/import",
                data={"file": (BytesIO(content.encode("utf-8")), "sample.csv")},
                content_type="multipart/form-data",
            )

        self.assertEqual(response.status_code, 201, response.json)
        imported = import_rows.call_args.args[0]
        self.assertEqual(len(imported), SAMPLE_DATASET_ROW_COUNT)
        self.assertTrue(all(
            isinstance(row["customer_rating"], int)
            for _, row in imported
            if row["customer_rating"] is not None
        ))


if __name__ == "__main__":
    unittest.main()
