import unittest
from unittest.mock import MagicMock, patch

from app import create_app
from mysql.connector.errors import InterfaceError
from services.feedback import (
    FeedbackShipmentNotFoundError,
    submit_customer_feedback,
)


class FeedbackApiTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    def authenticate(self, role="user"):
        with self.client.session_transaction() as browser_session:
            browser_session["user"] = {"id": 7, "role": role}

    def test_customer_feedback_requires_authentication(self):
        with patch("routes.feedback.submit_customer_feedback") as submit:
            response = self.client.post("/api/feedback", json={})

        self.assertEqual(response.status_code, 401)
        submit.assert_not_called()

    def test_customer_can_submit_complaint_without_a_rating(self):
        self.authenticate()
        result = {
            "feedback_id": None,
            "complaint_id": 52,
            "shipment_code": "SR-100",
            "rating": None,
            "complaint_status": "open",
        }
        with patch(
            "routes.feedback.submit_customer_feedback",
            return_value=result,
        ) as submit:
            response = self.client.post(
                "/api/feedback",
                json={
                    "shipment_code": " SR-100 ",
                    "customer_name": " Route Customer ",
                    "rating": None,
                    "feedback_text": "",
                    "complaint": {
                        "subject": "Delivery concern",
                        "description": "Package arrived damaged.",
                        "priority": "high",
                    },
                },
            )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json["result"], result)
        submit.assert_called_once_with(
            "SR-100",
            "Route Customer",
            None,
            "",
            {
                "subject": "Delivery concern",
                "description": "Package arrived damaged.",
                "priority": "high",
            },
        )

    def test_feedback_rejects_invalid_rating_before_database_access(self):
        self.authenticate()
        with patch("routes.feedback.submit_customer_feedback") as submit:
            response = self.client.post(
                "/api/feedback",
                json={
                    "shipment_code": "SR-100",
                    "customer_name": "Route Customer",
                    "rating": 6,
                    "feedback_text": "Good delivery.",
                },
            )

        self.assertEqual(response.status_code, 400)
        self.assertIn("Rating", response.json["error"])
        submit.assert_not_called()

    def test_feedback_rejects_unhashable_complaint_priority(self):
        self.authenticate()
        with patch("routes.feedback.submit_customer_feedback") as submit:
            response = self.client.post(
                "/api/feedback",
                json={
                    "shipment_code": "SR-100",
                    "customer_name": "Route Customer",
                    "complaint": {
                        "subject": "Delivery concern",
                        "description": "Package arrived damaged.",
                        "priority": [],
                    },
                },
            )

        self.assertEqual(response.status_code, 400)
        self.assertIn("priority", response.json["error"])
        submit.assert_not_called()

    def test_customer_feedback_returns_404_for_mismatched_shipment_identity(self):
        self.authenticate()
        with patch(
            "routes.feedback.submit_customer_feedback",
            side_effect=FeedbackShipmentNotFoundError(
                "Shipment and customer name were not found."
            ),
        ):
            response = self.client.post(
                "/api/feedback",
                json={
                    "shipment_code": "SR-100",
                    "customer_name": "Wrong Customer",
                    "rating": 4,
                    "feedback_text": "Good delivery.",
                },
            )

        self.assertEqual(response.status_code, 404)
        self.assertEqual(
            response.json["error"],
            "Shipment and customer name were not found.",
        )

    def test_customer_can_check_feedback_and_complaint_status(self):
        self.authenticate()
        expected = {"feedback": [], "complaints": [{"status": "in_progress"}]}
        with patch(
            "routes.feedback.get_customer_feedback",
            return_value=expected,
        ) as get_feedback:
            response = self.client.get(
                "/api/feedback/customer",
                query_string={
                    "shipment_code": "SR-100",
                    "customer_name": "Route Customer",
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, expected)
        get_feedback.assert_called_once_with("SR-100", "Route Customer")

    def test_staff_feedback_list_requires_staff_role(self):
        self.authenticate()
        with patch("routes.feedback.list_customer_feedback") as list_feedback:
            response = self.client.get("/api/feedback")

        self.assertEqual(response.status_code, 403)
        list_feedback.assert_not_called()

    def test_admin_can_update_complaint_status(self):
        self.authenticate("admin")
        expected = {"complaint_id": 8, "status": "resolved"}
        with patch(
            "routes.feedback.update_complaint_status",
            return_value=expected,
        ) as update_status:
            response = self.client.patch(
                "/api/feedback/complaints/8",
                json={"status": "resolved"},
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["complaint"], expected)
        update_status.assert_called_once_with(8, "resolved")

    def test_staff_cannot_update_complaint_status_without_manage_role(self):
        self.authenticate("analyst")
        with patch("routes.feedback.update_complaint_status") as update_status:
            response = self.client.patch(
                "/api/feedback/complaints/8",
                json={"status": "resolved"},
            )

        self.assertEqual(response.status_code, 403)
        update_status.assert_not_called()


class FeedbackServiceTests(unittest.TestCase):
    def test_feedback_and_complaint_are_committed_together(self):
        cursor = MagicMock()
        cursor.fetchone.return_value = {"shipment_id": 12, "customer_id": 4}
        cursor.lastrowid = 23
        connection = MagicMock()
        connection.cursor.return_value = cursor

        with patch("services.feedback.get_db_connection", return_value=connection):
            result = submit_customer_feedback(
                "SR-100",
                "Route Customer",
                5,
                "Great delivery.",
                {
                    "subject": "No issue",
                    "description": "Thanks.",
                    "priority": "normal",
                },
            )

        self.assertEqual(result["feedback_id"], 23)
        self.assertEqual(result["complaint_id"], 23)
        connection.commit.assert_called_once()
        connection.rollback.assert_not_called()
        self.assertEqual(cursor.execute.call_count, 3)

    def test_feedback_transaction_rolls_back_after_database_failure(self):
        cursor = MagicMock()
        cursor.fetchone.return_value = {"shipment_id": 12, "customer_id": 4}
        cursor.lastrowid = 23
        cursor.execute.side_effect = [None, None, InterfaceError("Connection lost")]
        connection = MagicMock()
        connection.cursor.return_value = cursor

        with patch("services.feedback.get_db_connection", return_value=connection):
            with self.assertRaises(InterfaceError):
                submit_customer_feedback(
                    "SR-100",
                    "Route Customer",
                    5,
                    "Delivery was late.",
                    {
                        "subject": "Late delivery",
                        "description": "Package arrived late.",
                        "priority": "normal",
                    },
                )

        connection.rollback.assert_called_once()
        connection.commit.assert_not_called()


if __name__ == "__main__":
    unittest.main()
