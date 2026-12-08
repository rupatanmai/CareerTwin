"""
Feature 5 (7): Smart Study Consistency Monitor Service.
Tracks daily study activity, study streaks, weekly & monthly summaries,
consistency percentage, missed study days, and daily trends from SQLite3.
"""

from datetime import date, timedelta

from database.db import get_db_connection


class ConsistencyMonitorService:
    """Monitors study consistency, streaks, and activity trends."""

    def get_consistency_summary(self, student_id: int) -> dict:
        """Compute live study consistency metrics from study_sessions."""
        db = get_db_connection()

        student = db.execute(
            "SELECT current_streak, daily_study_minutes FROM students WHERE id = ?",
            (student_id,),
        ).fetchone()

        daily_goal = int(student["daily_study_minutes"]) if student else 60
        current_streak = int(student["current_streak"]) if student else 0

        today = date.today()
        start_30 = (today - timedelta(days=29)).isoformat()
        start_14 = (today - timedelta(days=13)).isoformat()
        start_7 = (today - timedelta(days=6)).isoformat()

        recent_rows = db.execute(
            """
            SELECT id, session_date, minutes_studied,
                   tasks_completed, focus_rating, notes
            FROM study_sessions
            WHERE student_id = ?
            ORDER BY session_date DESC, id DESC
            LIMIT 20
            """,
            (student_id,),
        ).fetchall()

        month_rows = db.execute(
            """
            SELECT session_date, minutes_studied, tasks_completed, focus_rating
            FROM study_sessions
            WHERE student_id = ? AND session_date >= ?
            """,
            (student_id, start_30),
        ).fetchall()

        minutes_by_day: dict[str, int] = {}
        tasks_by_day: dict[str, int] = {}
        for row in month_rows:
            d = str(row["session_date"])
            minutes_by_day[d] = minutes_by_day.get(d, 0) + int(row["minutes_studied"] or 0)
            tasks_by_day[d] = tasks_by_day.get(d, 0) + int(row["tasks_completed"] or 0)

        # Weekly summary (last 7 days)
        week_rows = [r for r in month_rows if str(r["session_date"]) >= start_7]
        week_active_days = {str(r["session_date"]) for r in week_rows}
        week_minutes = sum(int(r["minutes_studied"] or 0) for r in week_rows)
        week_tasks = sum(int(r["tasks_completed"] or 0) for r in week_rows)

        # Monthly summary (last 30 days)
        month_active_days = {str(r["session_date"]) for r in month_rows}
        month_minutes = sum(int(r["minutes_studied"] or 0) for r in month_rows)
        avg_focus = (
            round(
                sum(int(r["focus_rating"] or 3) for r in month_rows) / len(month_rows),
                1,
            )
            if month_rows
            else 0.0
        )

        # 14-day trend & missed days in last 7 days
        daily_trend = []
        active_14 = 0
        for offset in range(13, -1, -1):
            d_str = (today - timedelta(days=offset)).isoformat()
            mins = minutes_by_day.get(d_str, 0)
            if mins > 0:
                active_14 += 1
            daily_trend.append(
                {
                    "date": d_str,
                    "label": d_str[5:],
                    "minutes_studied": mins,
                    "tasks_completed": tasks_by_day.get(d_str, 0),
                    "goal_minutes": daily_goal,
                }
            )

        missed_study_days = [
            (today - timedelta(days=offset)).isoformat()
            for offset in range(6, -1, -1)
            if minutes_by_day.get((today - timedelta(days=offset)).isoformat(), 0) == 0
        ]

        consistency_percentage = round((active_14 / 14.0) * 100.0, 1)

        recent_sessions = []
        for row in recent_rows:
            d = dict(row)
            if hasattr(d.get("session_date"), "isoformat"):
                d["session_date"] = d["session_date"].isoformat()
            recent_sessions.append(d)

        return {
            "current_streak": current_streak,
            "daily_goal_minutes": daily_goal,
            "consistency_percentage": consistency_percentage,
            "total_minutes_in_recent_sessions": sum(
                int(s["minutes_studied"] or 0) for s in recent_sessions
            ),
            "total_tasks_in_recent_sessions": sum(
                int(s["tasks_completed"] or 0) for s in recent_sessions
            ),
            "weekly_summary": {
                "minutes_studied": week_minutes,
                "tasks_completed": week_tasks,
                "active_days": len(week_active_days),
                "target_days": 7,
            },
            "monthly_summary": {
                "minutes_studied": month_minutes,
                "active_days": len(month_active_days),
                "average_focus_rating": avg_focus,
            },
            "missed_study_days": missed_study_days,
            "daily_trend": daily_trend,
            "recent_sessions": recent_sessions,
        }

    def log_study_session(
        self,
        student_id: int,
        minutes_studied: int,
        focus_rating: int = 4,
        notes: str = "",
    ) -> dict:
        """Log a manual study session, recalculate streak, and refresh central behaviour."""
        db = get_db_connection()

        student = db.execute("SELECT id FROM students WHERE id = ?", (student_id,)).fetchone()
        if not student:
            return {"success": False, "message": "Student not found."}

        today = date.today().isoformat()
        db.execute(
            """
            INSERT INTO study_sessions (
                student_id, session_date, minutes_studied,
                tasks_completed, focus_rating, notes
            )
            VALUES (?, ?, ?, 0, ?, ?)
            """,
            (student_id, today, minutes_studied, focus_rating, notes.strip()),
        )

        rows = db.execute(
            "SELECT DISTINCT session_date FROM study_sessions WHERE student_id = ? ORDER BY session_date DESC",
            (student_id,),
        ).fetchall()
        study_dates = {date.fromisoformat(str(r["session_date"])) for r in rows}

        current_day = date.today()
        yesterday = current_day - timedelta(days=1)
        check_day = current_day if current_day in study_dates else (yesterday if yesterday in study_dates else None)
        streak = 0
        while check_day and check_day in study_dates:
            streak += 1
            check_day -= timedelta(days=1)

        db.execute("UPDATE students SET current_streak = ? WHERE id = ?", (streak, student_id))
        db.commit()

        from services.behaviour_analyzer import BehaviourAnalyzerService

        BehaviourAnalyzerService().get_or_recompute_profile(student_id)

        return {
            "success": True,
            "message": f"Logged {minutes_studied} minutes of study.",
            "current_streak": streak,
            "summary": self.get_consistency_summary(student_id),
        }
