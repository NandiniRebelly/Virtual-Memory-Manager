import datetime
from functools import wraps

import jwt
from flask import request, jsonify, current_app, g


def generate_token(user_id, username):
    """Create a signed JWT valid for 24 hours."""

    payload = {
        "user_id": user_id,
        "username": username,
        "iat": datetime.datetime.utcnow(),
        "exp": datetime.datetime.utcnow() + datetime.timedelta(hours=24),
    }

    return jwt.encode(payload, current_app.config["SECRET_KEY"], algorithm="HS256")


def decode_token(token):
    return jwt.decode(token, current_app.config["SECRET_KEY"], algorithms=["HS256"])


def get_token_from_request():
    """
    Reads the JWT from the Authorization header (Bearer <token>).
    Falls back to a `?token=` query param so that plain <a href> style
    file downloads (CSV/PDF export) can also be authenticated.
    """

    auth_header = request.headers.get("Authorization", "")

    if auth_header.startswith("Bearer "):
        return auth_header.split(" ", 1)[1].strip()

    return request.args.get("token")


def token_required(f):
    """Decorator that guards an API route behind a valid JWT."""

    @wraps(f)
    def decorated(*args, **kwargs):

        token = get_token_from_request()

        if not token:
            return jsonify({"error": "Authentication token is missing"}), 401

        try:
            payload = decode_token(token)
        except jwt.ExpiredSignatureError:
            return jsonify({"error": "Token has expired, please log in again"}), 401
        except jwt.InvalidTokenError:
            return jsonify({"error": "Invalid authentication token"}), 401

        g.user_id = payload["user_id"]
        g.username = payload["username"]

        return f(*args, **kwargs)

    return decorated
