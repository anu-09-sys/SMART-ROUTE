from datetime import date, timedelta

from services.analytics import (
    DELAYED,
    DELIVERED_WITH_ACTUAL,
    ON_TIME,
    get_route_analytics,
    get_warehouse_analytics,
)
from services.database import get_db_connection


MIN_LOCATION_PERIOD_SHIPMENTS = 3
MIN_ROUTE_COMPLETED_DELIVERIES = 3
MIN_WAREHOUSE_PROCESSING_SAMPLES = 3
MIN_LOCATION_DELAY_INCREASE_POINTS = 5
MIN_ROUTE_ON_TIME_GAP_POINTS = 10
WAREHOUSE_PROCESSING_GAP_RATIO = 1.25
COST_ON_TIME_TOLERANCE_POINTS = 5


def _number(value):
    return float(value) if value is not None else None


def _where_clause(start_date, end_date, location):
    conditions = ["s.order_date >= %s", "s.order_date <= %s"]
    params = [start_date, end_date]
    if location:
        conditions.append("(r.origin = %s OR r.destination = %s)")
        params.extend((location, location))
    return " AND ".join(conditions), tuple(params)


def _latest_order_date(cursor, filters):
    conditions = ["1 = 1"]
    params = []
    if filters["start_date"]:
        conditions.append("s.order_date >= %s")
        params.append(date.fromisoformat(filters["start_date"]))
    if filters["end_date"]:
        conditions.append("s.order_date <= %s")
        params.append(date.fromisoformat(filters["end_date"]))
    if filters["location"]:
        conditions.append("(r.origin = %s OR r.destination = %s)")
        params.extend((filters["location"], filters["location"]))
    cursor.execute(
        f"""
        SELECT MAX(s.order_date) AS latest_order_date
        FROM shipments s
        JOIN routes r ON r.route_id = s.route_id
        WHERE {" AND ".join(conditions)}
        """,
        tuple(params),
    )
    row = cursor.fetchone()
    return row["latest_order_date"]


def _date_windows(filters, latest_order_date):
    requested_start = (
        date.fromisoformat(filters["start_date"])
        if filters["start_date"]
        else None
    )
    requested_end = (
        date.fromisoformat(filters["end_date"])
        if filters["end_date"]
        else None
    )
    if requested_start and requested_end:
        current_start, current_end = requested_start, requested_end
    elif requested_start:
        current_start, current_end = requested_start, latest_order_date
    elif requested_end:
        current_end = requested_end
        current_start = current_end - timedelta(days=29)
    else:
        current_end = latest_order_date
        current_start = current_end - timedelta(days=29)

    period_days = max((current_end - current_start).days + 1, 1)
    previous_end = current_start - timedelta(days=1)
    previous_start = previous_end - timedelta(days=period_days - 1)
    return {
        "current": (current_start, current_end),
        "previous": (previous_start, previous_end),
    }


def _period_summary(cursor, start_date, end_date, location):
    where, params = _where_clause(start_date, end_date, location)
    cursor.execute(
        f"""
        SELECT
          COUNT(*) AS shipment_count,
          SUM(CASE WHEN {DELAYED} THEN 1 ELSE 0 END) AS delayed_shipments,
          SUM(CASE WHEN {DELIVERED_WITH_ACTUAL} THEN 1 ELSE 0 END)
            AS completed_shipments,
          100.0 * SUM(CASE WHEN {ON_TIME} THEN 1 ELSE 0 END)
            / NULLIF(SUM(CASE WHEN {DELIVERED_WITH_ACTUAL} THEN 1 ELSE 0 END), 0)
            AS on_time_delivery_rate,
          AVG(s.transportation_cost) AS average_delivery_cost
        FROM shipments s
        JOIN routes r ON r.route_id = s.route_id
        WHERE {where}
        """,
        params,
    )
    row = cursor.fetchone()
    shipment_count = int(row["shipment_count"] or 0)
    delayed_shipments = int(row["delayed_shipments"] or 0)
    return {
        "shipment_count": shipment_count,
        "delayed_shipments": delayed_shipments,
        "delay_rate": (
            100.0 * delayed_shipments / shipment_count
            if shipment_count
            else None
        ),
        "completed_shipments": int(row["completed_shipments"] or 0),
        "on_time_delivery_rate": _number(row["on_time_delivery_rate"]),
        "average_delivery_cost": _number(row["average_delivery_cost"]),
    }


def _location_delay_rows(cursor, start_date, end_date, location):
    where, params = _where_clause(start_date, end_date, location)
    cursor.execute(
        f"""
        SELECT
          location,
          COUNT(*) AS shipment_count,
          SUM(delayed_shipment) AS delayed_shipments
        FROM (
          SELECT
            s.shipment_id,
            r.origin AS location,
            CASE WHEN {DELAYED} THEN 1 ELSE 0 END AS delayed_shipment
          FROM shipments s
          JOIN routes r ON r.route_id = s.route_id
          WHERE {where}
          UNION
          SELECT
            s.shipment_id,
            r.destination AS location,
            CASE WHEN {DELAYED} THEN 1 ELSE 0 END AS delayed_shipment
          FROM shipments s
          JOIN routes r ON r.route_id = s.route_id
          WHERE {where}
        ) location_shipments
        GROUP BY location
        ORDER BY location
        """,
        params + params,
    )
    rows = cursor.fetchall()
    locations = []
    for row in rows:
        count = int(row["shipment_count"] or 0)
        delayed = int(row["delayed_shipments"] or 0)
        locations.append({
            "location": row["location"],
            "shipment_count": count,
            "delayed_shipments": delayed,
            "delay_rate": 100.0 * delayed / count if count else None,
        })
    return locations


def _mapping_by_location(rows):
    return {row["location"]: row for row in rows}


def _route_cost_opportunities(routes):
    corridors = {}
    for route in routes:
        if (
            route["completed_shipments"] < MIN_ROUTE_COMPLETED_DELIVERIES
            or route["average_delivery_cost"] is None
            or route["on_time_delivery_rate"] is None
        ):
            continue
        key = (route["origin"].casefold(), route["destination"].casefold())
        corridors.setdefault(key, []).append(route)

    opportunities = []
    for corridor_routes in corridors.values():
        if len(corridor_routes) < 2:
            continue
        for high_cost_route in corridor_routes:
            lower_cost_alternatives = [
                route
                for route in corridor_routes
                if route["route_id"] != high_cost_route["route_id"]
                and route["average_delivery_cost"]
                < high_cost_route["average_delivery_cost"]
                and route["on_time_delivery_rate"]
                >= high_cost_route["on_time_delivery_rate"]
                - COST_ON_TIME_TOLERANCE_POINTS
            ]
            if not lower_cost_alternatives:
                continue
            alternative = min(
                lower_cost_alternatives,
                key=lambda route: route["average_delivery_cost"],
            )
            unit_difference = (
                high_cost_route["average_delivery_cost"]
                - alternative["average_delivery_cost"]
            )
            opportunities.append({
                "origin": high_cost_route["origin"],
                "destination": high_cost_route["destination"],
                "higher_cost_route": high_cost_route["route_name"],
                "lower_cost_route": alternative["route_name"],
                "higher_average_cost": high_cost_route["average_delivery_cost"],
                "lower_average_cost": alternative["average_delivery_cost"],
                "estimated_cost_gap": round(
                    unit_difference * high_cost_route["shipment_count"],
                    2,
                ),
                "shipment_count": high_cost_route["shipment_count"],
                "higher_on_time_rate": high_cost_route["on_time_delivery_rate"],
                "lower_on_time_rate": alternative["on_time_delivery_rate"],
            })
    return sorted(
        opportunities,
        key=lambda item: item["estimated_cost_gap"],
        reverse=True,
    )


def compose_business_insights(
    current_summary,
    previous_summary,
    current_locations,
    previous_locations,
    routes,
    warehouses,
):
    insights = []
    current_rate = current_summary["on_time_delivery_rate"]
    previous_rate = previous_summary["on_time_delivery_rate"]
    if current_rate is not None and previous_rate is not None:
        change = round(current_rate - previous_rate, 2)
        if change != 0:
            direction = "increased" if change > 0 else "declined"
            severity = "positive" if change > 0 else "high" if change <= -5 else "watch"
            insights.append({
                "type": "on_time_rate_change",
                "severity": severity,
                "title": f"On-time delivery rate {direction}",
                "message": (
                    f"The rate changed from {previous_rate:.1f}% to "
                    f"{current_rate:.1f}% ({change:+.1f} percentage points)."
                ),
                "evidence": {
                    "previous_rate": previous_rate,
                    "current_rate": current_rate,
                    "change_percentage_points": change,
                    "previous_completed_shipments": previous_summary["completed_shipments"],
                    "current_completed_shipments": current_summary["completed_shipments"],
                },
            })

    current_by_location = _mapping_by_location(current_locations)
    previous_by_location = _mapping_by_location(previous_locations)
    location_comparisons = []
    for location in sorted(set(current_by_location) | set(previous_by_location)):
        current = current_by_location.get(location, {})
        previous = previous_by_location.get(location, {})
        current_count = current.get("shipment_count", 0)
        previous_count = previous.get("shipment_count", 0)
        current_delay_rate = current.get("delay_rate")
        previous_delay_rate = previous.get("delay_rate")
        change = (
            round(current_delay_rate - previous_delay_rate, 2)
            if current_delay_rate is not None and previous_delay_rate is not None
            else None
        )
        comparison = {
            "location": location,
            "current_shipments": current_count,
            "previous_shipments": previous_count,
            "current_delay_rate": current_delay_rate,
            "previous_delay_rate": previous_delay_rate,
            "change_percentage_points": change,
        }
        location_comparisons.append(comparison)
        if (
            current_count >= MIN_LOCATION_PERIOD_SHIPMENTS
            and previous_count >= MIN_LOCATION_PERIOD_SHIPMENTS
            and change is not None
            and change >= MIN_LOCATION_DELAY_INCREASE_POINTS
        ):
            insights.append({
                "type": "location_delay_increase",
                "severity": "high" if change >= 15 else "watch",
                "title": f"Rising shipment delays in {location}",
                "message": (
                    f"Delay rate increased from {previous_delay_rate:.1f}% to "
                    f"{current_delay_rate:.1f}% across the compared periods."
                ),
                "evidence": comparison,
            })

    route_comparisons = []
    overall_rate = current_rate
    for route in routes:
        route_rate = route["on_time_delivery_rate"]
        gap = (
            round(overall_rate - route_rate, 2)
            if overall_rate is not None and route_rate is not None
            else None
        )
        comparison = {
            "route_id": route["route_id"],
            "route_name": route["route_name"],
            "origin": route["origin"],
            "destination": route["destination"],
            "shipment_count": route["shipment_count"],
            "completed_shipments": route["completed_shipments"],
            "delayed_shipments": route["delayed_shipments"],
            "on_time_delivery_rate": route_rate,
            "gap_from_overall_percentage_points": gap,
        }
        route_comparisons.append(comparison)
        if (
            route["completed_shipments"] >= MIN_ROUTE_COMPLETED_DELIVERIES
            and gap is not None
            and gap >= MIN_ROUTE_ON_TIME_GAP_POINTS
        ):
            insights.append({
                "type": "underperforming_route",
                "severity": "high" if gap >= 20 else "watch",
                "title": f"Route performance below the current average: {route['route_name']}",
                "message": (
                    f"This route is {gap:.1f} percentage points below the "
                    f"current on-time average ({route_rate:.1f}% vs. {overall_rate:.1f}%)."
                ),
                "evidence": comparison,
            })

    total_warehouse_shipments = sum(
        warehouse["processing_sample_count"]
        for warehouse in warehouses
        if warehouse["processing_sample_count"]
    )
    overall_processing = (
        sum(
            warehouse["average_processing_hours"]
            * warehouse["processing_sample_count"]
            for warehouse in warehouses
            if warehouse["average_processing_hours"] is not None
        )
        / total_warehouse_shipments
        if total_warehouse_shipments
        else None
    )
    warehouse_comparisons = []
    for warehouse in warehouses:
        processing = warehouse["average_processing_hours"]
        gap_ratio = (
            processing / overall_processing
            if processing is not None and overall_processing
            else None
        )
        comparison = {
            "warehouse_id": warehouse["warehouse_id"],
            "warehouse_name": warehouse["warehouse_name"],
            "city": warehouse["city"],
            "shipment_count": warehouse["shipment_count"],
            "processing_sample_count": warehouse["processing_sample_count"],
            "delayed_shipments": warehouse["delayed_shipments"],
            "average_processing_hours": processing,
            "processing_vs_network_ratio": (
                round(gap_ratio, 2) if gap_ratio is not None else None
            ),
        }
        warehouse_comparisons.append(comparison)
        if (
            warehouse["processing_sample_count"] >= MIN_WAREHOUSE_PROCESSING_SAMPLES
            and gap_ratio is not None
            and gap_ratio >= WAREHOUSE_PROCESSING_GAP_RATIO
        ):
            insights.append({
                "type": "warehouse_processing",
                "severity": "watch",
                "title": f"Review processing time at {warehouse['warehouse_name']}",
                "message": (
                    f"Average recorded processing time is {processing:.1f} hours, "
                    f"{(gap_ratio - 1) * 100:.0f}% above the weighted network average."
                ),
                "evidence": comparison,
            })

    cost_opportunities = _route_cost_opportunities(routes)
    for opportunity in cost_opportunities[:3]:
        insights.append({
            "type": "route_cost_comparison",
            "severity": "opportunity",
            "title": (
                f"Lower-cost recorded route for "
                f"{opportunity['origin']} to {opportunity['destination']}"
            ),
            "message": (
                f"{opportunity['lower_cost_route']} has a recorded average cost of "
                f"{opportunity['lower_average_cost']:,.2f} versus "
                f"{opportunity['higher_cost_route']} at "
                f"{opportunity['higher_average_cost']:,.2f}; their on-time rates are "
                f"{opportunity['lower_on_time_rate']:.1f}% and "
                f"{opportunity['higher_on_time_rate']:.1f}%. The historical cost gap "
                f"is {opportunity['estimated_cost_gap']:,.2f} across "
                f"{opportunity['shipment_count']} shipments; this is not a guaranteed saving."
            ),
            "evidence": opportunity,
        })

    return {
        "insights": insights,
        "location_comparisons": location_comparisons,
        "route_comparisons": route_comparisons,
        "warehouse_comparisons": warehouse_comparisons,
        "cost_opportunities": cost_opportunities,
    }


def get_business_intelligence(filters):
    connection = get_db_connection()
    cursor = None
    try:
        cursor = connection.cursor(dictionary=True)
        latest_order_date = _latest_order_date(cursor, filters)
        if latest_order_date is None:
            empty_summary = {
                "shipment_count": 0,
                "delayed_shipments": 0,
                "delay_rate": None,
                "completed_shipments": 0,
                "on_time_delivery_rate": None,
                "average_delivery_cost": None,
            }
            return {
                "periods": {"current": None, "previous": None},
                "current_summary": empty_summary,
                "previous_summary": dict(empty_summary),
                "insights": [],
                "location_comparisons": [],
                "route_comparisons": [],
                "warehouse_comparisons": [],
                "cost_opportunities": [],
                "has_data": False,
            }

        periods = _date_windows(filters, latest_order_date)
        current_start, current_end = periods["current"]
        previous_start, previous_end = periods["previous"]
        current_summary = _period_summary(
            cursor,
            current_start,
            current_end,
            filters["location"],
        )
        previous_summary = _period_summary(
            cursor,
            previous_start,
            previous_end,
            filters["location"],
        )
        current_locations = _location_delay_rows(
            cursor,
            current_start,
            current_end,
            filters["location"],
        )
        previous_locations = _location_delay_rows(
            cursor,
            previous_start,
            previous_end,
            filters["location"],
        )
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()

    comparison_filters = {
        "start_date": current_start.isoformat(),
        "end_date": current_end.isoformat(),
        "location": filters["location"],
    }
    routes = get_route_analytics(comparison_filters)
    warehouses = get_warehouse_analytics(comparison_filters)
    comparisons = compose_business_insights(
        current_summary,
        previous_summary,
        current_locations,
        previous_locations,
        routes,
        warehouses,
    )
    return {
        "periods": {
            "current": {
                "start_date": current_start.isoformat(),
                "end_date": current_end.isoformat(),
            },
            "previous": {
                "start_date": previous_start.isoformat(),
                "end_date": previous_end.isoformat(),
            },
        },
        "current_summary": current_summary,
        "previous_summary": previous_summary,
        **comparisons,
        "has_data": current_summary["shipment_count"] > 0,
    }
