from datetime import date

from services.shipments import get_shipment


def _date_value(value):
    if isinstance(value, date):
        return value
    return date.fromisoformat(value) if value else None


def build_simulated_tracking(shipment, today=None):
    today = today or date.today()
    status = shipment["delivery_status"]
    order_date = _date_value(shipment["order_date"])
    dispatch_date = _date_value(shipment["dispatch_date"])
    expected_date = _date_value(shipment["expected_delivery_date"])
    actual_date = _date_value(shipment["actual_delivery_date"])
    origin = shipment["origin"]
    destination = shipment["destination"]

    if status == "delivered":
        progress = 100
        current_location = destination
        current_stage = "Delivered"
    elif status == "cancelled":
        progress = 0
        current_location = "Tracking ended"
        current_stage = "Cancelled"
    elif status == "pending":
        progress = 0
        current_location = f"Awaiting dispatch from {origin}"
        current_stage = "Awaiting dispatch"
    else:
        start_date = dispatch_date or order_date
        delivery_window = max((expected_date - start_date).days, 1)
        elapsed_days = max((today - start_date).days, 0)
        progress = min(95, max(5, round(100 * elapsed_days / delivery_window)))
        current_location = f"En route to {destination}"
        current_stage = "Delayed in transit" if status == "delayed" else "In transit"

    dispatched = bool(
        dispatch_date or status in {"in_transit", "delayed", "delivered"}
    )
    delivered = status == "delivered"
    milestones = [
        {
            "label": "Order placed",
            "date": order_date.isoformat() if order_date else None,
            "state": "completed",
        },
        {
            "label": "Dispatched",
            "date": dispatch_date.isoformat() if dispatch_date else None,
            "state": "completed" if dispatched else (
                "cancelled" if status == "cancelled" else "upcoming"
            ),
        },
        {
            "label": "In transit",
            "date": None,
            "state": "completed" if delivered else (
                "current" if status in {"in_transit", "delayed"}
                else "cancelled" if status == "cancelled"
                else "upcoming"
            ),
        },
        {
            "label": "Delivered",
            "date": actual_date.isoformat() if actual_date else None,
            "state": "completed" if delivered else (
                "cancelled" if status == "cancelled" else "upcoming"
            ),
        },
    ]

    return {
        "shipment_id": shipment["shipment_id"],
        "shipment_code": shipment["shipment_code"],
        "delivery_status": status,
        "current_stage": current_stage,
        "current_location": current_location,
        "progress_percent": progress,
        "origin": origin,
        "destination": destination,
        "expected_delivery_date": expected_date.isoformat() if expected_date else None,
        "actual_delivery_date": actual_date.isoformat() if actual_date else None,
        "simulation_note": (
            "Progress is estimated from shipment dates and status. "
            "This is simulated tracking, not live GPS."
        ),
        "milestones": milestones,
    }


def get_simulated_tracking(shipment_id):
    shipment = get_shipment(shipment_id)
    if shipment is None:
        return None
    return build_simulated_tracking(shipment)
