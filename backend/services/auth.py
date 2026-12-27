import mysql.connector
from werkzeug.security import check_password_hash, generate_password_hash

from services.database import get_db_connection


def create_user(full_name, email, password):
    connection = get_db_connection()
    cursor = None
    try:
        cursor = connection.cursor()
        cursor.execute(
            """
            INSERT INTO users (full_name, email, password_hash, role)
            VALUES (%s, %s, %s, 'user')
            """,
            (full_name, email, generate_password_hash(password)),
        )
        user = {
            "id": cursor.lastrowid,
            "name": full_name,
            "email": email,
            "role": "user",
        }
        connection.commit()
        return user
    except mysql.connector.Error:
        connection.rollback()
        raise
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


def authenticate_user(email, password):
    connection = get_db_connection()
    cursor = None
    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            """
            SELECT user_id, full_name, email, password_hash, role, is_active
            FROM users
            WHERE email = %s
            LIMIT 1
            """,
            (email,),
        )
        record = cursor.fetchone()
        if (
            record is None
            or not record["is_active"]
            or not check_password_hash(record["password_hash"], password)
        ):
            return None

        return {
            "id": record["user_id"],
            "name": record["full_name"],
            "email": record["email"],
            "role": record["role"],
        }
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()
