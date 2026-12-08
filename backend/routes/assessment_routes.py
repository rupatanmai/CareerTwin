"""
Practical Skill Assessment & Weakness Detector Routes (/api/assessments).
"""

from flask import Blueprint, jsonify, request

from services.skill_assessment import SkillAssessmentService
from services.weakness_detector import WeaknessDetectorService


assessment_bp = Blueprint("assessments", __name__)


@assessment_bp.route("/", methods=["GET"])
def list_assessments():
    """List available practical skill assessments."""
    service = SkillAssessmentService()
    return jsonify({"assessments": service.list_assessments()})


@assessment_bp.route("/attempts/<int:student_id>", methods=["GET"])
def list_attempts(student_id: int):
    """List student's past assessment attempts."""
    service = SkillAssessmentService()
    return jsonify({"attempts": service.get_student_attempts(student_id)})


@assessment_bp.route("/weaknesses/<int:student_id>", methods=["GET"])
def list_weaknesses(student_id: int):
    """Return Smart Weakness Detector findings for a student."""
    service = WeaknessDetectorService()
    return jsonify(service.get_weak_topics(student_id))


@assessment_bp.route("/<int:assessment_id>/submit", methods=["POST"])
def submit_assessment(assessment_id: int):
    """Submit and evaluate a student's practical assessment."""

    data = request.get_json(silent=True) or {}

    student_id = data.get("student_id")
    answer = data.get("answer")
    time_taken_sec = data.get("time_taken_sec", 0)

    if not isinstance(student_id, int) or isinstance(student_id, bool):
        return jsonify({"error": "A valid student_id is required."}), 400

    if not isinstance(answer, str) or not answer.strip():
        return jsonify({"error": "Please provide an answer."}), 400

    if (
        not isinstance(time_taken_sec, int)
        or isinstance(time_taken_sec, bool)
        or time_taken_sec < 0
    ):
        return jsonify({"error": "time_taken_sec must be a non-negative integer."}), 400

    service = SkillAssessmentService()

    result, status_code = service.submit_attempt(
        student_id=student_id,
        assessment_id=assessment_id,
        answer=answer.strip(),
        time_taken_sec=time_taken_sec,
    )

    return jsonify(result), status_code