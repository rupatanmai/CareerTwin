"""
Learning Loop Routes (/api/learning).
Covers Adaptive Learning Routine, task_history, Daily Missions,
Smart Study Consistency Monitor, and Knowledge Retention Tracker.
"""

from flask import Blueprint, jsonify
from services.adaptive_routine import AdaptiveRoutineService
from services.mission_system import MissionSystemService
from services.consistency_monitor import ConsistencyMonitorService
from services.retention_tracker import RetentionTrackerService

learning_bp = Blueprint("learning", __name__)


@learning_bp.route("/routine/<int:student_id>", methods=["GET"])
def get_routine(student_id: int):
    """Get adaptive routine and task_history for a student."""
    service = AdaptiveRoutineService()
    return jsonify(service.get_student_routine(student_id))


@learning_bp.route("/missions/<int:student_id>", methods=["GET"])
def get_missions(student_id: int):
    """Get daily missions and motivation status."""
    service = MissionSystemService()
    return jsonify(service.get_daily_missions(student_id))


@learning_bp.route("/consistency/<int:student_id>", methods=["GET"])
def get_consistency(student_id: int):
    """Get study consistency sessions and streak metrics."""
    service = ConsistencyMonitorService()
    return jsonify(service.get_consistency_summary(student_id))


@learning_bp.route("/retention/<int:student_id>", methods=["GET"])
def get_retention(student_id: int):
    """Get knowledge retention status and scheduled reviews."""
    service = RetentionTrackerService()
    return jsonify(service.get_due_reviews(student_id))
