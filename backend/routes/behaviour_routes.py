"""
Central Behaviour Analysis Routes (/api/behaviour).
Calls AgentCoordinator + central BehaviourAnalyzerService.
"""

from flask import Blueprint, jsonify
from agents.agent_coordinator import AgentCoordinator

behaviour_bp = Blueprint("behaviour", __name__)


@behaviour_bp.route("/<int:student_id>", methods=["GET"])
def get_behaviour_dashboard(student_id: int):
    """Return full coordinated Learner Behaviour Analysis snapshot."""
    coordinator = AgentCoordinator()
    result = coordinator.coordinate_learning_cycle(student_id)
    if "error" in result:
        return jsonify(result), 404
    return jsonify(result)
