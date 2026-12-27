from services.database import get_db_connection


class FeedbackShipmentNotFoundError(ValueError):
    pass


def _find_shipment(cursor, shipment_code, customer_name):
    cursor.execute(
        """
        SELECT s.shipment_id, c.customer_id
        FROM shipments s
        JOIN customers c ON c.customer_id = s.customer_id
        WHERE s.shipment_code = %s
          AND LOWER(TRIM(c.full_name)) = LOWER(%s)
        LIMIT 1
        """,
        (shipment_code, customer_name),
    )
    return cursor.fetchone()


def submit_customer_feedback(
    shipment_code,
    customer_name,
    rating,
    feedback_text,
    complaint,
):
    connection = get_db_connection()
    cursor = None
    committed = False
    try:
        cursor = connection.cursor(dictionary=True)
        shipment = _find_shipment(cursor, shipment_code, customer_name)
        if shipment is None:
            raise FeedbackShipmentNotFoundError(
                "Shipment and customer name were not found."
            )

        feedback_id = None
        if rating is not None:
            cursor.execute(
                """
                INSERT INTO customer_feedback
                  (customer_id, shipment_id, rating, feedback_text)
                VALUES (%s, %s, %s, %s)
                """,
                (
                    shipment["customer_id"],
                    shipment["shipment_id"],
                    rating,
                    feedback_text or None,
                ),
            )
            feedback_id = cursor.lastrowid
        complaint_id = None
        if complaint:
            cursor.execute(
                """
                INSERT INTO complaints
                  (customer_id, shipment_id, subject, description, priority)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (
                    shipment["customer_id"],
                    shipment["shipment_id"],
                    complaint["subject"],
                    complaint["description"],
                    complaint["priority"],
                ),
            )
            complaint_id = cursor.lastrowid

        connection.commit()
        committed = True
        return {
            "feedback_id": feedback_id,
            "complaint_id": complaint_id,
            "shipment_code": shipment_code,
            "rating": rating,
            "complaint_status": "open" if complaint_id else None,
        }
    finally:
        if not committed:
            connection.rollback()
        if cursor is not None:
            cursor.close()
        connection.close()


def get_customer_feedback(shipment_code, customer_name):
    connection = get_db_connection()
    cursor = None
    try:
        cursor = connection.cursor(dictionary=True)
        shipment = _find_shipment(cursor, shipment_code, customer_name)
        if shipment is None:
            raise FeedbackShipmentNotFoundError(
                "Shipment and customer name were not found."
            )

        cursor.execute(
            """
            SELECT
              feedback_id,
              rating,
              feedback_text,
              submitted_at
            FROM customer_feedback
            WHERE customer_id = %s AND shipment_id = %s
            ORDER BY submitted_at DESC, feedback_id DESC
            LIMIT 50
            """,
            (shipment["customer_id"], shipment["shipment_id"]),
        )
        feedback = cursor.fetchall()
        cursor.execute(
            """
            SELECT
              complaint_id,
              subject,
              description,
              priority,
              status,
              created_at,
              updated_at
            FROM complaints
            WHERE customer_id = %s AND shipment_id = %s
            ORDER BY created_at DESC, complaint_id DESC
            LIMIT 50
            """,
            (shipment["customer_id"], shipment["shipment_id"]),
        )
        complaints = cursor.fetchall()
        return {
            "feedback": feedback,
            "complaints": complaints,
        }
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


def get_feedback_summary():
    connection = get_db_connection()
    cursor = None
    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            """
            SELECT COUNT(*) AS feedback_count, ROUND(AVG(rating), 2) AS average_rating
            FROM customer_feedback
            """
        )
        summary = cursor.fetchone()
        cursor.execute(
            """
            SELECT rating, COUNT(*) AS count
            FROM customer_feedback
            GROUP BY rating
            ORDER BY rating
            """
        )
        rating_counts = cursor.fetchall()
        cursor.execute(
            """
            SELECT
              COUNT(*) AS complaint_count,
              SUM(CASE WHEN status IN ('open', 'in_progress') THEN 1 ELSE 0 END)
                AS active_complaint_count
            FROM complaints
            """
        )
        complaint_summary = cursor.fetchone()
        cursor.execute(
            """
            SELECT status, COUNT(*) AS count
            FROM complaints
            GROUP BY status
            ORDER BY status
            """
        )
        complaint_status_counts = cursor.fetchall()
        return {
            "feedback_count": int(summary["feedback_count"] or 0),
            "average_rating": (
                float(summary["average_rating"])
                if summary["average_rating"] is not None
                else None
            ),
            "rating_counts": rating_counts,
            "complaint_count": int(complaint_summary["complaint_count"] or 0),
            "active_complaint_count": int(
                complaint_summary["active_complaint_count"] or 0
            ),
            "complaint_status_counts": complaint_status_counts,
        }
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


def list_customer_feedback():
    connection = get_db_connection()
    cursor = None
    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            """
            SELECT
              f.feedback_id,
              s.shipment_code,
              c.full_name AS customer_name,
              r.origin,
              r.destination,
              f.rating,
              f.feedback_text,
              f.submitted_at
            FROM customer_feedback f
            JOIN customers c ON c.customer_id = f.customer_id
            JOIN shipments s ON s.shipment_id = f.shipment_id
            JOIN routes r ON r.route_id = s.route_id
            ORDER BY f.submitted_at DESC, f.feedback_id DESC
            LIMIT 200
            """
        )
        feedback = cursor.fetchall()
        cursor.execute(
            """
            SELECT
              c.complaint_id,
              c.customer_id,
              cu.full_name AS customer_name,
              s.shipment_code,
              c.subject,
              c.description,
              c.priority,
              c.status,
              c.created_at,
              c.updated_at
            FROM complaints c
            JOIN customers cu ON cu.customer_id = c.customer_id
            LEFT JOIN shipments s ON s.shipment_id = c.shipment_id
            ORDER BY
              CASE c.priority
                WHEN 'urgent' THEN 0
                WHEN 'high' THEN 1
                WHEN 'normal' THEN 2
                ELSE 3
              END,
              c.created_at DESC
            LIMIT 200
            """
        )
        complaints = cursor.fetchall()
        return {"feedback": feedback, "complaints": complaints}
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


def update_complaint_status(complaint_id, status):
    connection = get_db_connection()
    cursor = None
    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            "UPDATE complaints SET status = %s WHERE complaint_id = %s",
            (status, complaint_id),
        )
        cursor.execute(
            """
            SELECT
              complaint_id,
              subject,
              description,
              priority,
              status,
              created_at,
              updated_at
            FROM complaints
            WHERE complaint_id = %s
            """,
            (complaint_id,),
        )
        complaint = cursor.fetchone()
        if complaint is not None:
            connection.commit()
        else:
            connection.rollback()
        return complaint
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()
