import mysql.connector
from flask import Blueprint, current_app, jsonify, request

from services.feedback import (
    FeedbackShipmentNotFoundError,
    get_customer_feedback,
    get_feedback_summary,
    list_customer_feedback,
    submit_customer_feedback,
    update_complaint_status,
)
from utils.auth import require_roles


feedback_bp = Blueprint("feedback", __name__, url_prefix="/api/feedback")
STAFF_ROLES = ("admin", "analyst", "operator")
COMPLAINT_STATUSES = {"open", "in_progress", "resolved", "closed"}
COMPLAINT_PRIORITIES = {"low", "normal", "high", "urgent"}
MAX_FEEDBACK_LENGTH = 2000
MAX_COMPLAINT_LENGTH = 4000


def _error(message, status_code):
    return jsonify({"error": message}), status_code


def _database_error():
    current_app.logger.exception("MySQL error while accessing customer feedback")
    return _error(
        "Customer feedback service is unavailable. Check the MySQL connection.",
        503,
    )


def _identity(payload):
    if not isinstance(payload, dict):
        return None, None, "A JSON request body is required."
    shipment_code = payload.get("shipment_code")
    customer_name = payload.get("customer_name")
    if not isinstance(shipment_code, str) or not shipment_code.strip():
        return None, None, "Shipment ID is required."
    if len(shipment_code.strip()) > 50:
        return None, None, "Shipment ID must be 50 characters or fewer."
    if not isinstance(customer_name, str) or not customer_name.strip():
        return None, None, "Customer name is required."
    if len(customer_name.strip()) > 120:
        return None, None, "Customer name must be 120 characters or fewer."
    return shipment_code.strip(), customer_name.strip(), None


@feedback_bp.get("")
@require_roles(*STAFF_ROLES)
def feedback_list():
    try:
        return jsonify(list_customer_feedback())
    except mysql.connector.Error:
        return _database_error()


@feedback_bp.get("/summary")
@require_roles(*STAFF_ROLES)
def feedback_summary():
    try:
        return jsonify(get_feedback_summary())
    except mysql.connector.Error:
        return _database_error()


@feedback_bp.get("/customer")
@require_roles()
def customer_feedback():
    shipment_code, customer_name, error = _identity({
        "shipment_code": request.args.get("shipment_code"),
        "customer_name": request.args.get("customer_name"),
    })
    if error:
        return _error(error, 400)
    try:
        record = get_customer_feedback(shipment_code, customer_name)
    except FeedbackShipmentNotFoundError as exception:
        return _error(str(exception), 404)
    except mysql.connector.Error:
        return _database_error()
    return jsonify(record)


@feedback_bp.post("")
@require_roles()
def feedback_create():
    payload = request.get_json(silent=True)
    shipment_code, customer_name, error = _identity(payload)
    if error:
        return _error(error, 400)

    rating = payload.get("rating")
    if rating is not None and (
        isinstance(rating, bool)
        or not isinstance(rating, int)
        or not 1 <= rating <= 5
    ):
        return _error("Rating must be a whole number from 1 to 5.", 400)

    feedback_text = payload.get("feedback_text", "")
    if not isinstance(feedback_text, str):
        return _error("Feedback must be text.", 400)
    feedback_text = feedback_text.strip()
    if len(feedback_text) > MAX_FEEDBACK_LENGTH:
        return _error(
            f"Feedback must be {MAX_FEEDBACK_LENGTH} characters or fewer.",
            400,
        )

    complaint_payload = payload.get("complaint")
    complaint = None
    if complaint_payload is not None:
        if not isinstance(complaint_payload, dict):
            return _error("Complaint details must be an object.", 400)
        subject = complaint_payload.get("subject")
        description = complaint_payload.get("description")
        priority = complaint_payload.get("priority", "normal")
        if not isinstance(subject, str) or not subject.strip() or len(subject.strip()) > 160:
            return _error("Complaint subject must contain 1 to 160 characters.", 400)
        if (
            not isinstance(description, str)
            or not description.strip()
            or len(description.strip()) > MAX_COMPLAINT_LENGTH
        ):
            return _error(
                f"Complaint description must contain 1 to {MAX_COMPLAINT_LENGTH} characters.",
                400,
            )
        if not isinstance(priority, str) or priority not in COMPLAINT_PRIORITIES:
            return _error("Complaint priority is invalid.", 400)
        complaint = {
            "subject": subject.strip(),
            "description": description.strip(),
            "priority": priority,
        }
    if feedback_text and rating is None:
        return _error("Select a rating to include delivery experience feedback.", 400)
    if rating is None and complaint is None:
        return _error("Select a rating or submit a complaint.", 400)

    try:
        result = submit_customer_feedback(
            shipment_code,
            customer_name,
            rating,
            feedback_text,
            complaint,
        )
    except FeedbackShipmentNotFoundError as exception:
        return _error(str(exception), 404)
    except mysql.connector.Error:
        return _database_error()
    return jsonify({"result": result}), 201


@feedback_bp.patch("/complaints/<int:complaint_id>")
@require_roles("admin", "operator")
def complaint_update(complaint_id):
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return _error("A JSON request body is required.", 400)
    status = payload.get("status")
    if not isinstance(status, str) or status not in COMPLAINT_STATUSES:
        return _error("Complaint status is invalid.", 400)
    try:
        complaint = update_complaint_status(complaint_id, status)
    except mysql.connector.Error:
        return _database_error()
    if complaint is None:
        return _error("Complaint was not found.", 404)
    return jsonify({"complaint": complaint})
