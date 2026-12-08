"""
Signed Session Token Authentication Helper for CareerTwin.
Uses `itsdangerous` URLSafeTimedSerializer with backend SECRET_KEY so the
backend never trusts arbitrary student_id values from untrusted clients.
"""

from functools import wraps
import uuid

from flask import g, jsonify, request
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from config import Config
from database.db import get_db_connection


def _get_serializer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(Config.SECRET_KEY, salt="careertwin-auth-v1")


def issue_session_token(student_id: int, session_token_id: str | None = None) -> tuple[str, str]:
    """Create a signed session token and return `(token, jti)`."""
    jti = session_token_id or uuid.uuid4().hex
    token = _get_serializer().dumps({"student_id": int(student_id), "jti": jti})
    return token, jti


def verify_session_token(token: str) -> dict | None:
    """Verify token signature, expiry, and ensure student still exists in SQLite."""
    if not token or not isinstance(token, str):
        return None
    try:
        payload = _get_serializer().loads(
            token.strip(), max_age=Config.SESSION_TOKEN_MAX_AGE_SEC
        )
    except (BadSignature, SignatureExpired):
        return None

    student_id = payload.get("student_id")
    jti = payload.get("jti")
    if not isinstance(student_id, int) or not isinstance(jti, str):
        return None

    db = get_db_connection()
    student = db.execute(
        "SELECT id FROM students WHERE id = ?",
        (student_id,),
    ).fetchone()
    if not student:
        return None

    return {"student_id": student_id, "jti": jti}


def extract_bearer_token() -> str:
    """Extract Bearer token from Authorization header (or query/json for sendBeacon)."""
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        return auth_header[7:].strip()

    # Support sendBeacon POST bodies that cannot attach custom headers
    raw_json = request.get_json(silent=True, force=True)
    if isinstance(raw_json, dict) and isinstance(raw_json.get("token"), str):
        return raw_json["token"].strip()

    return (request.args.get("token") or "").strip()


def require_auth(fn):
    """Decorator requiring a valid signed student session token."""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        token = extract_bearer_token()
        session_info = verify_session_token(token)
        if not session_info:
            return jsonify({"error": "Authentication required."}), 401

        # Block impersonation if URL or body specifies a different student_id
        url_student_id = kwargs.get("student_id")
        if url_student_id is not None and int(url_student_id) != session_info["student_id"]:
            return jsonify({"error": "Forbidden: cannot act on another student's session."}), 403

        body = request.get_json(silent=True) or {}
        if (
            isinstance(body, dict)
            and body.get("student_id") is not None
            and int(body["student_id"]) != session_info["student_id"]
        ):
            return jsonify({"error": "Forbidden: student_id mismatch."}), 403

        g.authenticated_student_id = session_info["student_id"]
        g.session_token_id = session_info["jti"]
        return fn(*args, **kwargs)

    return wrapper
