from decimal import Decimal

from services.database import get_db_connection


DELAYED = """
(
  s.delivery_status = 'delayed'
  OR (
    s.delivery_status = 'delivered'
    AND s.actual_delivery_date > s.expected_delivery_date
  )
)
"""

DELIVERED_WITH_ACTUAL = """
(
  s.delivery_status = 'delivered'
  AND s.actual_delivery_date IS NOT NULL
)
"""

ON_TIME = """
(
  s.delivery_status = 'delivered'
  AND s.actual_delivery_date IS NOT NULL
  AND s.actual_delivery_date <= s.expected_delivery_date
)
"""


def _where_clause(filters):
    conditions = ["1 = 1"]
    params = []
    if filters["start_date"]:
        conditions.append("s.order_date >= %s")
        params.append(filters["start_date"])
    if filters["end_date"]:
        conditions.append("s.order_date <= %s")
        params.append(filters["end_date"])
    if filters["location"]:
        conditions.append("(r.origin = %s OR r.destination = %s)")
        params.extend((filters["location"], filters["location"]))
    return " AND ".join(conditions), tuple(params)


def _serialize_records(records):
    for record in records:
        for key, value in record.items():
            if isinstance(value, Decimal):
                record[key] = round(float(value), 2)
    return records


def _fetch(query, params):
    connection = get_db_connection()
    cursor = None
    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute(query, params)
        return _serialize_records(cursor.fetchall())
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


def get_route_analytics(filters):
    where, params = _where_clause(filters)
    return _fetch(
        f"""
        SELECT
          r.route_id,
          r.route_code,
          r.route_name,
          r.origin,
          r.destination,
          COUNT(*) AS shipment_count,
          SUM(CASE WHEN {DELAYED} THEN 1 ELSE 0 END) AS delayed_shipments,
          SUM(CASE WHEN s.delivery_status = 'delivered' THEN 1 ELSE 0 END)
            AS delivered_shipments,
          SUM(CASE WHEN {DELIVERED_WITH_ACTUAL} THEN 1 ELSE 0 END)
            AS completed_shipments,
          100.0 * SUM(CASE WHEN {ON_TIME} THEN 1 ELSE 0 END)
            / NULLIF(SUM(CASE WHEN {DELIVERED_WITH_ACTUAL} THEN 1 ELSE 0 END), 0)
            AS on_time_delivery_rate,
          AVG(CASE WHEN {DELIVERED_WITH_ACTUAL} THEN DATEDIFF(
            s.actual_delivery_date,
            COALESCE(s.dispatch_date, s.order_date)
          ) END) AS average_delivery_time_days,
          AVG(s.distance_km) AS average_distance_km,
          AVG(s.transportation_cost) AS average_delivery_cost
        FROM shipments s
        JOIN routes r ON r.route_id = s.route_id
        WHERE {where}
        GROUP BY r.route_id, r.route_code, r.route_name, r.origin, r.destination
        ORDER BY delayed_shipments DESC, shipment_count DESC, r.route_name
        LIMIT 100
        """,
        params,
    )


def get_location_analytics(filters):
    where, params = _where_clause(filters)
    return _fetch(
        f"""
        SELECT
          location,
          COUNT(*) AS shipment_count,
          SUM(CASE
            WHEN delivery_status = 'delayed'
              OR (
                delivery_status = 'delivered'
                AND actual_delivery_date > expected_delivery_date
              )
            THEN 1 ELSE 0
          END) AS delayed_shipments,
          SUM(CASE
            WHEN delivery_status = 'delivered'
              AND actual_delivery_date IS NOT NULL
              AND actual_delivery_date <= expected_delivery_date
            THEN 1 ELSE 0
          END) AS on_time_shipments,
          100.0 * SUM(CASE
            WHEN delivery_status = 'delivered'
              AND actual_delivery_date IS NOT NULL
              AND actual_delivery_date <= expected_delivery_date
            THEN 1 ELSE 0
          END) / NULLIF(SUM(CASE
            WHEN delivery_status = 'delivered'
              AND actual_delivery_date IS NOT NULL
            THEN 1 ELSE 0
          END), 0) AS on_time_delivery_rate,
          AVG(CASE
            WHEN delivery_status = 'delivered'
              AND actual_delivery_date IS NOT NULL
            THEN DATEDIFF(
              actual_delivery_date,
              COALESCE(dispatch_date, order_date)
            )
          END) AS average_delivery_time_days,
          AVG(transportation_cost) AS average_delivery_cost
        FROM (
          SELECT
            s.shipment_id,
            r.origin AS location,
            s.delivery_status,
            s.actual_delivery_date,
            s.expected_delivery_date,
            s.dispatch_date,
            s.order_date,
            s.transportation_cost
          FROM shipments s
          JOIN routes r ON r.route_id = s.route_id
          WHERE {where}
          UNION
          SELECT
            s.shipment_id,
            r.destination AS location,
            s.delivery_status,
            s.actual_delivery_date,
            s.expected_delivery_date,
            s.dispatch_date,
            s.order_date,
            s.transportation_cost
          FROM shipments s
          JOIN routes r ON r.route_id = s.route_id
          WHERE {where}
        ) location_shipments
        GROUP BY location
        ORDER BY delayed_shipments DESC, shipment_count DESC, location
        LIMIT 100
        """,
        params + params,
    )


def get_driver_analytics(filters):
    where, params = _where_clause(filters)
    return _fetch(
        f"""
        SELECT
          d.driver_id,
          d.driver_code,
          d.full_name AS driver_name,
          d.employment_status,
          COUNT(*) AS shipment_count,
          SUM(CASE WHEN s.delivery_status = 'delivered' THEN 1 ELSE 0 END)
            AS delivered_shipments,
          SUM(CASE WHEN {DELAYED} THEN 1 ELSE 0 END) AS delayed_shipments,
          100.0 * SUM(CASE WHEN {ON_TIME} THEN 1 ELSE 0 END)
            / NULLIF(SUM(CASE WHEN {DELIVERED_WITH_ACTUAL} THEN 1 ELSE 0 END), 0)
            AS on_time_delivery_rate,
          AVG(CASE WHEN {DELIVERED_WITH_ACTUAL} THEN DATEDIFF(
            s.actual_delivery_date,
            COALESCE(s.dispatch_date, s.order_date)
          ) END) AS average_delivery_time_days,
          AVG(s.transportation_cost) AS average_delivery_cost
        FROM shipments s
        JOIN routes r ON r.route_id = s.route_id
        JOIN drivers d ON d.driver_id = s.driver_id
        WHERE {where}
        GROUP BY d.driver_id, d.driver_code, d.full_name, d.employment_status
        ORDER BY on_time_delivery_rate DESC, shipment_count DESC, d.full_name
        LIMIT 100
        """,
        params,
    )


def get_warehouse_analytics(filters):
    where, params = _where_clause(filters)
    return _fetch(
        f"""
        SELECT
          w.warehouse_id,
          w.warehouse_code,
          w.warehouse_name,
          w.city,
          w.is_active,
          COUNT(*) AS shipment_count,
          SUM(CASE WHEN s.delivery_status = 'delivered' THEN 1 ELSE 0 END)
            AS delivered_shipments,
          SUM(CASE WHEN {DELAYED} THEN 1 ELSE 0 END) AS delayed_shipments,
          100.0 * SUM(CASE WHEN {ON_TIME} THEN 1 ELSE 0 END)
            / NULLIF(SUM(CASE WHEN {DELIVERED_WITH_ACTUAL} THEN 1 ELSE 0 END), 0)
            AS on_time_delivery_rate,
          AVG(CASE WHEN {DELIVERED_WITH_ACTUAL} THEN DATEDIFF(
            s.actual_delivery_date,
            COALESCE(s.dispatch_date, s.order_date)
          ) END) AS average_delivery_time_days,
          COUNT(s.warehouse_processing_hours) AS processing_sample_count,
          AVG(s.warehouse_processing_hours) AS average_processing_hours,
          AVG(s.transportation_cost) AS average_delivery_cost
        FROM shipments s
        JOIN routes r ON r.route_id = s.route_id
        JOIN warehouses w ON w.warehouse_id = s.warehouse_id
        WHERE {where}
        GROUP BY
          w.warehouse_id, w.warehouse_code, w.warehouse_name, w.city, w.is_active
        ORDER BY on_time_delivery_rate DESC, shipment_count DESC, w.warehouse_name
        LIMIT 100
        """,
        params,
    )
