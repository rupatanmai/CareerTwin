"""
Career & Placement Assistance Routes (/api/career).
"""

from flask import Blueprint, g, jsonify, request
from services.career_placement import CareerPlacementService
from services.resource_tracker import ResourceTrackerService
from services.session_auth import require_auth
from services.task_verifier import TaskVerifierService

career_bp = Blueprint("career", __name__)


@career_bp.route("/overview/<int:student_id>", methods=["GET"])
def career_overview(student_id: int):
    try:
        service = CareerPlacementService()
        return jsonify(service.get_career_overview(student_id))
    except ValueError as err:
        return jsonify({"error": str(err)}), 404


@career_bp.route("/skill-gaps/<int:student_id>", methods=["GET"])
def skill_gaps(student_id: int):
    role_name = request.args.get("role")
    try:
        service = CareerPlacementService()
        return jsonify(service.get_skill_gaps(student_id, role_name=role_name))
    except ValueError as err:
        return jsonify({"error": str(err)}), 404


@career_bp.route("/roadmap/<int:student_id>", methods=["GET"])
def latest_roadmap(student_id: int):
    role_name = request.args.get("role")
    try:
        service = CareerPlacementService()
        return jsonify(service.get_latest_roadmap(student_id, role_name=role_name))
    except ValueError as err:
        return jsonify({"error": str(err)}), 404


@career_bp.route("/roadmap/<int:student_id>/generate", methods=["POST"])
def generate_roadmap(student_id: int):
    data = request.get_json(silent=True) or {}
    role_name = data.get("role") or request.args.get("role")
    force = bool(data.get("force", False))
    try:
        service = CareerPlacementService()
        return jsonify(
            service.generate_roadmap(student_id, role_name=role_name, force=force)
        )
    except ValueError as err:
        return jsonify({"error": str(err)}), 404


@career_bp.route(
    "/roadmap/<int:student_id>/tasks/<int:task_index>/verify/start",
    methods=["POST"],
)
@require_auth
def start_task_verification(student_id: int, task_index: int):
    data = request.get_json(silent=True) or {}
    role_name = data.get("role") or request.args.get("role")
    try:
        res = TaskVerifierService().start_verification(
            g.authenticated_student_id, task_index, role_name=role_name
        )
        return jsonify(res)
    except ValueError as err:
        code = 400 if "Invalid" in str(err) else 404
        return jsonify({"error": str(err)}), code


@career_bp.route(
    "/roadmap/<int:student_id>/tasks/<int:task_index>/verify/submit",
    methods=["POST"],
)
@require_auth
def submit_task_verification(student_id: int, task_index: int):
    data = request.get_json(silent=True) or {}
    try:
        res = TaskVerifierService().submit_verification(
            g.authenticated_student_id, task_index, data
        )
        return jsonify(res)
    except ValueError as err:
        code = 404 if "not found" in str(err).lower() else 400
        return jsonify({"error": str(err)}), code


@career_bp.route(
    "/roadmap/<int:student_id>/tasks/<int:task_index>/submissions",
    methods=["GET"],
)
@require_auth
def get_task_verification_submissions(student_id: int, task_index: int):
    role_name = request.args.get("role")
    try:
        res = TaskVerifierService().get_task_submissions(
            g.authenticated_student_id, task_index, role_name=role_name
        )
        return jsonify(res)
    except ValueError as err:
        code = 400 if "Invalid" in str(err) else 404
        return jsonify({"error": str(err)}), code


@career_bp.route("/resources/<int:student_id>", methods=["GET"])
def learning_resources(student_id: int):
    role_name = request.args.get("role")
    try:
        service = CareerPlacementService()
        return jsonify(service.get_learning_resources(student_id, role_name=role_name))
    except ValueError as err:
        return jsonify({"error": str(err)}), 404


@career_bp.route("/resources/<int:student_id>/open", methods=["POST"])
def open_learning_resource(student_id: int):
    data = request.get_json(silent=True) or {}
    resource_id = str(data.get("resource_id") or "").strip()
    tab_id = str(data.get("tab_id") or "default")
    if not resource_id:
        return jsonify({"error": "resource_id is required."}), 400
    try:
        res = ResourceTrackerService().open_resource(student_id, resource_id, tab_id=tab_id)
        return jsonify(res)
    except ValueError as err:
        return jsonify({"error": str(err)}), 404


@career_bp.route("/resources/<int:student_id>/session/ping", methods=["POST"])
def ping_learning_session(student_id: int):
    data = request.get_json(silent=True) or {}
    resource_id = str(data.get("resource_id") or "").strip()
    session_id = data.get("session_id")
    tab_id = str(data.get("tab_id") or "default")
    is_visible = bool(data.get("is_tab_visible", True))
    if not resource_id:
        return jsonify({"error": "resource_id is required."}), 400
    try:
        res = ResourceTrackerService().ping_reading_session(
            student_id,
            resource_id,
            session_id=int(session_id) if session_id is not None else None,
            tab_id=tab_id,
            is_tab_visible=is_visible,
        )
        return jsonify(res), (200 if res.get("success") else 404)
    except ValueError as err:
        return jsonify({"error": str(err)}), 404


@career_bp.route("/resources/<int:student_id>/session/close", methods=["POST"])
def close_learning_session(student_id: int):
    data = request.get_json(silent=True, force=True) or {}
    resource_id = str(data.get("resource_id") or "").strip()
    session_id = data.get("session_id")
    tab_id = str(data.get("tab_id") or "default")
    is_visible = bool(data.get("is_tab_visible", True))
    if not resource_id:
        return jsonify({"error": "resource_id is required."}), 400
    try:
        res = ResourceTrackerService().close_reading_session(
            student_id,
            resource_id,
            session_id=int(session_id) if session_id is not None else None,
            tab_id=tab_id,
            is_tab_visible=is_visible,
        )
        return jsonify(res)
    except ValueError as err:
        return jsonify({"error": str(err)}), 404


@career_bp.route("/resources/<int:student_id>/complete", methods=["POST"])
def complete_learning_resource(student_id: int):
    data = request.get_json(silent=True) or {}
    resource_id = str(data.get("resource_id") or "").strip()
    if not resource_id:
        return jsonify({"error": "resource_id is required."}), 400
    try:
        res = ResourceTrackerService().mark_resource_completed(student_id, resource_id)
        return jsonify(res), (200 if res.get("success") else 400)
    except ValueError as err:
        return jsonify({"error": str(err)}), 404


@career_bp.route("/resources/<int:student_id>/quiz/start", methods=["POST"])
def start_resource_quiz(student_id: int):
    data = request.get_json(silent=True) or {}
    resource_id = str(data.get("resource_id") or "").strip()
    if not resource_id:
        return jsonify({"error": "resource_id is required."}), 400
    try:
        res = ResourceTrackerService().generate_resource_quiz(student_id, resource_id)
        return jsonify(res)
    except ValueError as err:
        return jsonify({"error": str(err)}), 404


@career_bp.route("/resources/<int:student_id>/quiz/submit", methods=["POST"])
def submit_resource_quiz(student_id: int):
    data = request.get_json(silent=True) or {}
    resource_id = str(data.get("resource_id") or "").strip()
    quiz_id = data.get("quiz_id")
    answers = data.get("answers")
    if not resource_id or not isinstance(quiz_id, int) or isinstance(quiz_id, bool):
        return jsonify({"error": "Valid resource_id and quiz_id are required."}), 400
    try:
        res = ResourceTrackerService().submit_resource_quiz(
            student_id, resource_id, quiz_id, answers
        )
        return jsonify(res)
    except ValueError as err:
        code = 404 if "not found" in str(err).lower() else 400
        return jsonify({"error": str(err)}), code


@career_bp.route("/interview-questions/<int:student_id>", methods=["GET"])
def interview_questions(student_id: int):
    role_name = request.args.get("role")
    try:
        service = CareerPlacementService()
        return jsonify(
            service.generate_interview_questions(student_id, role_name=role_name)
        )
    except ValueError as err:
        return jsonify({"error": str(err)}), 404
