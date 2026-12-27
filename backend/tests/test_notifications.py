import unittest
from unittest.mock import MagicMock, patch

from app import create_app
from services.notifications import (
    create_status_update_notifications,
    generate_shipment_alerts,
    get_notification_summary,
    list_notifications,
)
from services.shipments import update_shipment


class NotificationApiTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    def authenticate(self, role="user", user_id=7):
        with self.client.session_transaction() as browser_session:
            browser_session["user"] = {"id": user_id, "role": role}

    def test_notification_list_requires_authentication(self):
        with patch("routes.notifications.list_notifications") as list_items:
            response = self.client.get("/api/notifications")

        self.assertEqual(response.status_code, 401)
        list_items.assert_not_called()

    def test_notification_list_returns_only_current_users_records(self):
        self.authenticate(user_id=14)
        expected = [{"notification_id": 3, "is_read": False}]
        with patch(
            "routes.notifications.list_notifications",
            return_value=expected,
        ) as list_items:
            response = self.client.get(
                "/api/notifications",
                query_string={"unread_only": "true", "limit": "25"},
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, {"items": expected})
        list_items.assert_called_once_with(14, unread_only=True, limit=25)

    def test_notification_list_rejects_invalid_limit_before_database_access(self):
        self.authenticate()
        with patch("routes.notifications.list_notifications") as list_items:
            response = self.client.get(
                "/api/notifications",
                query_string={"limit": "201"},
            )

        self.assertEqual(response.status_code, 400)
        list_items.assert_not_called()

    def test_notification_summary_requires_a_numeric_user_id(self):
        self.authenticate(user_id=None)
        with patch("routes.notifications.get_notification_summary") as get_summary:
            response = self.client.get("/api/notifications/summary")

        self.assertEqual(response.status_code, 401)
        get_summary.assert_not_called()

    def test_only_admins_can_generate_shipment_alerts(self):
        self.authenticate("operator")
        with patch("routes.notifications.generate_shipment_alerts") as generate:
            response = self.client.post("/api/notifications/refresh")

        self.assertEqual(response.status_code, 403)
        generate.assert_not_called()

    def test_admin_can_generate_shipment_alerts(self):
        self.authenticate("admin")
        with patch(
            "routes.notifications.generate_shipment_alerts",
            return_value=4,
        ) as generate:
            response = self.client.post("/api/notifications/refresh")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, {"generated_count": 4})
        generate.assert_called_once_with()

    def test_user_can_mark_all_owned_notifications_read(self):
        self.authenticate(user_id=18)
        with patch(
            "routes.notifications.mark_all_notifications_read",
            return_value=3,
        ) as mark_all:
            response = self.client.post("/api/notifications/read-all")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, {"updated_count": 3})
        mark_all.assert_called_once_with(18)


class NotificationServiceTests(unittest.TestCase):
    def test_notification_summary_returns_zero_counts_for_empty_history(self):
        cursor = MagicMock()
        cursor.fetchone.return_value = {
            "total_count": 0,
            "unread_count": None,
            "critical_unread_count": None,
        }
        connection = MagicMock()
        connection.cursor.return_value = cursor

        with patch("services.notifications.get_db_connection", return_value=connection):
            summary = get_notification_summary(4)

        self.assertEqual(
            summary,
            {
                "total_count": 0,
                "unread_count": 0,
                "critical_unread_count": 0,
            },
        )

    def test_notification_list_scopes_query_to_user_and_unread_filter(self):
        cursor = MagicMock()
        cursor.fetchall.return_value = [{"notification_id": 6}]
        connection = MagicMock()
        connection.cursor.return_value = cursor

        with patch("services.notifications.get_db_connection", return_value=connection):
            result = list_notifications(12, unread_only=True, limit=20)

        self.assertEqual(result, [{"notification_id": 6}])
        self.assertIn("is_read = FALSE", cursor.execute.call_args.args[0])
        self.assertEqual(cursor.execute.call_args.args[1], (12, 20))

    def test_generate_shipment_alerts_commits_both_alert_checks(self):
        cursor = MagicMock()
        cursor.rowcount = 2
        connection = MagicMock()
        connection.cursor.return_value = cursor

        with patch("services.notifications.get_db_connection", return_value=connection):
            generated_count = generate_shipment_alerts()

        self.assertEqual(generated_count, 4)
        self.assertEqual(cursor.execute.call_count, 2)
        connection.commit.assert_called_once()
        connection.rollback.assert_not_called()

    def test_status_change_alert_targets_active_users(self):
        cursor = MagicMock()

        create_status_update_notifications(
            cursor,
            20,
            "SR-20",
            "in_transit",
            "delivered",
        )

        query, parameters = cursor.execute.call_args.args
        self.assertIn("FROM users", query)
        self.assertIn("is_active = TRUE", query)
        self.assertEqual(parameters[0], 20)
        self.assertIn("in transit to delivered", parameters[2])

    def test_shipment_status_update_records_notification_in_same_transaction(self):
        cursor = MagicMock()
        cursor.fetchone.side_effect = [
            {"shipment_id": 41, "delivery_status": "in_transit"},
            {"customer_id": 8},
            {"route_id": 5},
            {"shipment_id": 41, "delivery_status": "delivered"},
        ]
        connection = MagicMock()
        connection.cursor.return_value = cursor
        shipment = {
            "shipment_code": "SR-41",
            "customer_name": "Test Customer",
            "driver_id": None,
            "warehouse_id": None,
            "order_date": None,
            "dispatch_date": None,
            "expected_delivery_date": None,
            "actual_delivery_date": None,
            "origin": "Chennai",
            "destination": "Bengaluru",
            "distance_km": 350,
            "traffic_condition": "unknown",
            "weather_condition": "unknown",
            "warehouse_processing_hours": 0,
            "transportation_cost": 0,
            "delivery_status": "delivered",
        }

        with patch("services.shipments.get_db_connection", return_value=connection):
            with patch(
                "services.shipments.create_status_update_notifications"
            ) as create_notification:
                updated = update_shipment(41, shipment)

        self.assertEqual(updated["delivery_status"], "delivered")
        create_notification.assert_called_once_with(
            cursor,
            41,
            "SR-41",
            "in_transit",
            "delivered",
        )
        connection.commit.assert_called_once()


if __name__ == "__main__":
    unittest.main()
