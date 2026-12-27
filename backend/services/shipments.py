from datetime import date, datetime
from decimal import Decimal
import uuid

import mysql.connector

from services.database import get_db_connection
from services.notifications import create_status_update_notifications


SHIPMENT_SELECT = """
SELECT
  s.shipment_id,
  s.shipment_code,
  c.full_name AS customer_name,
  s.order_date,
  s.dispatch_date,
  s.expected_delivery_date,
  s.actual_delivery_date,
  r.origin,
  r.destination,
  s.distance_km,
  s.driver_id,
  d.driver_code,
  d.full_name AS driver_name,
  s.warehouse_id,
  w.warehouse_name,
  s.traffic_condition,
  s.weather_condition,
  s.warehouse_processing_hours,
  s.transportation_cost,
  s.delivery_status,
  s.created_at,
  s.updated_at
FROM shipments s
JOIN customers c ON c.customer_id = s.customer_id
JOIN routes r ON r.route_id = s.route_id
LEFT JOIN drivers d ON d.driver_id = s.driver_id
LEFT JOIN warehouses w ON w.warehouse_id = s.warehouse_id
"""

SORT_COLUMNS = {
    "shipment_code": "s.shipment_code",
    "order_date": "s.order_date",
    "expected_delivery_date": "s.expected_delivery_date",
    "delivery_status": "s.delivery_status",
    "transportation_cost": "s.transportation_cost",
    "created_at": "s.created_at",
}


class ShipmentValidationError(ValueError):
    pass


class ShipmentImportError(ValueError):
    def __init__(self, row_number, message, status_code=400):
        super().__init__(message)
        self.row_number = row_number
        self.status_code = status_code


def _serialize_shipment(record):
    if record is None:
        return None

    serialized = {}
    for key, value in record.items():
        if isinstance(value, (date, datetime)):
            serialized[key] = value.isoformat()
        elif isinstance(value, Decimal):
            serialized[key] = float(value)
        else:
            serialized[key] = value
    return serialized


def _fetch_shipment(cursor, shipment_id):
    cursor.execute(
        f"{SHIPMENT_SELECT} WHERE s.shipment_id = %s LIMIT 1",
        (shipment_id,),
    )
    return _serialize_shipment(cursor.fetchone())


def _find_or_create_customer(cursor, customer_name):
    cursor.execute(
        """
        SELECT customer_id
        FROM customers
        WHERE LOWER(TRIM(full_name)) = LOWER(%s)
        ORDER BY customer_id
        LIMIT 1
        """,
        (customer_name,),
    )
    record = cursor.fetchone()
    if record:
        return record["customer_id"]

    cursor.execute(
        "INSERT INTO customers (full_name) VALUES (%s)",
        (customer_name,),
    )
    return cursor.lastrowid


def _find_or_create_route(cursor, shipment):
    cursor.execute(
        """
        SELECT route_id
        FROM routes
        WHERE LOWER(origin) = LOWER(%s)
          AND LOWER(destination) = LOWER(%s)
        ORDER BY route_id
        LIMIT 1
        """,
        (shipment["origin"], shipment["destination"]),
    )
    record = cursor.fetchone()
    if record:
        return record["route_id"]

    route_code = f"SR-{uuid.uuid4().hex[:20].upper()}"
    route_name = f'{shipment["origin"]} to {shipment["destination"]}'[:160]
    cursor.execute(
        """
        INSERT INTO routes (
          route_code, route_name, origin, destination, distance_km
        )
        VALUES (%s, %s, %s, %s, %s)
        """,
        (
            route_code,
            route_name,
            shipment["origin"],
            shipment["destination"],
            shipment["distance_km"],
        ),
    )
    return cursor.lastrowid


def _validate_references(cursor, shipment):
    references = (
        ("driver_id", "drivers", "driver_id", "Driver ID"),
        ("warehouse_id", "warehouses", "warehouse_id", "Warehouse ID"),
    )
    for field, table, column, label in references:
        value = shipment[field]
        if value is None:
            continue
        cursor.execute(
            f"SELECT {column} FROM {table} WHERE {column} = %s LIMIT 1",
            (value,),
        )
        if cursor.fetchone() is None:
            raise ShipmentValidationError(f"{label} {value} does not exist.")


def _insert_shipment(cursor, shipment):
    _validate_references(cursor, shipment)
    customer_id = _find_or_create_customer(cursor, shipment["customer_name"])
    route_id = _find_or_create_route(cursor, shipment)
    cursor.execute(
        """
        INSERT INTO shipments (
          shipment_code, customer_id, route_id, driver_id, warehouse_id,
          order_date, dispatch_date, expected_delivery_date, actual_delivery_date,
          distance_km, traffic_condition, weather_condition,
          warehouse_processing_hours, transportation_cost, delivery_status
        )
        VALUES (
          %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
          %s, %s, %s, %s, %s
        )
        """,
        (
            shipment["shipment_code"],
            customer_id,
            route_id,
            shipment["driver_id"],
            shipment["warehouse_id"],
            shipment["order_date"],
            shipment["dispatch_date"],
            shipment["expected_delivery_date"],
            shipment["actual_delivery_date"],
            shipment["distance_km"],
            shipment["traffic_condition"],
            shipment["weather_condition"],
            shipment["warehouse_processing_hours"],
            shipment["transportation_cost"],
            shipment["delivery_status"],
        ),
    )
    shipment_id = cursor.lastrowid
    if shipment.get("customer_rating") is not None:
        cursor.execute(
            """
            INSERT INTO customer_feedback (customer_id, shipment_id, rating)
            VALUES (%s, %s, %s)
            """,
            (customer_id, shipment_id, shipment["customer_rating"]),
        )
    return shipment_id


def _transactional_shipment_write(shipment, shipment_id=None):
    connection = get_db_connection()
    cursor = None
    try:
        cursor = connection.cursor(dictionary=True)
        previous_status = None
        if shipment_id is None:
            shipment_id = _insert_shipment(cursor, shipment)
        else:
            cursor.execute(
                """
                SELECT shipment_id, delivery_status
                FROM shipments
                WHERE shipment_id = %s
                LIMIT 1
                """,
                (shipment_id,),
            )
            existing_shipment = cursor.fetchone()
            if existing_shipment is None:
                connection.rollback()
                return None
            previous_status = existing_shipment["delivery_status"]

            _validate_references(cursor, shipment)
            customer_id = _find_or_create_customer(cursor, shipment["customer_name"])
            route_id = _find_or_create_route(cursor, shipment)
            cursor.execute(
                """
                UPDATE shipments
                SET shipment_code = %s,
                    customer_id = %s,
                    route_id = %s,
                    driver_id = %s,
                    warehouse_id = %s,
                    order_date = %s,
                    dispatch_date = %s,
                    expected_delivery_date = %s,
                    actual_delivery_date = %s,
                    distance_km = %s,
                    traffic_condition = %s,
                    weather_condition = %s,
                    warehouse_processing_hours = %s,
                    transportation_cost = %s,
                    delivery_status = %s
                WHERE shipment_id = %s
                """,
                (
                    shipment["shipment_code"],
                    customer_id,
                    route_id,
                    shipment["driver_id"],
                    shipment["warehouse_id"],
                    shipment["order_date"],
                    shipment["dispatch_date"],
                    shipment["expected_delivery_date"],
                    shipment["actual_delivery_date"],
                    shipment["distance_km"],
                    shipment["traffic_condition"],
                    shipment["weather_condition"],
                    shipment["warehouse_processing_hours"],
                    shipment["transportation_cost"],
                    shipment["delivery_status"],
                    shipment_id,
                ),
            )

        record = _fetch_shipment(cursor, shipment_id)
        if (
            previous_status is not None
            and previous_status != shipment["delivery_status"]
        ):
            create_status_update_notifications(
                cursor,
                shipment_id,
                shipment["shipment_code"],
                previous_status,
                shipment["delivery_status"],
            )
        connection.commit()
        return record
    except Exception:
        connection.rollback()
        raise
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


def create_shipment(shipment):
    return _transactional_shipment_write(shipment)


def update_shipment(shipment_id, shipment):
    return _transactional_shipment_write(shipment, shipment_id)


def delete_shipment(shipment_id):
    connection = get_db_connection()
    cursor = None
    try:
        cursor = connection.cursor()
        cursor.execute(
            "DELETE FROM shipments WHERE shipment_id = %s",
            (shipment_id,),
        )
        deleted = cursor.rowcount > 0
        connection.commit()
        return deleted
    except Exception:
        connection.rollback()
        raise
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


def get_shipment(shipment_id):
    connection = get_db_connection()
    cursor = None
    try:
        cursor = connection.cursor(dictionary=True)
        return _fetch_shipment(cursor, shipment_id)
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


def list_shipments(filters):
    conditions = ["1 = 1"]
    params = []

    if filters["search"]:
        search = filters["search"]
        conditions.append(
            "(INSTR(LOWER(s.shipment_code), LOWER(%s)) > 0 OR s.shipment_id = %s)"
        )
        params.extend((search, int(search) if search.isdigit() else -1))
    for field, column in (
        ("status", "s.delivery_status"),
        ("origin", "r.origin"),
        ("destination", "r.destination"),
    ):
        if filters[field]:
            conditions.append(f"{column} = %s")
            params.append(filters[field])
    if filters["start_date"]:
        conditions.append("s.order_date >= %s")
        params.append(filters["start_date"])
    if filters["end_date"]:
        conditions.append("s.order_date <= %s")
        params.append(filters["end_date"])

    where = " AND ".join(conditions)
    connection = get_db_connection()
    cursor = None
    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            f"""
            SELECT COUNT(*) AS total
            FROM shipments s
            JOIN routes r ON r.route_id = s.route_id
            WHERE {where}
            """,
            tuple(params),
        )
        total = int(cursor.fetchone()["total"] or 0)
        total_pages = max(1, (total + filters["page_size"] - 1) // filters["page_size"])
        page = min(filters["page"], total_pages)
        offset = (page - 1) * filters["page_size"]
        sort_column = SORT_COLUMNS[filters["sort_by"]]

        cursor.execute(
            f"""
            {SHIPMENT_SELECT}
            WHERE {where}
            ORDER BY {sort_column} {filters["sort_order"]}, s.shipment_id DESC
            LIMIT %s OFFSET %s
            """,
            tuple(params + [filters["page_size"], offset]),
        )
        shipments = [_serialize_shipment(row) for row in cursor.fetchall()]
        return {
            "items": shipments,
            "pagination": {
                "page": page,
                "page_size": filters["page_size"],
                "total": total,
                "total_pages": total_pages,
            },
        }
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


def get_shipment_options():
    connection = get_db_connection()
    cursor = None
    try:
        cursor = connection.cursor(dictionary=True)
        drivers = _fetch_options(
            cursor,
            """
            SELECT driver_id AS id, driver_code AS code, full_name AS name
            FROM drivers
            WHERE employment_status = 'active'
            ORDER BY full_name
            """,
        )
        warehouses = _fetch_options(
            cursor,
            """
            SELECT warehouse_id AS id, warehouse_code AS code, warehouse_name AS name
            FROM warehouses
            WHERE is_active = TRUE
            ORDER BY warehouse_name
            """,
        )
        locations = _fetch_options(
            cursor,
            """
            SELECT location
            FROM (
              SELECT origin AS location FROM routes
              UNION
              SELECT destination AS location FROM routes
            ) route_locations
            ORDER BY location
            """,
        )
        return {
            "drivers": drivers,
            "warehouses": warehouses,
            "locations": [row["location"] for row in locations],
        }
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


def _fetch_options(cursor, query):
    cursor.execute(query)
    return cursor.fetchall()


def import_shipments(shipments):
    connection = get_db_connection()
    cursor = None
    try:
        cursor = connection.cursor(dictionary=True)
        for row_number, shipment in shipments:
            try:
                _insert_shipment(cursor, shipment)
            except ShipmentValidationError as error:
                raise ShipmentImportError(row_number, str(error)) from error
            except mysql.connector.IntegrityError as error:
                if error.errno == 1062:
                    message = "Shipment ID already exists."
                    status_code = 409
                else:
                    message = "A referenced driver or warehouse ID does not exist."
                    status_code = 400
                raise ShipmentImportError(row_number, message, status_code) from error
        connection.commit()
        return len(shipments)
    except Exception:
        connection.rollback()
        raise
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()
