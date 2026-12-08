
"""
Agent Coordinator for CareerTwin.
Central orchestrator that receives Learner Behaviour Analysis output,
decides which specialized services/agents to invoke, and coordinates:
- Smart Weakness Detector
- Adaptive Learning Routine
- Daily Mission and Motivation System
- Knowledge Retention Tracker
- Career & Placement Preparation
"""

from services.behaviour_analyzer import BehaviourAnalyzerService
from services.weakness_detector import WeaknessDetectorService
from services.adaptive_routine import AdaptiveRoutineService
from services.mission_system import MissionSystemService
from services.retention_tracker import RetentionTrackerService
from services.career_placement import CareerPlacementService
from services.consistency_monitor import ConsistencyMonitorService


class AgentCoordinator:
    """Coordinates CareerTwin's agentic workflow."""

    def __init__(self):
        self.behaviour_analyzer = BehaviourAnalyzerService()
        self.weakness_detector = WeaknessDetectorService()
        self.adaptive_routine = AdaptiveRoutineService()
        self.mission_system = MissionSystemService()
        self.retention_tracker = RetentionTrackerService()
        self.career_placement = CareerPlacementService()
        self.consistency_monitor = ConsistencyMonitorService()

    def coordinate_learning_cycle(self, student_id: int) -> dict:
        """Run the central agentic decision loop."""

        behaviour_profile = (
            self.behaviour_analyzer.get_or_recompute_profile(student_id)
        )

        if not behaviour_profile:
            return {
                "error": "Student not found",
                "student_id": student_id
            }

        # Detect weak topics and unresolved mistakes.
        weaknesses = self.weakness_detector.get_weak_topics(student_id)

        # Generate remedial tasks for detected weaknesses.
        weakness_tasks = (
            self.adaptive_routine.create_weakness_tasks(student_id)
        )

        # Make decisions using both behaviour and weakness information.
        decisions = self._decide_actions(
            behaviour_profile,
            weaknesses
        )

        if weakness_tasks.get("created_count", 0) > 0:
            decisions.append(
                "Smart Weakness Detector generated new remedial tasks "
                "for the Adaptive Learning Routine"
            )

        elif weaknesses.get("unresolved_count", 0) > 0:
            decisions.append(
                "Continue practicing existing remedial tasks for "
                "the unresolved weak topics"
            )

        # Refresh the behaviour profile after task generation.
        behaviour_profile = (
            self.behaviour_analyzer.get_or_recompute_profile(student_id)
        )

        routine = self.adaptive_routine.get_student_routine(student_id)

        missions = self.mission_system.get_daily_missions(student_id)

        retention_alerts = (
            self.retention_tracker.get_due_reviews(student_id)
        )

        career_snapshot = (
            self.career_placement.get_career_overview(student_id)
        )

        consistency_summary = (
            self.consistency_monitor.get_consistency_summary(student_id)
        )

        return {
            "student_id": student_id,
            "central_behaviour_profile": behaviour_profile,
            "coordinator_decisions": decisions,
            "active_modules": {
                "weakness_detector": weaknesses,
                "weakness_tasks_created": weakness_tasks,
                "adaptive_routine": routine,
                "daily_missions": missions,
                "consistency_monitor": consistency_summary,
                "retention_tracker": retention_alerts,
                "career_placement": career_snapshot,
            },
        }

    def _decide_actions(
        self,
        behaviour_profile: dict,
        weaknesses: dict
    ) -> list[str]:
        """Decide which specialized services need immediate attention."""

        actions = []

        unresolved_count = weaknesses.get("unresolved_count", 0)
        weak_topic_names = weaknesses.get("weak_topic_names", [])

        # Prioritize unresolved mistakes and weak topics.
        if unresolved_count > 0 or weak_topic_names:
            topic_text = ", ".join(weak_topic_names)

            if topic_text:
                actions.append(
                    f"Prioritize practice and feedback for weak topics: "
                    f"{topic_text}"
                )
            else:
                actions.append(
                    "Prioritize unresolved mistakes with targeted remedial practice"
                )

        # Check overall learning mastery.
        if behaviour_profile.get("overall_mastery", 0) < 65:
            actions.append(
                "Invoke WeaknessDetector + AdaptiveRoutine remedial scheduling"
            )

        # Check study consistency.
        if behaviour_profile.get("consistency_score", 0) < 60:
            actions.append(
                "Invoke MissionSystem confidence-building micro-missions"
            )

        # Check knowledge retention.
        if behaviour_profile.get("retention_health", 100) < 75:
            actions.append(
                "Invoke RetentionTracker spaced-repetition revision slots"
            )

        # Continue career preparation when no urgent learning action exists.
        if not actions:
            actions.append(
                "Advance CareerPlacement roadmap & practical skill challenges"
            )

        return actions
