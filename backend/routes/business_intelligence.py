import mysql.connector
from flask import Blueprint, current_app, jsonify

from services.business_intelligence import get_business_intelligence
from utils.auth import require_roles
from utils.query_filters import parse_date_location_filters


business_intelligence_bp = Blueprint(
    "business_intelligence",
    __name__,
    url_prefix="/api/business-intelligence",
)


@business_intelligence_bp.get("")
@require_roles()
def overview():
    filters, error = parse_date_location_filters()
    if error:
        return jsonify({"error": error}), 400
    try:
        return jsonify(get_business_intelligence(filters))
    except mysql.connector.Error:
        current_app.logger.exception("MySQL error while loading business intelligence")
        return jsonify({
            "error": "Business intelligence data is unavailable. Check the MySQL connection.",
        }), 503
