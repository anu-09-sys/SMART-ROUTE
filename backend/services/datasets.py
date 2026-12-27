import csv
from datetime import date, timedelta
from io import StringIO
import math
import random
from uuid import uuid4

from services.database import get_db_connection


SAMPLE_DATASET_ROW_COUNT = 1000
DATASET_HEADERS = [
    "Shipment ID",
    "Customer Name",
    "Order Date",
    "Dispatch Date",
    "Expected Delivery Date",
    "Actual Delivery Date",
    "Origin",
    "Destination",
    "Distance",
    "Driver ID",
    "Warehouse ID",
    "Traffic Condition",
    "Weather Condition",
    "Warehouse Processing Time",
    "Transportation Cost",
    "Delivery Status",
    "Customer Rating",
]

LOCATIONS = (
    "Chennai",
    "Bengaluru",
    "Hyderabad",
    "Mumbai",
    "Pune",
    "Coimbatore",
    "Kochi",
    "Mysuru",
)
TRAFFIC_CONDITIONS = ("low", "moderate", "heavy", "severe")
WEATHER_CONDITIONS = ("clear", "rain", "storm", "fog")


def _format_date(value):
    return value.isoformat() if value else ""


def _csv_safe(value):
    if isinstance(value, str) and value.lstrip(" \t\r\n")[:1] in {"=", "+", "-", "@"}:
        return f"'{value}"
    return value


def generate_sample_rows(driver_ids=(), warehouse_ids=(), anchor_date=None):
    anchor_date = anchor_date or date.today()
    rng = random.Random(20261206)
    batch_id = uuid4().hex[:8].upper()
    statuses = (
        ["delivered"] * 700
        + ["delayed"] * 200
        + ["in_transit"] * 50
        + ["pending"] * 50
    )
    rng.shuffle(statuses)

    rows = []
    for index, status in enumerate(statuses, start=1):
        days_ago = (
            rng.randint(30, 700)
            if status == "delayed"
            else rng.randint(20, 700)
            if status == "delivered"
            else rng.randint(0, 6)
        )
        order_date = anchor_date - timedelta(days=days_ago)
        distance = rng.randrange(80, 1601, 10)
        transit_days = max(1, math.ceil(distance / 400))
        dispatch_date = order_date + timedelta(
            days=rng.randint(0, min(2, transit_days))
        )
        expected_date = order_date + timedelta(
            days=transit_days + rng.randint(1, 3)
        )

        actual_date = None
        if status == "delivered":
            if rng.random() < 0.22:
                actual_date = expected_date + timedelta(days=rng.randint(1, 5))
            else:
                on_time_window = (expected_date - dispatch_date).days
                actual_date = max(
                    dispatch_date,
                    expected_date - timedelta(
                        days=rng.randint(0, min(2, on_time_window))
                    ),
                )

        origin = rng.choice(LOCATIONS)
        destination = rng.choice([item for item in LOCATIONS if item != origin])
        rating = (
            rng.choices((1, 2, 3, 4, 5), weights=(5, 8, 15, 32, 40), k=1)[0]
            if status == "delivered" and rng.random() < 0.88
            else ""
        )
        driver_id = rng.choice(driver_ids) if driver_ids else ""
        warehouse_id = rng.choice(warehouse_ids) if warehouse_ids else ""

        rows.append([
            f"SAMPLE-{batch_id}-{index:04d}",
            f"Sample Customer {rng.randint(1, 250):03d}",
            _format_date(order_date),
            _format_date(dispatch_date),
            _format_date(expected_date),
            _format_date(actual_date),
            origin,
            destination,
            f"{distance:.2f}",
            driver_id,
            warehouse_id,
            rng.choices(TRAFFIC_CONDITIONS, weights=(18, 45, 28, 9), k=1)[0],
            rng.choices(WEATHER_CONDITIONS, weights=(58, 25, 8, 9), k=1)[0],
            f"{rng.uniform(0.5, 18):.2f}",
            f"{distance * rng.uniform(0.7, 1.8):.2f}",
            status,
            rating,
        ])
    return rows


def generate_sample_dataset_csv(driver_ids=(), warehouse_ids=(), anchor_date=None):
    output = StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(DATASET_HEADERS)
    writer.writerows(
        generate_sample_rows(
            driver_ids=driver_ids,
            warehouse_ids=warehouse_ids,
            anchor_date=anchor_date,
        )
    )
    return output.getvalue()


def get_dataset_summary():
    connection = get_db_connection()
    cursor = None
    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            """
            SELECT
              COUNT(*) AS total_shipments,
              SUM(CASE WHEN delivery_status = 'delivered' THEN 1 ELSE 0 END)
                AS delivered_shipments,
              SUM(CASE WHEN delivery_status = 'delayed' THEN 1 ELSE 0 END)
                AS delayed_shipments,
              SUM(CASE WHEN delivery_status = 'in_transit' THEN 1 ELSE 0 END)
                AS in_transit_shipments,
              SUM(CASE WHEN delivery_status = 'pending' THEN 1 ELSE 0 END)
                AS pending_shipments,
              SUM(CASE WHEN delivery_status = 'cancelled' THEN 1 ELSE 0 END)
                AS cancelled_shipments,
              SUM(CASE WHEN driver_id IS NULL THEN 1 ELSE 0 END)
                AS shipments_without_driver,
              SUM(CASE WHEN warehouse_id IS NULL THEN 1 ELSE 0 END)
                AS shipments_without_warehouse,
              SUM(CASE
                WHEN delivery_status = 'delivered' AND actual_delivery_date IS NULL
                THEN 1 ELSE 0
              END) AS delivered_without_actual_date,
              (
                SELECT COUNT(DISTINCT shipment_id)
                FROM customer_feedback
              ) AS rated_shipments,
              (
                SELECT AVG(rating)
                FROM customer_feedback
              ) AS average_customer_rating
            FROM shipments
            """
        )
        row = cursor.fetchone()
        numeric_fields = (
            "total_shipments",
            "delivered_shipments",
            "delayed_shipments",
            "in_transit_shipments",
            "pending_shipments",
            "cancelled_shipments",
            "shipments_without_driver",
            "shipments_without_warehouse",
            "delivered_without_actual_date",
            "rated_shipments",
        )
        summary = {field: int(row[field] or 0) for field in numeric_fields}
        average_rating = row["average_customer_rating"]
        summary["average_customer_rating"] = (
            float(average_rating) if average_rating is not None else None
        )
        return summary
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


def get_sample_reference_ids():
    connection = get_db_connection()
    cursor = None
    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            """
            SELECT driver_id
            FROM drivers
            WHERE employment_status = 'active'
            ORDER BY driver_id
            """
        )
        driver_ids = [row["driver_id"] for row in cursor.fetchall()]
        cursor.execute(
            """
            SELECT warehouse_id
            FROM warehouses
            WHERE is_active = TRUE
            ORDER BY warehouse_id
            """
        )
        warehouse_ids = [row["warehouse_id"] for row in cursor.fetchall()]
        return driver_ids, warehouse_ids
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


def get_dataset_export_csv():
    connection = get_db_connection()
    cursor = None
    try:
        cursor = connection.cursor()
        cursor.execute(
            """
            SELECT
              s.shipment_code,
              c.full_name,
              s.order_date,
              s.dispatch_date,
              s.expected_delivery_date,
              s.actual_delivery_date,
              r.origin,
              r.destination,
              s.distance_km,
              s.driver_id,
              s.warehouse_id,
              s.traffic_condition,
              s.weather_condition,
              s.warehouse_processing_hours,
              s.transportation_cost,
              s.delivery_status,
              (
                SELECT feedback.rating
                FROM customer_feedback feedback
                WHERE feedback.shipment_id = s.shipment_id
                ORDER BY feedback.submitted_at DESC, feedback.feedback_id DESC
                LIMIT 1
              ) AS customer_rating
            FROM shipments s
            JOIN customers c ON c.customer_id = s.customer_id
            JOIN routes r ON r.route_id = s.route_id
            ORDER BY s.order_date DESC, s.shipment_id DESC
            """
        )
        output = StringIO(newline="")
        writer = csv.writer(output)
        writer.writerow(DATASET_HEADERS)
        for row in cursor.fetchall():
            writer.writerow([_csv_safe(value) for value in row])
        return output.getvalue()
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()
