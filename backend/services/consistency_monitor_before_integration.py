"""
Feature 7: Smart Study Consistency Monitor Service.
Tracks daily study sessions, minutes studied, streaks, and drop-off risk.
"""

from database.db import get_db_connection


class ConsistencyMonitorService:
    """Monitors study consistency and streak health."""

    def get_consistency_summary(self, student_id: int) -> dict:
        """Return study sessions and streak information from SQLite3."""
        db = get_db_connection()
        student = db.execute(
            "SELECT current_streak, daily_study_minutes FROM students WHERE id = ?",
            (student_id,),
        ).fetchone()
        sessions = db.execute(
            """
            SELECT id, session_date, minutes_studied, tasks_completed, focus_rating, notes
            FROM study_sessions
            WHERE student_id = ?
            ORDER BY session_date DESC
            LIMIT 14
            """,
            (student_id,),
        ).fetchall()

        return {
            "current_streak": student["current_streak"] if student else 0,
            "daily_goal_minutes": student["daily_study_minutes"] if student else 60,
            "recent_sessions": [dict(s) for s in sessions],
        }
