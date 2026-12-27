import mysql.connector
from flask import Blueprint, current_app, jsonify

from services.database import check_database_connection


health_bp = Blueprint("health", __name__, url_prefix="/api")


@health_bp.get("/health")
def health():
    try:
        check_database_connection()
    except mysql.connector.Error as error:
        current_app.logger.warning("MySQL health check failed: %s", error)
        return jsonify({
            "status": "degraded",
            "service": "SmartRoute API",
            "database": {
                "status": "unavailable",
                "message": "Unable to connect to the configured MySQL database.",
            },
        }), 503

    return jsonify({
        "status": "ok",
        "service": "SmartRoute API",
        "database": {
            "status": "connected",
            "message": "MySQL connection and query succeeded.",
        },
    })
