"""
Feature 4: Daily Mission and Motivation System.
Generates personalized daily missions, prevents duplicate completion,
awards XP, tracks achievements, and generates motivational messages.
"""

from datetime import date

from database.db import get_db_connection


class MissionSystemService:
    """Handles daily missions, achievements, and XP motivation tracking."""

    def generate_daily_missions(self, student_id: int) -> dict:
        """Generate today's personalized missions if they do not already exist."""
        db = get_db_connection()

        student = db.execute(
            "SELECT id, daily_study_minutes, current_streak, target_role FROM students WHERE id = ?",
            (student_id,),
        ).fetchone()

        if not student:
            return {"success": False, "message": "Student not found."}

        today = date.today().isoformat()

        existing = db.execute(
            """
            SELECT COUNT(*) AS total
            FROM daily_missions
            WHERE student_id = ? AND mission_date = ?
            """,
            (student_id, today),
        ).fetchone()

        if existing["total"] == 0:
            study_minutes = student["daily_study_minutes"] or 60
            focus_minutes = min(35, max(15, study_minutes // 2))
            target_role = student["target_role"] or "Full Stack Developer"

            # Check if student has any weak or due retention topics for targeted missions
            weak = db.execute(
                """
                SELECT t.name
                FROM mistake_logs ml
                JOIN topics t ON ml.topic_id = t.id
                WHERE ml.student_id = ? AND ml.resolved = 0
                LIMIT 1
                """,
                (student_id,),
            ).fetchone()

            practice_desc = (
                f"Practice {weak['name']} via an assessment or routine task."
                if weak
                else f"Complete 1 programming or practical skill check for {target_role}."
            )

            missions = [
                (
                    "Focused Study Sprint",
                    f"Study continuously for {focus_minutes} minutes and log your session.",
                    25,
                    "easy",
                ),
                (
                    "Programming Practice Mission",
                    practice_desc,
                    35,
                    "normal",
                ),
                (
                    "Subject Revision & Retention",
                    "Complete 1 spaced-repetition topic review in the Retention Tracker.",
                    25,
                    "easy",
                ),
                (
                    "Skill Development Milestone",
                    "Complete an adaptive routine task toward your target career role.",
                    40,
                    "hard",
                ),
            ]

            for title, description, xp, difficulty in missions:
                db.execute(
                    """
                    INSERT INTO daily_missions (
                        student_id, mission_date, title, description,
                        xp_reward, difficulty, completed
                    )
                    VALUES (?, ?, ?, ?, ?, ?, 0)
                    """,
                    (student_id, today, title, description, xp, difficulty),
                )

            db.commit()

        return {"success": True, "message": "Daily missions are ready."}

    def get_daily_missions(self, student_id: int) -> dict:
        """Return today's and previous missions along with streaks & achievements."""
        result = self.generate_daily_missions(student_id)
        if not result["success"]:
            return result

        db = get_db_connection()

        rows = db.execute(
            """
            SELECT id, mission_date, title, description, xp_reward,
                   difficulty, completed, completed_at
            FROM daily_missions
            WHERE student_id = ?
            ORDER BY mission_date DESC, id DESC
            """,
            (student_id,),
        ).fetchall()

        student = db.execute(
            "SELECT xp, current_streak FROM students WHERE id = ?",
            (student_id,),
        ).fetchone()

        missions = []
        for row in rows:
            d = dict(row)
            if hasattr(d.get("completed_at"), "isoformat"):
                d["completed_at"] = d["completed_at"].isoformat()
            missions.append(d)

        today = date.today().isoformat()
        completed_count = sum(1 for m in missions if m["completed"])
        today_missions = [m for m in missions if m["mission_date"] == today]
        today_completed_count = sum(1 for m in today_missions if m["completed"])
        xp = int(student["xp"] or 0)
        streak = int(student["current_streak"] or 0)

        achievements = []
        if completed_count >= 1:
            achievements.append("First Mission Cleared")
        if streak >= 3:
            achievements.append("3-Day Study Streak")
        if xp >= 100:
            achievements.append("Century Scholar (100+ XP)")
        if xp >= 250:
            achievements.append("Placement Challenger (250+ XP)")

        if today_missions and today_completed_count == len(today_missions):
            motivation_message = "All missions completed today! Outstanding discipline and momentum."
        elif streak >= 3:
            motivation_message = f"You're on a {streak}-day streak! Keep your momentum going with today's missions."
        else:
            motivation_message = "Small daily wins compound into placement readiness. Knock out one mission now!"

        return {
            "success": True,
            "missions": missions,
            "completed_count": completed_count,
            "today_total_count": len(today_missions),
            "today_completed_count": today_completed_count,
            "total_xp": xp,
            "current_streak": streak,
            "achievements": achievements,
            "motivation_message": motivation_message,
        }

    def complete_mission(self, student_id: int, mission_id: int) -> dict:
        """Complete a mission and award XP atomically (prevents duplicate completion)."""
        db = get_db_connection()

        mission = db.execute(
            """
            SELECT id, completed, xp_reward
            FROM daily_missions
            WHERE id = ? AND student_id = ?
            """,
            (mission_id, student_id),
        ).fetchone()

        if not mission:
            return {"success": False, "message": "Mission not found."}

        if mission["completed"]:
            return {
                "success": True,
                "already_completed": True,
                "message": "Mission is already completed.",
                "xp_earned": 0,
                "mission_id": mission_id,
            }

        result = db.execute(
            """
            UPDATE daily_missions
            SET completed = 1,
                completed_at = CURRENT_TIMESTAMP
            WHERE id = ? AND student_id = ? AND completed = 0
            """,
            (mission_id, student_id),
        )

        if result.rowcount == 0:
            db.rollback()
            return {
                "success": True,
                "already_completed": True,
                "message": "Mission is already completed.",
                "xp_earned": 0,
                "mission_id": mission_id,
            }

        xp_reward = mission["xp_reward"]
        db.execute(
            "UPDATE students SET xp = xp + ? WHERE id = ?",
            (xp_reward, student_id),
        )
        db.commit()

        student = db.execute(
            "SELECT xp FROM students WHERE id = ?",
            (student_id,),
        ).fetchone()

        return {
            "success": True,
            "already_completed": False,
            "message": f"Mission completed! +{xp_reward} XP awarded.",
            "mission_id": mission_id,
            "xp_earned": xp_reward,
            "total_xp": student["xp"],
        }
