"""
Authentication & Student Onboarding / Profile Management Routes (/api/auth).
Uses shared SQLite3 `students` and `learner_behaviour_profiles` tables.
"""

from datetime import date, timedelta
import json
import re
from flask import Blueprint, g, jsonify, request
from database.db import get_db_connection
from extensions import socketio
from services.presence_service import PresenceService
from services.session_auth import issue_session_token, require_auth

auth_bp = Blueprint("auth", __name__)

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _serialize_student(row) -> dict:
    """Convert a SQLite student Row into a clean JSON-safe dictionary."""
    data = dict(row)
    raw_skills = data.pop("technical_skills_json", "[]")
    try:
        parsed_skills = json.loads(raw_skills or "[]")
        if not isinstance(parsed_skills, list):
            parsed_skills = []
    except json.JSONDecodeError:
        parsed_skills = []
    data["technical_skills"] = parsed_skills
    return data


def _parse_skills(raw_skills) -> list[str]:
    """Normalize technical_skills input from list or comma-separated string."""
    if isinstance(raw_skills, list):
        return [str(s).strip() for s in raw_skills if str(s).strip()]
    if isinstance(raw_skills, str):
        return [s.strip() for s in raw_skills.split(",") if s.strip()]
    return []


def _validate_student_payload(data: dict, partial: bool = False):
    """Validate and normalize student setup/update payload."""
    name = data.get("name")
    email = data.get("email")

    if not partial or name is not None:
        name = str(name or "").strip()
        if len(name) < 2:
            return None, "Name must be at least 2 characters."

    if not partial or email is not None:
        email = str(email or "").strip().lower()
        if not EMAIL_REGEX.match(email):
            return None, "A valid email address is required."

    daily_raw = data.get("daily_study_minutes")
    if daily_raw is not None:
        try:
            daily_study_minutes = int(daily_raw)
        except (TypeError, ValueError):
            return None, "Daily study minutes must be a whole number."
        if daily_study_minutes < 10 or daily_study_minutes > 720:
            return None, "Daily study minutes must be between 10 and 720."
    else:
        daily_study_minutes = None if partial else 60

    cleaned = {
        "name": name,
        "email": email,
        "target_role": (
            str(data.get("target_role")).strip()
            if data.get("target_role") is not None
            else (None if partial else "Full Stack Developer")
        ),
        "experience_level": (
            str(data.get("experience_level")).strip()
            if data.get("experience_level") is not None
            else (None if partial else "Beginner")
        ),
        "daily_study_minutes": daily_study_minutes,
        "academic_details": (
            str(data.get("academic_details")).strip()
            if data.get("academic_details") is not None
            else (None if partial else "")
        ),
        "technical_skills": (
            _parse_skills(data.get("technical_skills"))
            if "technical_skills" in data
            else (None if partial else [])
        ),
        "learning_preferences": (
            str(data.get("learning_preferences")).strip()
            if data.get("learning_preferences") is not None
            else (None if partial else "Hands-on Practice")
        ),
        "career_interests": (
            str(data.get("career_interests")).strip()
            if data.get("career_interests") is not None
            else (None if partial else "")
        ),
        "avatar_url": (
            str(data.get("avatar_url")).strip()
            if data.get("avatar_url") is not None
            else (None if partial else "")
        ),
    }
    return cleaned, None


@auth_bp.route("/students", methods=["GET"])
def list_students():
    """List registered student profiles."""
    db = get_db_connection()
    rows = db.execute("SELECT * FROM students ORDER BY id ASC").fetchall()
    return jsonify({"students": [_serialize_student(r) for r in rows]})


@auth_bp.route("/students/<int:student_id>", methods=["GET"])
def get_student(student_id: int):
    """Retrieve a single student profile by ID."""
    db = get_db_connection()
    row = db.execute("SELECT * FROM students WHERE id = ?", (student_id,)).fetchone()
    if not row:
        return jsonify({"error": "Student not found."}), 404
    return jsonify({"student": _serialize_student(row)})


@auth_bp.route("/students/<int:student_id>", methods=["PUT"])
def update_student(student_id: int):
    """Update an existing student's profile, preferences, and target role."""
    data = request.get_json(silent=True) or {}
    cleaned, err = _validate_student_payload(data, partial=True)
    if err:
        return jsonify({"error": err}), 400

    db = get_db_connection()
    existing = db.execute("SELECT * FROM students WHERE id = ?", (student_id,)).fetchone()
    if not existing:
        return jsonify({"error": "Student not found."}), 404

    if cleaned["email"] and cleaned["email"] != existing["email"]:
        dup = db.execute(
            "SELECT id FROM students WHERE email = ? AND id != ?",
            (cleaned["email"], student_id),
        ).fetchone()
        if dup:
            return jsonify({"error": "Another student already uses this email."}), 409

    db.execute(
        """
        UPDATE students
        SET name = ?,
            email = ?,
            target_role = ?,
            experience_level = ?,
            daily_study_minutes = ?,
            academic_details = ?,
            technical_skills_json = ?,
            learning_preferences = ?,
            career_interests = ?,
            avatar_url = ?
        WHERE id = ?
        """,
        (
            cleaned["name"] if cleaned["name"] is not None else existing["name"],
            cleaned["email"] if cleaned["email"] is not None else existing["email"],
            cleaned["target_role"] if cleaned["target_role"] is not None else existing["target_role"],
            cleaned["experience_level"] if cleaned["experience_level"] is not None else existing["experience_level"],
            cleaned["daily_study_minutes"] if cleaned["daily_study_minutes"] is not None else existing["daily_study_minutes"],
            cleaned["academic_details"] if cleaned["academic_details"] is not None else existing["academic_details"],
            json.dumps(cleaned["technical_skills"]) if cleaned["technical_skills"] is not None else existing["technical_skills_json"],
            cleaned["learning_preferences"] if cleaned["learning_preferences"] is not None else existing["learning_preferences"],
            cleaned["career_interests"] if cleaned["career_interests"] is not None else existing["career_interests"],
            cleaned["avatar_url"] if cleaned["avatar_url"] is not None else existing["avatar_url"],
            student_id,
        ),
    )
    db.commit()

    updated = db.execute("SELECT * FROM students WHERE id = ?", (student_id,)).fetchone()
    token, jti = issue_session_token(student_id)
    PresenceService().heartbeat(student_id, jti, tab_id=str(data.get("tab_id") or "default"))
    return jsonify({"student": _serialize_student(updated), "token": token, "message": "Profile updated successfully."})


@auth_bp.route("/session", methods=["POST"])
def create_student_session():
    """Authenticate/switch into an existing student profile and issue a signed token."""
    data = request.get_json(silent=True) or {}
    student_id = data.get("student_id")
    email = (data.get("email") or "").strip().lower()
    tab_id = str(data.get("tab_id") or "default")[:64]

    db = get_db_connection()
    row = None
    if isinstance(student_id, int) and not isinstance(student_id, bool):
        row = db.execute("SELECT * FROM students WHERE id = ?", (student_id,)).fetchone()
    elif email:
        row = db.execute("SELECT * FROM students WHERE LOWER(email) = ?", (email,)).fetchone()
    else:
        return jsonify({"error": "Provide a valid student_id or email."}), 400

    if not row:
        return jsonify({"error": "Student not found."}), 404

    sid = int(row["id"])
    token, jti = issue_session_token(sid)
    PresenceService().heartbeat(sid, jti, tab_id=tab_id, module="dashboard")
    socketio.emit("presence:update", {"reason": "login"}, to="presence_public")
    socketio.emit("presence:update", {"reason": "login"}, to="presence_live")
    return jsonify({"token": token, "student": _serialize_student(row)})


@auth_bp.route("/verify", methods=["GET"])
@require_auth
def verify_current_session():
    """Verify stored session token on page refresh and return authenticated student."""
    db = get_db_connection()
    row = db.execute(
        "SELECT * FROM students WHERE id = ?",
        (g.authenticated_student_id,),
    ).fetchone()
    if not row:
        return jsonify({"error": "Student not found."}), 404
    return jsonify({"authenticated": True, "student": _serialize_student(row)})


@auth_bp.route("/logout", methods=["POST"])
@require_auth
def logout_student_session():
    """Mark the authenticated student's active session(s) offline on logout."""
    data = request.get_json(silent=True) or {}
    all_tabs = bool(data.get("all_tabs", True))
    tab_id = str(data.get("tab_id") or "default")[:64]

    PresenceService().mark_offline(
        student_id=g.authenticated_student_id,
        session_token_id=g.session_token_id,
        tab_id=None if all_tabs else tab_id,
        all_tabs=all_tabs,
    )
    socketio.emit("presence:update", {"reason": "logout"}, to="presence_public")
    socketio.emit("presence:update", {"reason": "logout"}, to="presence_live")
    return jsonify({"success": True, "message": "Signed out successfully."})


@auth_bp.route("/onboarding", methods=["POST"])
def create_or_update_student():
    """Register a new student or update by email during onboarding."""
    data = request.get_json(silent=True) or {}
    cleaned, err = _validate_student_payload(data, partial=False)
    if err:
        return jsonify({"error": err}), 400

    db = get_db_connection()
    existing = db.execute("SELECT id FROM students WHERE email = ?", (cleaned["email"],)).fetchone()
    if existing:
        db.execute(
            """
            UPDATE students
            SET name = ?,
                target_role = ?,
                experience_level = ?,
                daily_study_minutes = ?,
                academic_details = ?,
                technical_skills_json = ?,
                learning_preferences = ?,
                career_interests = ?
            WHERE id = ?
            """,
            (
                cleaned["name"],
                cleaned["target_role"],
                cleaned["experience_level"],
                cleaned["daily_study_minutes"],
                cleaned["academic_details"],
                json.dumps(cleaned["technical_skills"]),
                cleaned["learning_preferences"],
                cleaned["career_interests"],
                existing["id"],
            ),
        )
        student_id = existing["id"]
        status_code = 200
        message = "Existing student profile updated."
    else:
        cursor = db.execute(
            """
            INSERT INTO students (
                name, email, target_role, experience_level, daily_study_minutes,
                academic_details, technical_skills_json, learning_preferences, career_interests
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                cleaned["name"],
                cleaned["email"],
                cleaned["target_role"],
                cleaned["experience_level"],
                cleaned["daily_study_minutes"],
                cleaned["academic_details"],
                json.dumps(cleaned["technical_skills"]),
                cleaned["learning_preferences"],
                cleaned["career_interests"],
            ),
        )
        student_id = cursor.lastrowid
        db.execute(
            "INSERT INTO learner_behaviour_profiles (student_id) VALUES (?)",
            (student_id,),
        )
        # Seed initial retention tracking item for new students so Retention Tracker starts calibrated
        first_topic = db.execute("SELECT id FROM topics ORDER BY id ASC LIMIT 1").fetchone()
        if first_topic:
            db.execute(
                """
                INSERT OR IGNORE INTO knowledge_retention
                    (student_id, topic_id, memory_strength, repetition_count, next_review_date)
                VALUES (?, ?, 70.0, 1, ?)
                """,
                (student_id, first_topic["id"], (date.today() + timedelta(days=1)).isoformat()),
            )
        status_code = 201
        message = "Student profile created successfully."
    db.commit()

    student = db.execute("SELECT * FROM students WHERE id = ?", (student_id,)).fetchone()
    token, jti = issue_session_token(student_id)
    PresenceService().heartbeat(student_id, jti, tab_id=str(data.get("tab_id") or "default"))
    socketio.emit("presence:update", {"reason": "signup"}, to="presence_public")
    socketio.emit("presence:update", {"reason": "signup"}, to="presence_live")
    return jsonify({"student": _serialize_student(student), "token": token, "message": message}), status_code
