import mysql.connector
from flask import Blueprint, Response, current_app, jsonify

from services.datasets import (
    generate_sample_dataset_csv,
    get_dataset_export_csv,
    get_dataset_summary,
    get_sample_reference_ids,
)
from utils.auth import require_roles


datasets_bp = Blueprint("datasets", __name__, url_prefix="/api/datasets")


def _database_error():
    current_app.logger.exception("MySQL error while accessing datasets")
    return jsonify({
        "error": "Dataset service is unavailable. Check the MySQL connection.",
    }), 503


@datasets_bp.get("/summary")
@require_roles()
def dataset_summary():
    try:
        return jsonify(get_dataset_summary())
    except mysql.connector.Error:
        return _database_error()


@datasets_bp.get("/sample.csv")
@require_roles()
def sample_dataset():
    try:
        driver_ids, warehouse_ids = get_sample_reference_ids()
        content = generate_sample_dataset_csv(driver_ids, warehouse_ids)
        return Response(
            content,
            mimetype="text/csv",
            headers={"Content-Disposition": 'attachment; filename="smartroute-sample-1000.csv"'},
        )
    except mysql.connector.Error:
        return _database_error()


@datasets_bp.get("/export.csv")
@require_roles()
def export_dataset():
    try:
        content = get_dataset_export_csv()
        return Response(
            content,
            mimetype="text/csv",
            headers={"Content-Disposition": 'attachment; filename="smartroute-shipments.csv"'},
        )
    except mysql.connector.Error:
        return _database_error()
