import mysql.connector
from flask import Blueprint, current_app, jsonify, request, session

from services.notifications import (
    generate_shipment_alerts,
    get_notification_summary,
    list_notifications,
    mark_all_notifications_read,
    mark_notification_read,
)
from utils.auth import require_roles


notifications_bp = Blueprint(
    "notifications",
    __name__,
    url_prefix="/api/notifications",
)


def _error(message, status_code):
    return jsonify({"error": message}), status_code


def _database_error():
    current_app.logger.exception("MySQL error while accessing notifications")
    return _error(
        "Notification service is unavailable. Check the MySQL connection.",
        503,
    )


def _current_user_id():
    user_id = session["user"].get("id")
    if isinstance(user_id, bool) or not isinstance(user_id, int):
        return None
    return user_id


@notifications_bp.get("")
@require_roles()
def notifications_list():
    unread_value = request.args.get("unread_only", "false").lower()
    if unread_value not in {"true", "false"}:
        return _error("unread_only must be true or false.", 400)
    limit_value = request.args.get("limit", "100")
    try:
        limit = int(limit_value)
    except ValueError:
        return _error("Limit must be an integer from 1 to 200.", 400)
    if not 1 <= limit <= 200:
        return _error("Limit must be an integer from 1 to 200.", 400)
    user_id = _current_user_id()
    if user_id is None:
        return _error("Authenticated account could not be identified.", 401)
    try:
        items = list_notifications(
            user_id,
            unread_only=unread_value == "true",
            limit=limit,
        )
    except mysql.connector.Error:
        return _database_error()
    return jsonify({"items": items})


@notifications_bp.get("/summary")
@require_roles()
def notifications_summary():
    user_id = _current_user_id()
    if user_id is None:
        return _error("Authenticated account could not be identified.", 401)
    try:
        summary = get_notification_summary(user_id)
    except mysql.connector.Error:
        return _database_error()
    return jsonify(summary)


@notifications_bp.post("/refresh")
@require_roles("admin")
def notifications_refresh():
    try:
        generated_count = generate_shipment_alerts()
    except mysql.connector.Error:
        return _database_error()
    return jsonify({"generated_count": generated_count})


@notifications_bp.patch("/<int:notification_id>/read")
@require_roles()
def notification_read(notification_id):
    user_id = _current_user_id()
    if user_id is None:
        return _error("Authenticated account could not be identified.", 401)
    try:
        notification = mark_notification_read(
            notification_id,
            user_id,
        )
    except mysql.connector.Error:
        return _database_error()
    if notification is None:
        return _error("Notification was not found.", 404)
    return jsonify({"notification": notification})


@notifications_bp.post("/read-all")
@require_roles()
def notifications_read_all():
    user_id = _current_user_id()
    if user_id is None:
        return _error("Authenticated account could not be identified.", 401)
    try:
        updated_count = mark_all_notifications_read(user_id)
    except mysql.connector.Error:
        return _database_error()
    return jsonify({"updated_count": updated_count})
