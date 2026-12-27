from services.database import get_db_connection


def create_status_update_notifications(
    cursor,
    shipment_id,
    shipment_code,
    previous_status,
    current_status,
):
    cursor.execute(
        """
        INSERT INTO notifications
          (user_id, shipment_id, notification_type, title, message)
        SELECT
          user_id,
          %s,
          'status_update',
          %s,
          %s
        FROM users
        WHERE is_active = TRUE
        """,
        (
            shipment_id,
            f"Shipment {shipment_code} status changed",
            (
                f"Shipment {shipment_code} changed from "
                f"{previous_status.replace('_', ' ')} to "
                f"{current_status.replace('_', ' ')}."
            ),
        ),
    )


def list_notifications(user_id, unread_only=False, limit=100):
    conditions = ["user_id = %s"]
    params = [user_id]
    if unread_only:
        conditions.append("is_read = FALSE")
    connection = get_db_connection()
    cursor = None
    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            f"""
            SELECT
              notification_id,
              shipment_id,
              notification_type,
              title,
              message,
              is_read,
              created_at
            FROM notifications
            WHERE {" AND ".join(conditions)}
            ORDER BY created_at DESC, notification_id DESC
            LIMIT %s
            """,
            tuple(params + [limit]),
        )
        return cursor.fetchall()
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


def get_notification_summary(user_id):
    connection = get_db_connection()
    cursor = None
    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            """
            SELECT
              COUNT(*) AS total_count,
              SUM(CASE WHEN is_read = FALSE THEN 1 ELSE 0 END) AS unread_count,
              SUM(CASE
                WHEN is_read = FALSE
                  AND notification_type IN (
                    'high_risk',
                    'delayed_shipment',
                    'bottleneck'
                  )
                THEN 1 ELSE 0
              END) AS critical_unread_count
            FROM notifications
            WHERE user_id = %s
            """,
            (user_id,),
        )
        summary = cursor.fetchone()
        return {
            "total_count": int(summary["total_count"] or 0),
            "unread_count": int(summary["unread_count"] or 0),
            "critical_unread_count": int(
                summary["critical_unread_count"] or 0
            ),
        }
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


def mark_notification_read(notification_id, user_id):
    connection = get_db_connection()
    cursor = None
    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            """
            UPDATE notifications
            SET is_read = TRUE
            WHERE notification_id = %s AND user_id = %s
            """,
            (notification_id, user_id),
        )
        cursor.execute(
            """
            SELECT
              notification_id,
              shipment_id,
              notification_type,
              title,
              message,
              is_read,
              created_at
            FROM notifications
            WHERE notification_id = %s AND user_id = %s
            """,
            (notification_id, user_id),
        )
        notification = cursor.fetchone()
        if notification is None:
            connection.rollback()
            return None
        connection.commit()
        return notification
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


def mark_all_notifications_read(user_id):
    connection = get_db_connection()
    cursor = None
    try:
        cursor = connection.cursor()
        cursor.execute(
            """
            UPDATE notifications
            SET is_read = TRUE
            WHERE user_id = %s AND is_read = FALSE
            """,
            (user_id,),
        )
        updated_count = cursor.rowcount
        connection.commit()
        return updated_count
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


def generate_shipment_alerts():
    connection = get_db_connection()
    cursor = None
    committed = False
    try:
        cursor = connection.cursor()
        cursor.execute(
            """
            INSERT INTO notifications
              (user_id, shipment_id, notification_type, title, message)
            SELECT
              u.user_id,
              s.shipment_id,
              'high_risk',
              CONCAT('High-risk shipment: ', s.shipment_code),
              CONCAT(
                'Shipment ',
                s.shipment_code,
                ' is ',
                REPLACE(s.delivery_status, '_', ' '),
                ' and past its expected delivery date.'
              )
            FROM users u
            JOIN shipments s
              ON s.delivery_status IN ('pending', 'in_transit')
             AND s.expected_delivery_date < CURRENT_DATE()
            WHERE u.is_active = TRUE
              AND u.role = 'admin'
              AND NOT EXISTS (
                SELECT 1
                FROM notifications n
                WHERE n.user_id = u.user_id
                  AND n.shipment_id = s.shipment_id
                  AND n.notification_type = 'high_risk'
              )
            """
        )
        high_risk_count = cursor.rowcount
        cursor.execute(
            """
            INSERT INTO notifications
              (user_id, shipment_id, notification_type, title, message)
            SELECT
              u.user_id,
              s.shipment_id,
              'delayed_shipment',
              CONCAT('Delivery delay: ', s.shipment_code),
              CONCAT(
                'Shipment ',
                s.shipment_code,
                ' is marked as delayed or was delivered late on the route from ',
                r.origin,
                ' to ',
                r.destination,
                '.'
              )
            FROM users u
            JOIN shipments s
              ON s.delivery_status = 'delayed'
              OR (
                s.delivery_status = 'delivered'
                AND s.actual_delivery_date > s.expected_delivery_date
              )
            JOIN routes r ON r.route_id = s.route_id
            WHERE u.is_active = TRUE
              AND u.role = 'admin'
              AND NOT EXISTS (
                SELECT 1
                FROM notifications n
                WHERE n.user_id = u.user_id
                  AND n.shipment_id = s.shipment_id
                  AND n.notification_type = 'delayed_shipment'
              )
            """
        )
        delayed_count = cursor.rowcount
        connection.commit()
        committed = True
        return high_risk_count + delayed_count
    finally:
        if not committed:
            connection.rollback()
        if cursor is not None:
            cursor.close()
        connection.close()
