import math
import re
import zipfile
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from numbers import Real
from pathlib import Path

import mysql.connector
import pandas as pd
from flask import Blueprint, current_app, jsonify, request
from mysql.connector import errorcode

from services.shipments import (
    ShipmentImportError,
    ShipmentValidationError,
    create_shipment,
    delete_shipment,
    get_shipment,
    get_shipment_options,
    import_shipments,
    list_shipments,
    update_shipment,
)
from services.tracking import get_simulated_tracking
from utils.auth import require_roles


shipments_bp = Blueprint("shipments", __name__, url_prefix="/api/shipments")
DELIVERY_STATUSES = {"pending", "in_transit", "delivered", "delayed", "cancelled"}
TRAFFIC_CONDITIONS = {"low", "moderate", "heavy", "severe", "unknown"}
WEATHER_CONDITIONS = {"clear", "rain", "storm", "fog", "snow", "unknown"}
MAX_IMPORT_ROWS = 5000
REQUIRED_IMPORT_COLUMNS = {
    "shipment_code",
    "customer_name",
    "order_date",
    "expected_delivery_date",
    "origin",
    "destination",
    "distance_km",
}
IMPORT_ALIASES = {
    "shipment_id": "shipment_code",
    "distance": "distance_km",
    "warehouse_processing_time": "warehouse_processing_hours",
    "rating": "customer_rating",
}


def _error(message, status_code):
    return jsonify({"error": message}), status_code


def _parse_iso_date(value, label, required=False):
    if value is None or value == "":
        if required:
            raise ShipmentValidationError(f"{label} is required.")
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if not isinstance(value, str):
        raise ShipmentValidationError(f"{label} must use YYYY-MM-DD format.")
    try:
        parsed = date.fromisoformat(value.strip())
    except ValueError as error:
        raise ShipmentValidationError(
            f"{label} must use YYYY-MM-DD format."
        ) from error
    if parsed.isoformat() != value.strip():
        raise ShipmentValidationError(f"{label} must use YYYY-MM-DD format.")
    return parsed


def _text(value, label, maximum, required=True, numeric_code=False):
    if value is None or (isinstance(value, float) and math.isnan(value)):
        if required:
            raise ShipmentValidationError(f"{label} is required.")
        return None
    if numeric_code and isinstance(value, Real) and not isinstance(value, bool):
        if not math.isfinite(float(value)) or not float(value).is_integer():
            raise ShipmentValidationError(f"{label} must be a whole number or text.")
        value = str(int(value))
    if not isinstance(value, str):
        if not required and (value is None or pd.isna(value)):
            return None
        raise ShipmentValidationError(f"{label} must be text.")
    value = value.strip()
    if not value:
        if required:
            raise ShipmentValidationError(f"{label} is required.")
        return None
    if len(value) > maximum:
        raise ShipmentValidationError(f"{label} must be no more than {maximum} characters.")
    return value


def _number(value, label, required=False, default=None, minimum=0, maximum=None):
    if value is None or value == "" or (isinstance(value, float) and math.isnan(value)):
        if required:
            raise ShipmentValidationError(f"{label} is required.")
        return default
    try:
        parsed = Decimal(str(value).strip())
    except (InvalidOperation, AttributeError) as error:
        raise ShipmentValidationError(f"{label} must be a valid number.") from error
    if not parsed.is_finite() or parsed < minimum or (
        maximum is not None and parsed > maximum
    ):
        limit = f" between {minimum} and {maximum}" if maximum is not None else f" at least {minimum}"
        raise ShipmentValidationError(f"{label} must be{limit}.")
    return float(parsed)


def _identifier(value, label):
    if value is None or value == "" or (isinstance(value, float) and math.isnan(value)):
        return None
    try:
        parsed = Decimal(str(value).strip())
    except (InvalidOperation, AttributeError) as error:
        raise ShipmentValidationError(f"{label} must be a positive whole number.") from error
    if (
        not parsed.is_finite()
        or parsed != parsed.to_integral_value()
        or parsed < 1
        or parsed > 18446744073709551615
    ):
        raise ShipmentValidationError(f"{label} must be a positive whole number.")
    return int(parsed)


def _customer_rating(value):
    if value is None or value == "" or (
        isinstance(value, float) and math.isnan(value)
    ):
        return None
    try:
        parsed = Decimal(str(value).strip())
    except (InvalidOperation, AttributeError) as error:
        raise ShipmentValidationError(
            "Customer rating must be a whole number from 1 to 5."
        ) from error
    if (
        not parsed.is_finite()
        or parsed != parsed.to_integral_value()
        or parsed < 1
        or parsed > 5
    ):
        raise ShipmentValidationError(
            "Customer rating must be a whole number from 1 to 5."
        )
    return int(parsed)


def _enum(value, label, choices, default):
    normalized = str(value or default).strip().lower().replace(" ", "_")
    if normalized not in choices:
        available = ", ".join(sorted(choices))
        raise ShipmentValidationError(f"{label} must be one of: {available}.")
    return normalized


def _validate_shipment(payload):
    if not isinstance(payload, dict):
        raise ShipmentValidationError("A JSON object is required.")

    shipment = {
        "shipment_code": _text(
            payload.get("shipment_code"),
            "Shipment ID",
            50,
            numeric_code=True,
        ),
        "customer_name": _text(payload.get("customer_name"), "Customer name", 120),
        "order_date": _parse_iso_date(payload.get("order_date"), "Order date", required=True),
        "dispatch_date": _parse_iso_date(payload.get("dispatch_date"), "Dispatch date"),
        "expected_delivery_date": _parse_iso_date(
            payload.get("expected_delivery_date"),
            "Expected delivery date",
            required=True,
        ),
        "actual_delivery_date": _parse_iso_date(
            payload.get("actual_delivery_date"),
            "Actual delivery date",
        ),
        "origin": _text(payload.get("origin"), "Origin", 100),
        "destination": _text(payload.get("destination"), "Destination", 100),
        "distance_km": _number(
            payload.get("distance_km"),
            "Distance",
            required=True,
            minimum=0.01,
            maximum=99999999.99,
        ),
        "driver_id": _identifier(payload.get("driver_id"), "Driver ID"),
        "warehouse_id": _identifier(payload.get("warehouse_id"), "Warehouse ID"),
        "traffic_condition": _enum(
            payload.get("traffic_condition"),
            "Traffic condition",
            TRAFFIC_CONDITIONS,
            "unknown",
        ),
        "weather_condition": _enum(
            payload.get("weather_condition"),
            "Weather condition",
            WEATHER_CONDITIONS,
            "unknown",
        ),
        "warehouse_processing_hours": _number(
            payload.get("warehouse_processing_hours"),
            "Warehouse processing time",
            default=0,
            maximum=999999.99,
        ),
        "transportation_cost": _number(
            payload.get("transportation_cost"),
            "Transportation cost",
            default=0,
            maximum=9999999999.99,
        ),
        "delivery_status": _enum(
            payload.get("delivery_status"),
            "Delivery status",
            DELIVERY_STATUSES,
            "pending",
        ),
    }

    if shipment["origin"].casefold() == shipment["destination"].casefold():
        raise ShipmentValidationError("Origin and destination must be different.")
    if shipment["expected_delivery_date"] < shipment["order_date"]:
        raise ShipmentValidationError(
            "Expected delivery date must be on or after the order date."
        )
    if (
        shipment["dispatch_date"]
        and shipment["dispatch_date"] < shipment["order_date"]
    ):
        raise ShipmentValidationError("Dispatch date cannot be before the order date.")
    if (
        shipment["dispatch_date"]
        and shipment["dispatch_date"] > shipment["expected_delivery_date"]
    ):
        raise ShipmentValidationError(
            "Dispatch date cannot be after the expected delivery date."
        )
    delivery_start = shipment["dispatch_date"] or shipment["order_date"]
    if (
        shipment["actual_delivery_date"]
        and shipment["actual_delivery_date"] < delivery_start
    ):
        raise ShipmentValidationError(
            "Actual delivery date cannot be before dispatch or order date."
        )
    if (
        shipment["delivery_status"] == "delivered"
        and shipment["actual_delivery_date"] is None
    ):
        raise ShipmentValidationError(
            "Actual delivery date is required for a delivered shipment."
        )
    return shipment


def _parse_list_filters():
    filters = {}
    search = request.args.get("search", "").strip()
    if len(search) > 50:
        return None, "Shipment search must contain no more than 50 characters."
    filters["search"] = search or None

    status = request.args.get("status", "").strip().lower()
    if status and status not in DELIVERY_STATUSES:
        return None, "Delivery status is invalid."
    filters["status"] = status or None

    for field in ("origin", "destination"):
        value = request.args.get(field, "").strip()
        if len(value) > 100:
            return None, f"{field.title()} must contain no more than 100 characters."
        filters[field] = value or None

    for field in ("start_date", "end_date"):
        value = request.args.get(field, "").strip()
        try:
            filters[field] = (
                _parse_iso_date(value, field.replace("_", " ").title())
                if value
                else None
            )
        except ShipmentValidationError as error:
            return None, str(error)

    if (
        filters["start_date"]
        and filters["end_date"]
        and filters["start_date"] > filters["end_date"]
    ):
        return None, "Start date must be on or before end date."

    sort_by = request.args.get("sort_by", "order_date")
    if sort_by not in {
        "shipment_code",
        "order_date",
        "expected_delivery_date",
        "delivery_status",
        "transportation_cost",
        "created_at",
    }:
        return None, "Sort field is invalid."
    sort_order = request.args.get("sort_order", "desc").lower()
    if sort_order not in {"asc", "desc"}:
        return None, "Sort order must be asc or desc."

    page = _positive_query_int("page", 1, 1000000)
    page_size = _positive_query_int("page_size", 20, 100)
    if page is None or page_size is None:
        return None, "Page must be positive and page size must be between 1 and 100."
    filters["sort_by"] = sort_by
    filters["sort_order"] = sort_order.upper()
    filters["page"] = page
    filters["page_size"] = page_size
    return filters, None


def _positive_query_int(name, default, maximum):
    value = request.args.get(name)
    if value is None:
        return default
    try:
        parsed = int(value)
    except ValueError:
        return None
    return parsed if 1 <= parsed <= maximum else None


def _database_error():
    current_app.logger.exception("MySQL error while accessing shipments")
    return _error("Shipment service is unavailable. Check the MySQL connection.", 503)


@shipments_bp.get("")
@require_roles()
def shipments_list():
    filters, error = _parse_list_filters()
    if error:
        return _error(error, 400)
    try:
        return jsonify(list_shipments(filters))
    except mysql.connector.Error:
        return _database_error()


@shipments_bp.get("/options")
@require_roles()
def shipment_options():
    try:
        return jsonify(get_shipment_options())
    except mysql.connector.Error:
        return _database_error()


@shipments_bp.post("")
@require_roles()
def shipments_create():
    try:
        shipment = _validate_shipment(request.get_json(silent=True))
    except ShipmentValidationError as error:
        return _error(str(error), 400)
    try:
        created = create_shipment(shipment)
        return jsonify({"shipment": created}), 201
    except ShipmentValidationError as error:
        return _error(str(error), 400)
    except mysql.connector.IntegrityError as error:
        if error.errno == errorcode.ER_DUP_ENTRY:
            return _error("A shipment with this Shipment ID already exists.", 409)
        current_app.logger.exception("Shipment integrity error")
        return _error("Shipment data conflicts with a related database record.", 400)
    except mysql.connector.Error:
        return _database_error()


@shipments_bp.post("/import")
@require_roles()
def shipments_import():
    upload = request.files.get("file")
    if upload is None or not upload.filename:
        return _error("Choose a CSV or Excel file to import.", 400)

    extension = Path(upload.filename).suffix.lower()
    if extension not in {".csv", ".xlsx"}:
        return _error("Only CSV and .xlsx files are supported.", 400)

    try:
        if extension == ".csv":
            dataframe = pd.read_csv(upload, dtype=object, keep_default_na=False)
        else:
            dataframe = pd.read_excel(upload, dtype=object, keep_default_na=False)
    except (
        pd.errors.EmptyDataError,
        pd.errors.ParserError,
        ValueError,
        UnicodeDecodeError,
        zipfile.BadZipFile,
    ):
        return _error("The uploaded file could not be read. Check its format and headers.", 400)

    if len(dataframe.index) > MAX_IMPORT_ROWS:
        return _error(f"Import files may contain at most {MAX_IMPORT_ROWS} rows.", 400)

    normalized_headers = []
    for header in dataframe.columns:
        normalized = re.sub(r"[^a-z0-9]+", "_", str(header).strip().lower()).strip("_")
        normalized_headers.append(IMPORT_ALIASES.get(normalized, normalized))
    if len(set(normalized_headers)) != len(normalized_headers):
        return _error("The file contains duplicate columns after header normalization.", 400)
    dataframe.columns = normalized_headers
    missing_columns = sorted(REQUIRED_IMPORT_COLUMNS - set(dataframe.columns))
    if missing_columns:
        return _error(
            f"Missing required columns: {', '.join(missing_columns)}.",
            400,
        )

    shipment_rows = []
    seen_codes = set()
    for row_number, (_, row) in enumerate(dataframe.iterrows(), start=2):
        values = row.to_dict()
        if all(value is None or pd.isna(value) or str(value).strip() == "" for value in values.values()):
            continue
        try:
            shipment = _validate_shipment(values)
            shipment["customer_rating"] = _customer_rating(
                values.get("customer_rating")
            )
        except ShipmentValidationError as error:
            return _error(f"Row {row_number}: {error}", 400)
        normalized_code = shipment["shipment_code"].casefold()
        if normalized_code in seen_codes:
            return _error(f"Row {row_number}: duplicate Shipment ID in this file.", 400)
        seen_codes.add(normalized_code)
        shipment_rows.append((row_number, shipment))

    if not shipment_rows:
        return _error("The file does not contain any shipment rows.", 400)

    try:
        imported_count = import_shipments(shipment_rows)
        return jsonify({"imported_count": imported_count}), 201
    except ShipmentImportError as error:
        return _error(f"Row {error.row_number}: {error}", error.status_code)
    except mysql.connector.Error:
        return _database_error()


@shipments_bp.get("/<int:shipment_id>")
@require_roles()
def shipment_detail(shipment_id):
    try:
        shipment = get_shipment(shipment_id)
    except mysql.connector.Error:
        return _database_error()
    if shipment is None:
        return _error("Shipment was not found.", 404)
    return jsonify({"shipment": shipment})


@shipments_bp.get("/<int:shipment_id>/tracking")
@require_roles()
def shipment_tracking(shipment_id):
    try:
        tracking = get_simulated_tracking(shipment_id)
    except mysql.connector.Error:
        return _database_error()
    if tracking is None:
        return _error("Shipment was not found.", 404)
    return jsonify({"tracking": tracking})


@shipments_bp.put("/<int:shipment_id>")
@require_roles()
def shipment_update(shipment_id):
    try:
        shipment = _validate_shipment(request.get_json(silent=True))
    except ShipmentValidationError as error:
        return _error(str(error), 400)
    try:
        updated = update_shipment(shipment_id, shipment)
        if updated is None:
            return _error("Shipment was not found.", 404)
        return jsonify({"shipment": updated})
    except ShipmentValidationError as error:
        return _error(str(error), 400)
    except mysql.connector.IntegrityError as error:
        if error.errno == errorcode.ER_DUP_ENTRY:
            return _error("A shipment with this Shipment ID already exists.", 409)
        current_app.logger.exception("Shipment integrity error")
        return _error("Shipment data conflicts with a related database record.", 400)
    except mysql.connector.Error:
        return _database_error()


@shipments_bp.delete("/<int:shipment_id>")
@require_roles()
def shipment_remove(shipment_id):
    try:
        deleted = delete_shipment(shipment_id)
    except mysql.connector.Error:
        return _database_error()
    if not deleted:
        return _error("Shipment was not found.", 404)
    return jsonify({"message": "Shipment deleted successfully."})
