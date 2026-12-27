from datetime import date
from decimal import Decimal, InvalidOperation

import mysql.connector
from flask import Blueprint, current_app, jsonify, request

from services.predictions import (
    PredictionDataInsufficient,
    get_prediction_readiness,
    predict_delivery,
)
from utils.auth import require_roles


predictions_bp = Blueprint("predictions", __name__, url_prefix="/api/predictions")
TRAFFIC_CONDITIONS = {"low", "moderate", "heavy", "severe", "unknown"}
WEATHER_CONDITIONS = {"clear", "rain", "storm", "fog", "snow", "unknown"}


def _parse_date(value, label):
    if not isinstance(value, str):
        raise ValueError(f"{label} must use YYYY-MM-DD format.")
    try:
        parsed = date.fromisoformat(value)
    except ValueError as error:
        raise ValueError(f"{label} must use YYYY-MM-DD format.") from error
    if parsed.isoformat() != value:
        raise ValueError(f"{label} must use YYYY-MM-DD format.")
    return parsed


def _parse_number(value, label, minimum, maximum):
    try:
        parsed = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as error:
        raise ValueError(f"{label} must be a valid number.") from error
    if not parsed.is_finite() or parsed < minimum or parsed > maximum:
        raise ValueError(f"{label} must be between {minimum} and {maximum}.")
    return float(parsed)


def _validate_payload(payload):
    if not isinstance(payload, dict):
        raise ValueError("A JSON object is required.")

    features = {}
    for field in ("origin", "destination"):
        value = payload.get(field)
        if not isinstance(value, str) or not value.strip() or len(value.strip()) > 100:
            raise ValueError(f"{field.title()} must contain 1 to 100 characters.")
        features[field] = value.strip()

    features["order_date"] = _parse_date(payload.get("order_date"), "Order date")
    features["expected_delivery_date"] = _parse_date(
        payload.get("expected_delivery_date"),
        "Expected delivery date",
    )
    days_promised = (
        features["expected_delivery_date"] - features["order_date"]
    ).days
    if days_promised < 1:
        raise ValueError("Expected delivery date must be after order date.")

    features["distance_km"] = _parse_number(
        payload.get("distance_km"),
        "Distance",
        Decimal("0.01"),
        Decimal("99999999.99"),
    )
    features["warehouse_processing_hours"] = _parse_number(
        payload.get("warehouse_processing_hours", 0),
        "Warehouse processing time",
        Decimal("0"),
        Decimal("10000"),
    )
    features["days_promised"] = days_promised
    features["order_weekday"] = features["order_date"].weekday()

    for field, choices in (
        ("traffic_condition", TRAFFIC_CONDITIONS),
        ("weather_condition", WEATHER_CONDITIONS),
    ):
        value = payload.get(field, "unknown")
        if not isinstance(value, str) or value.strip().lower() not in choices:
            raise ValueError(f"{field.replace('_', ' ').title()} is not supported.")
        features[field] = value.strip().lower()
    return features


@predictions_bp.get("/status")
@require_roles()
def status():
    try:
        return jsonify(get_prediction_readiness())
    except mysql.connector.Error:
        current_app.logger.exception("MySQL error while checking prediction readiness")
        return jsonify({
            "error": "Prediction data is unavailable. Check the MySQL connection.",
        }), 503


@predictions_bp.post("/delay")
@require_roles()
def delay_prediction():
    try:
        payload = _validate_payload(request.get_json(silent=True))
    except ValueError as error:
        return jsonify({"error": str(error)}), 400
    try:
        return jsonify({"prediction": predict_delivery(payload)})
    except PredictionDataInsufficient as error:
        return jsonify({
            "error": error.readiness["message"],
            "readiness": error.readiness,
        }), 409
    except mysql.connector.Error:
        current_app.logger.exception("MySQL error while predicting shipment delay")
        return jsonify({
            "error": "Prediction data is unavailable. Check the MySQL connection.",
        }), 503
