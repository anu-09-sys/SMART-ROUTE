from services.database import get_db_connection


SHIPMENT_JOINS = """
FROM shipments s
LEFT JOIN routes r ON r.route_id = s.route_id
"""

DELAY_CONDITION = """
(
  s.delivery_status = 'delayed'
  OR (
    s.delivery_status = 'delivered'
    AND s.actual_delivery_date > s.expected_delivery_date
  )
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


def _fetch_all(cursor, query, params):
    cursor.execute(query, params)
    return cursor.fetchall()


def _fetch_one(cursor, query, params):
    cursor.execute(query, params)
    return cursor.fetchone()


def _number(value, digits=1):
    return round(float(value), digits) if value is not None else None


def get_dashboard_summary(filters):
    where, params = _where_clause(filters)
    connection = get_db_connection()
    cursor = None
    try:
        cursor = connection.cursor(dictionary=True)
        row = _fetch_one(
            cursor,
            f"""
            SELECT
              COUNT(*) AS total_shipments,
              SUM(CASE WHEN s.delivery_status = 'delivered' THEN 1 ELSE 0 END)
                AS delivered_shipments,
              SUM(CASE WHEN s.delivery_status = 'delayed' THEN 1 ELSE 0 END)
                AS delayed_shipments,
              SUM(CASE WHEN s.delivery_status = 'in_transit' THEN 1 ELSE 0 END)
                AS in_transit_shipments,
              SUM(CASE
                WHEN s.delivery_status IN ('pending', 'in_transit')
                  AND s.expected_delivery_date < CURRENT_DATE()
                THEN 1 ELSE 0
              END) AS high_risk_shipments,
              100.0 * SUM(CASE
                WHEN s.delivery_status = 'delivered'
                  AND s.actual_delivery_date IS NOT NULL
                  AND s.actual_delivery_date <= s.expected_delivery_date
                THEN 1 ELSE 0
              END) / NULLIF(SUM(CASE
                WHEN s.delivery_status = 'delivered'
                  AND s.actual_delivery_date IS NOT NULL
                THEN 1 ELSE 0
              END), 0) AS on_time_delivery_rate,
              AVG(CASE
                WHEN s.delivery_status = 'delivered'
                  AND s.actual_delivery_date IS NOT NULL
                THEN DATEDIFF(
                  s.actual_delivery_date,
                  COALESCE(s.dispatch_date, s.order_date)
                )
              END) AS average_delivery_time_days,
              AVG(s.transportation_cost) AS average_delivery_cost
            {SHIPMENT_JOINS}
            WHERE {where}
            """,
            params,
        )

        return {
            "total_shipments": int(row["total_shipments"] or 0),
            "delivered_shipments": int(row["delivered_shipments"] or 0),
            "delayed_shipments": int(row["delayed_shipments"] or 0),
            "in_transit_shipments": int(row["in_transit_shipments"] or 0),
            "high_risk_shipments": int(row["high_risk_shipments"] or 0),
            "on_time_delivery_rate": _number(row["on_time_delivery_rate"]),
            "average_delivery_time_days": _number(row["average_delivery_time_days"]),
            "average_delivery_cost": _number(row["average_delivery_cost"], 2),
        }
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


def get_dashboard_performance(filters):
    where, params = _where_clause(filters)
    connection = get_db_connection()
    cursor = None
    try:
        cursor = connection.cursor(dictionary=True)
        monthly = _fetch_all(
            cursor,
            f"""
            SELECT
              CONCAT(
                YEAR(s.order_date), '-',
                LPAD(MONTH(s.order_date), 2, '0')
              ) AS month_key,
              CONCAT(LEFT(MONTHNAME(s.order_date), 3), ' ', YEAR(s.order_date))
                AS month,
              COUNT(*) AS shipment_count,
              SUM(CASE
                WHEN s.delivery_status = 'delivered'
                  AND s.actual_delivery_date IS NOT NULL
                THEN 1 ELSE 0
              END) AS completed_shipments,
              SUM(CASE
                WHEN s.delivery_status = 'delivered'
                  AND s.actual_delivery_date IS NOT NULL
                  AND s.actual_delivery_date <= s.expected_delivery_date
                THEN 1 ELSE 0
              END) AS on_time_shipments,
              SUM(CASE
                WHEN s.delivery_status = 'delivered'
                  AND s.actual_delivery_date > s.expected_delivery_date
                THEN 1 ELSE 0
              END) AS late_shipments
            {SHIPMENT_JOINS}
            WHERE {where}
            GROUP BY month_key, month
            ORDER BY month_key DESC
            LIMIT 12
            """,
            params,
        )
        monthly.reverse()

        status_rows = _fetch_all(
            cursor,
            f"""
            SELECT s.delivery_status AS status, COUNT(*) AS shipment_count
            {SHIPMENT_JOINS}
            WHERE {where}
            GROUP BY s.delivery_status
            ORDER BY shipment_count DESC
            """,
            params,
        )

        routes = _fetch_all(
            cursor,
            f"""
            SELECT
              CONCAT(r.origin, ' to ', r.destination) AS route,
              COUNT(*) AS shipment_count,
              100.0 * SUM(CASE
                WHEN s.delivery_status = 'delivered'
                  AND s.actual_delivery_date IS NOT NULL
                  AND s.actual_delivery_date <= s.expected_delivery_date
                THEN 1 ELSE 0
              END) / NULLIF(SUM(CASE
                WHEN s.delivery_status = 'delivered'
                  AND s.actual_delivery_date IS NOT NULL
                THEN 1 ELSE 0
              END), 0) AS on_time_rate
            {SHIPMENT_JOINS}
            WHERE {where}
            GROUP BY r.route_id, r.origin, r.destination
            ORDER BY shipment_count DESC
            LIMIT 8
            """,
            params,
        )

        costs = _fetch_all(
            cursor,
            f"""
            SELECT
              CONCAT(
                YEAR(s.order_date), '-',
                LPAD(MONTH(s.order_date), 2, '0')
              ) AS month_key,
              CONCAT(LEFT(MONTHNAME(s.order_date), 3), ' ', YEAR(s.order_date))
                AS month,
              SUM(s.transportation_cost) AS total_cost
            {SHIPMENT_JOINS}
            WHERE {where}
            GROUP BY month_key, month
            ORDER BY month_key DESC
            LIMIT 12
            """,
            params,
        )
        costs.reverse()

        drivers = _fetch_all(
            cursor,
            f"""
            SELECT
              d.full_name AS driver,
              COUNT(*) AS shipment_count,
              100.0 * SUM(CASE
                WHEN s.delivery_status = 'delivered'
                  AND s.actual_delivery_date IS NOT NULL
                  AND s.actual_delivery_date <= s.expected_delivery_date
                THEN 1 ELSE 0
              END) / NULLIF(SUM(CASE
                WHEN s.delivery_status = 'delivered'
                  AND s.actual_delivery_date IS NOT NULL
                THEN 1 ELSE 0
              END), 0) AS on_time_rate
            {SHIPMENT_JOINS}
            LEFT JOIN drivers d ON d.driver_id = s.driver_id
            WHERE {where} AND s.driver_id IS NOT NULL
            GROUP BY d.driver_id, d.full_name
            ORDER BY shipment_count DESC
            LIMIT 8
            """,
            params,
        )

        warehouses = _fetch_all(
            cursor,
            f"""
            SELECT
              w.warehouse_name AS warehouse,
              COUNT(*) AS shipment_count,
              100.0 * SUM(CASE
                WHEN s.delivery_status = 'delivered'
                  AND s.actual_delivery_date IS NOT NULL
                  AND s.actual_delivery_date <= s.expected_delivery_date
                THEN 1 ELSE 0
              END) / NULLIF(SUM(CASE
                WHEN s.delivery_status = 'delivered'
                  AND s.actual_delivery_date IS NOT NULL
                THEN 1 ELSE 0
              END), 0) AS on_time_rate
            {SHIPMENT_JOINS}
            LEFT JOIN warehouses w ON w.warehouse_id = s.warehouse_id
            WHERE {where} AND s.warehouse_id IS NOT NULL
            GROUP BY w.warehouse_id, w.warehouse_name
            ORDER BY shipment_count DESC
            LIMIT 8
            """,
            params,
        )

        locations = _fetch_all(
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
            (),
        )

        for row in monthly:
            for key in ("shipment_count", "completed_shipments", "on_time_shipments", "late_shipments"):
                row[key] = int(row[key] or 0)
        for row in status_rows:
            row["status"] = row["status"].replace("_", " ").title()
            row["shipment_count"] = int(row["shipment_count"] or 0)
        for rows in (routes, drivers, warehouses):
            for row in rows:
                row["shipment_count"] = int(row["shipment_count"] or 0)
                row["on_time_rate"] = _number(row["on_time_rate"])
        for row in costs:
            row["total_cost"] = _number(row["total_cost"], 2)

        return {
            "monthly_performance": monthly,
            "status_distribution": [
                {"status": row["status"], "shipment_count": row["shipment_count"]}
                for row in status_rows
            ],
            "route_performance": routes,
            "cost_analysis": costs,
            "driver_performance": drivers,
            "warehouse_performance": warehouses,
            "locations": [row["location"] for row in locations],
        }
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


def get_dashboard_delays(filters):
    where, params = _where_clause(filters)
    connection = get_db_connection()
    cursor = None
    try:
        cursor = connection.cursor(dictionary=True)
        locations = _fetch_all(
            cursor,
            f"""
            SELECT
              COALESCE(r.destination, 'Unknown') AS location,
              COUNT(*) AS delayed_shipments
            {SHIPMENT_JOINS}
            WHERE {where} AND {DELAY_CONDITION}
            GROUP BY r.destination
            ORDER BY delayed_shipments DESC
            LIMIT 10
            """,
            params,
        )

        reasons = _fetch_all(
            cursor,
            f"""
            SELECT
              'Traffic' AS factor,
              s.traffic_condition AS condition_name,
              COUNT(*) AS shipment_count
            {SHIPMENT_JOINS}
            WHERE {where} AND {DELAY_CONDITION}
            GROUP BY s.traffic_condition
            UNION ALL
            SELECT
              'Weather' AS factor,
              s.weather_condition AS condition_name,
              COUNT(*) AS shipment_count
            {SHIPMENT_JOINS}
            WHERE {where} AND {DELAY_CONDITION}
            GROUP BY s.weather_condition
            ORDER BY shipment_count DESC
            """,
            params + params,
        )

        for row in locations:
            row["delayed_shipments"] = int(row["delayed_shipments"] or 0)
        for row in reasons:
            row["factor"] = row["factor"].title()
            row["condition_name"] = (
                row["condition_name"] or "unknown"
            ).replace("_", " ").title()
            row["shipment_count"] = int(row["shipment_count"] or 0)

        return {
            "location_delays": locations,
            "delay_context": [
                {
                    "label": f'{row["factor"]}: {row["condition_name"]}',
                    "shipment_count": row["shipment_count"],
                }
                for row in reasons
            ],
        }
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()
