"""
Learning Loop Routes (/api/learning).

Covers:
- Adaptive Learning Routine & Generation
- Task Completion & Task History
- Daily Missions and XP Rewards
- Smart Study Consistency Monitor & Session Logging
- Knowledge Retention Tracker
"""

from flask import Blueprint, jsonify, request

from services.adaptive_routine import AdaptiveRoutineService
from services.mission_system import MissionSystemService
from services.consistency_monitor import ConsistencyMonitorService
from services.retention_tracker import RetentionTrackerService


learning_bp = Blueprint("learning", __name__)


# --------------------------------------------------
# FEATURE 2 / 3: ADAPTIVE LEARNING ROUTINE
# --------------------------------------------------

@learning_bp.route("/routine/<int:student_id>", methods=["GET"])
def get_routine(student_id: int):
    service = AdaptiveRoutineService()
    return jsonify(service.get_student_routine(student_id))


@learning_bp.route("/routine/<int:student_id>/generate", methods=["POST"])
def generate_routine(student_id: int):
    service = AdaptiveRoutineService()
    result = service.generate_personalized_routine(student_id)
    status_code = 200 if result.get("success") else 404
    return jsonify(result), status_code


@learning_bp.route(
    "/routine/<int:student_id>/complete/<int:task_id>",
    methods=["POST"],
)
def complete_task(student_id: int, task_id: int):
    service = AdaptiveRoutineService()
    result = service.complete_task(student_id, task_id)
    status_code = 200 if result.get("success") else 404
    return jsonify(result), status_code


# --------------------------------------------------
# FEATURE 4: DAILY MISSION AND MOTIVATION SYSTEM
# --------------------------------------------------

@learning_bp.route("/missions/<int:student_id>", methods=["GET"])
def get_missions(student_id: int):
    service = MissionSystemService()
    result = service.get_daily_missions(student_id)
    status_code = 200 if result.get("success", True) else 404
    return jsonify(result), status_code


@learning_bp.route(
    "/missions/<int:student_id>/complete/<int:mission_id>",
    methods=["POST"],
)
def complete_mission(student_id: int, mission_id: int):
    service = MissionSystemService()
    result = service.complete_mission(student_id, mission_id)
    status_code = 200 if result.get("success") else 404
    return jsonify(result), status_code


# --------------------------------------------------
# FEATURE 5 / 7: SMART STUDY CONSISTENCY MONITOR
# --------------------------------------------------

@learning_bp.route("/consistency/<int:student_id>", methods=["GET"])
def get_consistency(student_id: int):
    service = ConsistencyMonitorService()
    return jsonify(service.get_consistency_summary(student_id))


@learning_bp.route("/consistency/<int:student_id>/log", methods=["POST"])
def log_study_session(student_id: int):
    data = request.get_json(silent=True) or {}
    minutes_raw = data.get("minutes_studied")
    focus_raw = data.get("focus_rating", 4)
    notes = str(data.get("notes") or "")

    try:
        minutes_studied = int(minutes_raw)
    except (TypeError, ValueError):
        return jsonify({"error": "minutes_studied must be a valid integer."}), 400

    if minutes_studied < 5 or minutes_studied > 600:
        return jsonify({"error": "minutes_studied must be between 5 and 600."}), 400

    try:
        focus_rating = int(focus_raw)
    except (TypeError, ValueError):
        return jsonify({"error": "focus_rating must be an integer between 1 and 5."}), 400

    if focus_rating < 1 or focus_rating > 5:
        return jsonify({"error": "focus_rating must be between 1 and 5."}), 400

    service = ConsistencyMonitorService()
    result = service.log_study_session(student_id, minutes_studied, focus_rating, notes)
    status_code = 200 if result.get("success") else 404
    return jsonify(result), status_code


# --------------------------------------------------
# FEATURE 8: KNOWLEDGE RETENTION TRACKER
# --------------------------------------------------

@learning_bp.route("/retention/<int:student_id>", methods=["GET"])
def get_retention(student_id: int):
    service = RetentionTrackerService()
    return jsonify(service.get_due_reviews(student_id))


@learning_bp.route(
    "/retention/<int:student_id>/review/<int:retention_id>",
    methods=["POST"],
)
def record_retention_review(student_id: int, retention_id: int):
    service = RetentionTrackerService()
    result = service.record_review(student_id, retention_id)
    status_code = 200 if result.get("success") else 404
    return jsonify(result), status_code
