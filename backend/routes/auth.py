import re

import mysql.connector
from flask import Blueprint, current_app, jsonify, request, session
from mysql.connector import errorcode

from services.auth import authenticate_user, create_user
from utils.auth import require_roles


auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MIN_PASSWORD_LENGTH = 12
MAX_PASSWORD_LENGTH = 128


def _error(message, status_code):
    return jsonify({"error": message}), status_code


def _set_user_session(user):
    session.clear()
    session.permanent = True
    session["user"] = user


@auth_bp.post("/register")
def register():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return _error("A JSON request body is required.", 400)

    full_name = payload.get("name")
    email = payload.get("email")
    password = payload.get("password")
    if not isinstance(full_name, str) or not full_name.strip() or len(full_name.strip()) > 120:
        return _error("Name must contain 1 to 120 characters.", 400)
    if not isinstance(email, str) or len(email.strip()) > 254:
        return _error("Enter a valid email address.", 400)

    email = email.strip().lower()
    if not EMAIL_PATTERN.fullmatch(email):
        return _error("Enter a valid email address.", 400)
    if (
        not isinstance(password, str)
        or not MIN_PASSWORD_LENGTH <= len(password) <= MAX_PASSWORD_LENGTH
    ):
        return _error(
            f"Password must contain {MIN_PASSWORD_LENGTH} to {MAX_PASSWORD_LENGTH} characters.",
            400,
        )

    try:
        user = create_user(full_name.strip(), email, password)
    except mysql.connector.IntegrityError as error:
        if error.errno == errorcode.ER_DUP_ENTRY:
            return _error("An account with this email already exists.", 409)
        current_app.logger.exception("Unable to create user")
        return _error("Unable to create the account right now.", 503)
    except mysql.connector.Error:
        current_app.logger.exception("MySQL error while registering user")
        return _error("Account service is unavailable. Check the MySQL connection.", 503)

    _set_user_session(user)
    return jsonify({"user": user}), 201


@auth_bp.post("/login")
def login():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return _error("A JSON request body is required.", 400)

    email = payload.get("email")
    password = payload.get("password")
    if (
        not isinstance(email, str)
        or len(email.strip()) > 254
        or not EMAIL_PATTERN.fullmatch(email.strip())
        or not isinstance(password, str)
        or not password
    ):
        return _error("Enter a valid email address and password.", 400)

    try:
        user = authenticate_user(email.strip().lower(), password)
    except mysql.connector.Error:
        current_app.logger.exception("MySQL error while authenticating user")
        return _error("Authentication service is unavailable. Check the MySQL connection.", 503)

    if user is None:
        return _error("Email or password is incorrect.", 401)

    _set_user_session(user)
    return jsonify({"user": user})


@auth_bp.post("/logout")
def logout():
    session.clear()
    return jsonify({"message": "Logged out successfully."})


@auth_bp.get("/me")
@require_roles()
def current_user():
    return jsonify({"user": session["user"]})
