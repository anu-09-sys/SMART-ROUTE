import mysql.connector
from flask import Blueprint, current_app, jsonify

from services.analytics import (
    get_driver_analytics,
    get_location_analytics,
    get_route_analytics,
    get_warehouse_analytics,
)
from utils.auth import require_roles
from utils.query_filters import parse_date_location_filters


analytics_bp = Blueprint("analytics", __name__, url_prefix="/api/analytics")


def _analytics_response(service):
    filters, error = parse_date_location_filters()
    if error:
        return jsonify({"error": error}), 400
    try:
        return jsonify({"items": service(filters)})
    except mysql.connector.Error:
        current_app.logger.exception("MySQL error while loading analytics")
        return jsonify({
            "error": "Analytics data is unavailable. Check the MySQL connection.",
        }), 503


@analytics_bp.get("/routes")
@require_roles()
def routes():
    return _analytics_response(get_route_analytics)


@analytics_bp.get("/locations")
@require_roles()
def locations():
    return _analytics_response(get_location_analytics)


@analytics_bp.get("/drivers")
@require_roles()
def drivers():
    return _analytics_response(get_driver_analytics)


@analytics_bp.get("/warehouses")
@require_roles()
def warehouses():
    return _analytics_response(get_warehouse_analytics)
