import mysql.connector
from flask import Blueprint, current_app, jsonify

from services.dashboard import (
    get_dashboard_delays,
    get_dashboard_performance,
    get_dashboard_summary,
)
from utils.auth import require_roles
from utils.query_filters import parse_date_location_filters


dashboard_bp = Blueprint("dashboard", __name__, url_prefix="/api/dashboard")


def _parse_filters():
    return parse_date_location_filters()


def _dashboard_response(service):
    filters, error = _parse_filters()
    if error:
        return jsonify({"error": error}), 400
    try:
        return jsonify(service(filters))
    except mysql.connector.Error:
        current_app.logger.exception("MySQL error while loading dashboard data")
        return jsonify({
            "error": "Dashboard data is unavailable. Check the MySQL connection.",
        }), 503


@dashboard_bp.get("/summary")
@require_roles()
def summary():
    return _dashboard_response(get_dashboard_summary)


@dashboard_bp.get("/performance")
@require_roles()
def performance():
    return _dashboard_response(get_dashboard_performance)


@dashboard_bp.get("/delays")
@require_roles()
def delays():
    return _dashboard_response(get_dashboard_delays)
