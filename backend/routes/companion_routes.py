"""
AI Learning Companion Routes (/api/companion).
"""

from flask import Blueprint, jsonify, request
from services.ai_companion import AICompanionService

companion_bp = Blueprint("companion", __name__)


@companion_bp.route("/status", methods=["GET"])
def companion_ai_status():
    """Return readiness of Groq, Hugging Face, FAISS, and ChromaDB."""
    service = AICompanionService()
    return jsonify(service.get_ai_stack_status())


@companion_bp.route("/history/<int:student_id>", methods=["GET"])
def companion_history(student_id: int):
    """Return AI Learning Companion message history for a student."""
    service = AICompanionService()
    return jsonify({"messages": service.get_chat_history(student_id)})


@companion_bp.route("/chat/<int:student_id>", methods=["POST"])
def companion_chat(student_id: int):
    """Send a message to the AI Learning Companion and persist conversation history."""
    data = request.get_json(silent=True) or {}
    message = data.get("message")
    if not isinstance(message, str) or not message.strip():
        return jsonify({"error": "A non-empty message is required."}), 400

    service = AICompanionService()
    result, status_code = service.chat(student_id, message)
    return jsonify(result), status_code
