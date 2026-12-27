from datetime import date
from io import BytesIO
import unittest
from unittest.mock import MagicMock, patch

from app import create_app
from mysql.connector.errors import InterfaceError
from utils.auth import require_roles
from werkzeug.security import check_password_hash


class ApiAppTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    def test_health_endpoint_reports_api_and_database_status(self):
        with patch("routes.health.check_database_connection"):
            response = self.client.get("/api/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["status"], "ok")
        self.assertEqual(response.json["database"]["status"], "connected")

    def test_health_endpoint_reports_database_unavailable(self):
        with patch(
            "routes.health.check_database_connection",
            side_effect=InterfaceError("Connection refused"),
        ):
            response = self.client.get("/api/health")

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json["status"], "degraded")
        self.assertEqual(response.json["database"]["status"], "unavailable")

    def test_unknown_api_route_returns_json_404(self):
        response = self.client.get("/api/does-not-exist")

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json["error"]["code"], 404)

    def test_frontend_origin_is_allowed_for_api(self):
        with patch("routes.health.check_database_connection"):
            response = self.client.get(
                "/api/health",
                headers={"Origin": "http://localhost:5173"},
            )

        self.assertEqual(response.headers["Access-Control-Allow-Origin"], "http://localhost:5173")

    def test_registration_creates_a_session_without_accepting_a_role(self):
        user = {
            "id": 7,
            "name": "Route Admin",
            "email": "route.admin@example.com",
            "role": "user",
        }
        with patch("routes.auth.create_user", return_value=user) as create_user:
            response = self.client.post(
                "/api/auth/register",
                json={
                    "name": "Route Admin",
                    "email": "ROUTE.ADMIN@example.com",
                    "password": "a-strong-password",
                    "role": "admin",
                },
            )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(create_user.call_args.args, (
            "Route Admin",
            "route.admin@example.com",
            "a-strong-password",
        ))
        self.assertEqual(response.json["user"]["role"], "user")
        self.assertIn("HttpOnly", response.headers["Set-Cookie"])
        self.assertIn("SameSite=Lax", response.headers["Set-Cookie"])
        profile = self.client.get("/api/auth/me")
        self.assertEqual(profile.json["user"]["id"], 7)

    def test_registration_rejects_short_password_before_database_access(self):
        with patch("routes.auth.create_user") as create_user:
            response = self.client.post(
                "/api/auth/register",
                json={
                    "name": "Route User",
                    "email": "user@example.com",
                    "password": "short",
                },
            )

        self.assertEqual(response.status_code, 400)
        create_user.assert_not_called()

    def test_registration_reports_database_unavailable(self):
        with patch(
            "routes.auth.create_user",
            side_effect=InterfaceError("Connection refused"),
        ):
            response = self.client.post(
                "/api/auth/register",
                json={
                    "name": "Route User",
                    "email": "user@example.com",
                    "password": "a-strong-password",
                },
            )

        self.assertEqual(response.status_code, 503)
        self.assertIn("MySQL connection", response.json["error"])

    def test_role_guard_rejects_users_without_admin_role(self):
        @require_roles("admin")
        def admin_only():
            return "ok"

        self.app.add_url_rule(
            "/api/admin-only",
            view_func=admin_only,
        )
        with self.client.session_transaction() as browser_session:
            browser_session["user"] = {"id": 4, "role": "user"}

        response = self.client.get("/api/admin-only")

        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json["error"], "Insufficient permissions")

    def test_login_uses_session_and_logout_clears_it(self):
        user = {
            "id": 12,
            "name": "Route User",
            "email": "user@example.com",
            "role": "user",
        }
        with patch("routes.auth.authenticate_user", return_value=user):
            response = self.client.post(
                "/api/auth/login",
                json={"email": "user@example.com", "password": "a-strong-password"},
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.get("/api/auth/me").json["user"], user)

        logout_response = self.client.post("/api/auth/logout")
        self.assertEqual(logout_response.status_code, 200)
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)

    def test_login_rejects_invalid_credentials(self):
        with patch("routes.auth.authenticate_user", return_value=None):
            response = self.client.post(
                "/api/auth/login",
                json={"email": "user@example.com", "password": "incorrect-password"},
            )

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json["error"], "Email or password is incorrect.")

    def test_dashboard_requires_an_authenticated_session(self):
        with patch("routes.dashboard.get_dashboard_summary") as get_summary:
            response = self.client.get("/api/dashboard/summary")

        self.assertEqual(response.status_code, 401)
        get_summary.assert_not_called()

    def test_dashboard_passes_validated_filters_to_the_service(self):
        with self.client.session_transaction() as browser_session:
            browser_session["user"] = {"id": 7, "role": "user"}

        expected = {
            "total_shipments": 12,
            "delivered_shipments": 8,
            "delayed_shipments": 1,
            "in_transit_shipments": 2,
            "high_risk_shipments": 0,
            "on_time_delivery_rate": 87.5,
            "average_delivery_time_days": 3.2,
            "average_delivery_cost": 42.75,
        }
        with patch(
            "routes.dashboard.get_dashboard_summary",
            return_value=expected,
        ) as get_summary:
            response = self.client.get(
                "/api/dashboard/summary",
                query_string={
                    "start_date": "2026-01-01",
                    "end_date": "2026-01-31",
                    "location": "Chennai",
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, expected)
        get_summary.assert_called_once_with({
            "start_date": "2026-01-01",
            "end_date": "2026-01-31",
            "location": "Chennai",
        })

    def test_dashboard_rejects_invalid_filter_ranges_before_database_access(self):
        with self.client.session_transaction() as browser_session:
            browser_session["user"] = {"id": 7, "role": "user"}

        with patch("routes.dashboard.get_dashboard_summary") as get_summary:
            response = self.client.get(
                "/api/dashboard/summary",
                query_string={
                    "start_date": "2026-02-01",
                    "end_date": "2026-01-01",
                },
            )

        self.assertEqual(response.status_code, 400)
        self.assertIn("Start date", response.json["error"])
        get_summary.assert_not_called()

    def test_analytics_endpoint_requires_an_authenticated_session(self):
        with patch("routes.analytics.get_route_analytics") as get_routes:
            response = self.client.get("/api/analytics/routes")

        self.assertEqual(response.status_code, 401)
        get_routes.assert_not_called()

    def test_analytics_passes_validated_filters_to_the_service(self):
        with self.client.session_transaction() as browser_session:
            browser_session["user"] = {"id": 7, "role": "user"}

        expected = [{"route_id": 3, "shipment_count": 4}]
        with patch(
            "routes.analytics.get_route_analytics",
            return_value=expected,
        ) as get_routes:
            response = self.client.get(
                "/api/analytics/routes",
                query_string={
                    "start_date": "2026-01-01",
                    "end_date": "2026-01-31",
                    "location": "Chennai",
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, {"items": expected})
        get_routes.assert_called_once_with({
            "start_date": "2026-01-01",
            "end_date": "2026-01-31",
            "location": "Chennai",
        })

    def test_analytics_rejects_invalid_filters_before_database_access(self):
        with self.client.session_transaction() as browser_session:
            browser_session["user"] = {"id": 7, "role": "user"}

        with patch("routes.analytics.get_location_analytics") as get_locations:
            response = self.client.get(
                "/api/analytics/locations",
                query_string={"start_date": "not-a-date"},
            )

        self.assertEqual(response.status_code, 400)
        self.assertIn("valid date", response.json["error"])
        get_locations.assert_not_called()

    def test_analytics_reports_database_unavailable(self):
        with self.client.session_transaction() as browser_session:
            browser_session["user"] = {"id": 7, "role": "user"}

        with patch(
            "routes.analytics.get_warehouse_analytics",
            side_effect=InterfaceError("Connection refused"),
        ):
            response = self.client.get("/api/analytics/warehouses")

        self.assertEqual(response.status_code, 503)
        self.assertIn("MySQL connection", response.json["error"])

    def test_prediction_status_requires_an_authenticated_session(self):
        with patch("routes.predictions.get_prediction_readiness") as get_readiness:
            response = self.client.get("/api/predictions/status")

        self.assertEqual(response.status_code, 401)
        get_readiness.assert_not_called()

    def test_prediction_status_reports_training_readiness(self):
        with self.client.session_transaction() as browser_session:
            browser_session["user"] = {"id": 7, "role": "user"}

        expected = {
            "ready": False,
            "message": "More history required.",
            "minimum_per_class": 5,
            "labeled_shipments": 3,
            "on_time_shipments": 2,
            "delayed_shipments": 1,
            "completed_shipments": 2,
        }
        with patch(
            "routes.predictions.get_prediction_readiness",
            return_value=expected,
        ):
            response = self.client.get("/api/predictions/status")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, expected)

    def test_prediction_rejects_invalid_delivery_window(self):
        with self.client.session_transaction() as browser_session:
            browser_session["user"] = {"id": 7, "role": "user"}

        with patch("routes.predictions.predict_delivery") as predict_delivery:
            response = self.client.post(
                "/api/predictions/delay",
                json={
                    "origin": "Chennai",
                    "destination": "Bengaluru",
                    "order_date": "2026-01-03",
                    "expected_delivery_date": "2026-01-03",
                    "distance_km": 350,
                    "warehouse_processing_hours": 2,
                    "traffic_condition": "moderate",
                    "weather_condition": "clear",
                },
            )

        self.assertEqual(response.status_code, 400)
        self.assertIn("after order date", response.json["error"])
        predict_delivery.assert_not_called()

    def test_prediction_reports_insufficient_training_data(self):
        from services.predictions import PredictionDataInsufficient

        with self.client.session_transaction() as browser_session:
            browser_session["user"] = {"id": 7, "role": "user"}

        readiness = {
            "ready": False,
            "message": "Add more completed shipment history.",
            "minimum_per_class": 5,
            "labeled_shipments": 2,
            "on_time_shipments": 2,
            "delayed_shipments": 0,
            "completed_shipments": 2,
        }
        with patch(
            "routes.predictions.predict_delivery",
            side_effect=PredictionDataInsufficient(readiness),
        ):
            response = self.client.post(
                "/api/predictions/delay",
                json={
                    "origin": "Chennai",
                    "destination": "Bengaluru",
                    "order_date": "2026-01-01",
                    "expected_delivery_date": "2026-01-05",
                    "distance_km": 350,
                    "warehouse_processing_hours": 2,
                    "traffic_condition": "moderate",
                    "weather_condition": "clear",
                },
            )

        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json["readiness"], readiness)

    def test_shipments_endpoint_requires_an_authenticated_session(self):
        with patch("routes.shipments.list_shipments") as list_shipments:
            response = self.client.get("/api/shipments")

        self.assertEqual(response.status_code, 401)
        list_shipments.assert_not_called()

    def test_shipments_list_validates_and_passes_filters(self):
        with self.client.session_transaction() as browser_session:
            browser_session["user"] = {"id": 7, "role": "user"}

        expected = {
            "items": [],
            "pagination": {"page": 2, "page_size": 5, "total": 0, "total_pages": 1},
        }
        with patch(
            "routes.shipments.list_shipments",
            return_value=expected,
        ) as list_shipments:
            response = self.client.get(
                "/api/shipments",
                query_string={
                    "search": "SR-100",
                    "status": "in_transit",
                    "origin": "Chennai",
                    "destination": "Bengaluru",
                    "start_date": "2026-01-01",
                    "end_date": "2026-01-31",
                    "sort_by": "shipment_code",
                    "sort_order": "asc",
                    "page": "2",
                    "page_size": "5",
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, expected)
        list_shipments.assert_called_once_with({
            "search": "SR-100",
            "status": "in_transit",
            "origin": "Chennai",
            "destination": "Bengaluru",
            "start_date": date(2026, 1, 1),
            "end_date": date(2026, 1, 31),
            "sort_by": "shipment_code",
            "sort_order": "ASC",
            "page": 2,
            "page_size": 5,
        })

    def test_shipment_create_rejects_inconsistent_dates_before_database_access(self):
        with self.client.session_transaction() as browser_session:
            browser_session["user"] = {"id": 7, "role": "user"}

        with patch("routes.shipments.create_shipment") as create_shipment:
            response = self.client.post(
                "/api/shipments",
                json={
                    "shipment_code": "SR-100",
                    "customer_name": "Test Customer",
                    "order_date": "2026-02-02",
                    "expected_delivery_date": "2026-02-01",
                    "origin": "Chennai",
                    "destination": "Bengaluru",
                    "distance_km": 350,
                },
            )

        self.assertEqual(response.status_code, 400)
        self.assertIn("Expected delivery date", response.json["error"])
        create_shipment.assert_not_called()

    def test_shipment_create_validates_and_persists_payload(self):
        with self.client.session_transaction() as browser_session:
            browser_session["user"] = {"id": 7, "role": "user"}

        created = {"shipment_id": 41, "shipment_code": "SR-100"}
        with patch(
            "routes.shipments.create_shipment",
            return_value=created,
        ) as create_shipment:
            response = self.client.post(
                "/api/shipments",
                json={
                    "shipment_code": " SR-100 ",
                    "customer_name": "Test Customer",
                    "order_date": "2026-02-01",
                    "dispatch_date": "2026-02-02",
                    "expected_delivery_date": "2026-02-05",
                    "actual_delivery_date": None,
                    "origin": "Chennai",
                    "destination": "Bengaluru",
                    "distance_km": "350.5",
                    "traffic_condition": "Heavy",
                    "weather_condition": "Rain",
                    "delivery_status": "in transit",
                },
            )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json["shipment"], created)
        self.assertEqual(create_shipment.call_args.args[0]["shipment_code"], "SR-100")
        self.assertEqual(create_shipment.call_args.args[0]["delivery_status"], "in_transit")
        self.assertEqual(create_shipment.call_args.args[0]["distance_km"], 350.5)

    def test_shipment_tracking_requires_an_authenticated_session(self):
        with patch("routes.shipments.get_simulated_tracking") as get_tracking:
            response = self.client.get("/api/shipments/41/tracking")

        self.assertEqual(response.status_code, 401)
        get_tracking.assert_not_called()

    def test_shipment_tracking_returns_simulated_status_for_existing_shipment(self):
        with self.client.session_transaction() as browser_session:
            browser_session["user"] = {"id": 7, "role": "user"}

        tracking = {
            "shipment_id": 41,
            "progress_percent": 50,
            "simulation_note": "Simulated, not live GPS.",
        }
        with patch(
            "routes.shipments.get_simulated_tracking",
            return_value=tracking,
        ) as get_tracking:
            response = self.client.get("/api/shipments/41/tracking")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, {"tracking": tracking})
        get_tracking.assert_called_once_with(41)

    def test_shipment_tracking_returns_not_found_for_missing_shipment(self):
        with self.client.session_transaction() as browser_session:
            browser_session["user"] = {"id": 7, "role": "user"}

        with patch("routes.shipments.get_simulated_tracking", return_value=None):
            response = self.client.get("/api/shipments/999/tracking")

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json["error"], "Shipment was not found.")

    def test_csv_import_validates_and_maps_display_headers(self):
        with self.client.session_transaction() as browser_session:
            browser_session["user"] = {"id": 7, "role": "user"}

        csv_content = (
            "Shipment ID,Customer Name,Order Date,Expected Delivery Date,Origin,"
            "Destination,Distance,Delivery Status\n"
            "SR-CSV-1,CSV Customer,2026-01-01,2026-01-03,Chennai,Bengaluru,350,pending\n"
        )
        with patch("routes.shipments.import_shipments", return_value=1) as import_shipments:
            response = self.client.post(
                "/api/shipments/import",
                data={"file": (BytesIO(csv_content.encode("utf-8")), "shipments.csv")},
                content_type="multipart/form-data",
            )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json["imported_count"], 1)
        imported_rows = import_shipments.call_args.args[0]
        self.assertEqual(imported_rows[0][0], 2)
        self.assertEqual(imported_rows[0][1]["shipment_code"], "SR-CSV-1")
        self.assertEqual(imported_rows[0][1]["delivery_status"], "pending")

    def test_xlsx_import_accepts_excel_date_cells(self):
        from openpyxl import Workbook

        with self.client.session_transaction() as browser_session:
            browser_session["user"] = {"id": 7, "role": "user"}

        workbook = Workbook()
        worksheet = workbook.active
        worksheet.append([
            "Shipment ID",
            "Customer Name",
            "Order Date",
            "Expected Delivery Date",
            "Origin",
            "Destination",
            "Distance",
            "Delivery Status",
        ])
        worksheet.append([
            1001,
            "Excel Customer",
            date(2026, 1, 1),
            date(2026, 1, 3),
            "Chennai",
            "Bengaluru",
            350,
            "pending",
        ])
        workbook_file = BytesIO()
        workbook.save(workbook_file)
        workbook_file.seek(0)

        with patch("routes.shipments.import_shipments", return_value=1) as import_shipments:
            response = self.client.post(
                "/api/shipments/import",
                data={"file": (workbook_file, "shipments.xlsx")},
                content_type="multipart/form-data",
            )

        self.assertEqual(response.status_code, 201)
        imported_rows = import_shipments.call_args.args[0]
        self.assertEqual(imported_rows[0][1]["shipment_code"], "1001")
        self.assertEqual(imported_rows[0][1]["order_date"], date(2026, 1, 1))

    def test_registration_stores_only_a_password_hash(self):
        cursor = MagicMock()
        cursor.lastrowid = 24
        connection = MagicMock()
        connection.cursor.return_value = cursor

        with patch("services.auth.get_db_connection", return_value=connection):
            from services.auth import create_user

            user = create_user(
                "Route User",
                "user@example.com",
                "a-strong-password",
            )

        stored_values = cursor.execute.call_args.args[1]
        self.assertNotEqual(stored_values[2], "a-strong-password")
        self.assertTrue(check_password_hash(stored_values[2], "a-strong-password"))
        self.assertEqual(user["id"], 24)
        connection.commit.assert_called_once()


if __name__ == "__main__":
    unittest.main()
