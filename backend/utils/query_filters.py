from datetime import date

from flask import request


def parse_date_location_filters():
    filters = {}
    for key in ("start_date", "end_date"):
        value = request.args.get(key, "").strip()
        if not value:
            filters[key] = None
            continue
        try:
            parsed = date.fromisoformat(value)
        except ValueError:
            return None, f"{key.replace('_', ' ').title()} must be a valid date."
        if parsed.isoformat() != value:
            return None, f"{key.replace('_', ' ').title()} must use YYYY-MM-DD format."
        filters[key] = value

    if (
        filters["start_date"]
        and filters["end_date"]
        and filters["start_date"] > filters["end_date"]
    ):
        return None, "Start date must be on or before end date."

    location = request.args.get("location", "").strip()
    if len(location) > 100:
        return None, "Location must contain no more than 100 characters."
    filters["location"] = location or None
    return filters, None
