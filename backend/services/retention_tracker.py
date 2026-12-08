"""
Feature 8: Knowledge Retention Tracker Service.

Tracks topic memory strength and spaced-repetition review schedules.
Records completed reviews, updates retention intervals (1, 3, 7, 14, 30 days),
and keeps Learner Behaviour Analysis retention health synchronized.
"""

from datetime import date, timedelta

from database.db import get_db_connection


class RetentionTrackerService:
    """Tracks topic memory strength and spaced-repetition review schedules."""

    @staticmethod
    def _serialize_date(value) -> str:
        if value is None:
            return ""
        if hasattr(value, "isoformat"):
            return value.isoformat()
        return str(value)

    def get_due_reviews(self, student_id: int) -> dict:
        """Return topic retention scores and scheduled review dates."""
        db = get_db_connection()

        rows = db.execute(
            """
            SELECT
                kr.id,
                kr.topic_id,
                t.name AS topic_name,
                kr.memory_strength,
                kr.repetition_count,
                kr.last_reviewed_at,
                kr.next_review_date
            FROM knowledge_retention kr
            JOIN topics t ON kr.topic_id = t.id
            WHERE kr.student_id = ?
            ORDER BY kr.memory_strength ASC, kr.next_review_date ASC
            """,
            (student_id,),
        ).fetchall()

        today = date.today().isoformat()
        items = []
        needs_review_count = 0

        for row in rows:
            item = dict(row)
            item["memory_strength"] = round(float(item["memory_strength"]), 2)
            item["last_reviewed_at"] = self._serialize_date(item["last_reviewed_at"])
            item["next_review_date"] = self._serialize_date(item["next_review_date"])
            is_due = (
                item["memory_strength"] < 75.0
                or (item["next_review_date"] and item["next_review_date"] <= today)
            )
            item["is_due"] = is_due
            if is_due:
                needs_review_count += 1
            items.append(item)

        return {
            "retention_items": items,
            "needs_review_count": needs_review_count,
        }

    def record_review(self, student_id: int, retention_id: int) -> dict:
        """Record a review and update memory strength and spaced-repetition schedule."""
        db = get_db_connection()

        try:
            item = db.execute(
                """
                SELECT kr.id, kr.memory_strength, kr.repetition_count, t.name AS topic_name
                FROM knowledge_retention kr
                JOIN topics t ON kr.topic_id = t.id
                WHERE kr.id = ? AND kr.student_id = ?
                """,
                (retention_id, student_id),
            ).fetchone()

            if not item:
                return {
                    "success": False,
                    "message": "Retention record not found for this student.",
                }

            new_strength = min(100.0, float(item["memory_strength"]) + 10.0)
            new_count = int(item["repetition_count"]) + 1

            intervals = {
                1: 1,
                2: 3,
                3: 7,
                4: 14,
            }
            interval_days = intervals.get(new_count, 30)
            next_review = (date.today() + timedelta(days=interval_days)).isoformat()

            db.execute(
                """
                UPDATE knowledge_retention
                SET memory_strength = ?,
                    repetition_count = ?,
                    last_reviewed_at = CURRENT_TIMESTAMP,
                    next_review_date = ?
                WHERE id = ? AND student_id = ?
                """,
                (new_strength, new_count, next_review, retention_id, student_id),
            )
            db.commit()

            # Sync retention_health in central behaviour profile
            from services.behaviour_analyzer import BehaviourAnalyzerService

            BehaviourAnalyzerService().get_or_recompute_profile(student_id)

            return {
                "success": True,
                "message": f"Review recorded for {item['topic_name']}. Next review in {interval_days} day(s).",
                "retention_id": retention_id,
                "topic_name": item["topic_name"],
                "memory_strength": new_strength,
                "repetition_count": new_count,
                "next_review_date": next_review,
                **self.get_due_reviews(student_id),
            }

        except Exception:
            db.rollback()
            raise
