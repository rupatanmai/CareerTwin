
"""
Feature 3: Smart Weakness Detector Service.
Detects weak topics using assessment scores and unresolved mistakes.
Keeps resolved mistakes in history without treating them as active weaknesses.
"""

from database.db import get_db_connection
from ai.faiss_store import FAISSStore


class WeaknessDetectorService:
    """Detects current weak topics and surfaces historical mistake patterns."""

    def get_weak_topics(self, student_id: int) -> dict:
        """Return active weak topics, all mistake logs, and resolution counts."""

        db = get_db_connection()

        # Retrieve all mistakes, including resolved historical mistakes.
        mistakes = db.execute(
            """
            SELECT
                ml.id,
                ml.topic_id,
                ml.mistake_type,
                ml.mistake_detail,
                ml.severity,
                ml.resolved,
                ml.created_at,
                t.name AS topic_name
            FROM mistake_logs ml
            JOIN topics t ON ml.topic_id = t.id
            WHERE ml.student_id = ?
            ORDER BY ml.created_at DESC, ml.id DESC
            """,
            (student_id,),
        ).fetchall()

        # Calculate topic-wise assessment scores and unresolved mistakes.
        weak_topics = db.execute(
            """
            WITH topic_scores AS (
                SELECT
                    topic_id,
                    AVG(score) AS average_score
                FROM assessment_attempts
                WHERE student_id = ?
                GROUP BY topic_id
            ),
            unresolved_topics AS (
                SELECT
                    topic_id,
                    COUNT(*) AS unresolved_count
                FROM mistake_logs
                WHERE student_id = ?
                  AND resolved = 0
                GROUP BY topic_id
            )
            SELECT
                t.id AS topic_id,
                t.name AS topic_name,
                ROUND(ts.average_score, 2) AS average_score,
                COALESCE(ut.unresolved_count, 0) AS unresolved_count
            FROM topics t
            LEFT JOIN topic_scores ts
                ON t.id = ts.topic_id
            LEFT JOIN unresolved_topics ut
                ON t.id = ut.topic_id
            WHERE
                (ts.average_score IS NOT NULL AND ts.average_score < 70)
                OR COALESCE(ut.unresolved_count, 0) > 0
            ORDER BY
                CASE
                    WHEN COALESCE(ut.unresolved_count, 0) > 0
                    THEN 0 ELSE 1
                END,
                ts.average_score ASC,
                t.name ASC
            """,
            (student_id, student_id),
        ).fetchall()

        mistake_rows = [
            dict(mistake) for mistake in mistakes
        ]

        # Count active unresolved mistakes.
        unresolved_count = sum(
            1 for mistake in mistake_rows
            if not mistake["resolved"]
        )

        # Count resolved historical mistakes.
        resolved_count = sum(
            1 for mistake in mistake_rows
            if mistake["resolved"]
        )

        weak_topic_list = [dict(topic) for topic in weak_topics]
        weak_topic_names = [topic["topic_name"] for topic in weak_topic_list]

        remedial_recommendations = []
        if weak_topic_names:
            try:
                faiss = FAISSStore()
                for topic_name in weak_topic_names[:3]:
                    matches = faiss.search(topic_name, top_k=2, topic=topic_name)
                    for match in matches:
                        remedial_recommendations.append(
                            {
                                "topic": topic_name,
                                "title": match.get("title"),
                                "doc_type": match.get("doc_type"),
                                "content": match.get("content"),
                            }
                        )
            except Exception:
                pass

        return {
            # Existing response fields retained for frontend compatibility.
            "weak_topics": weak_topic_list,

            "weak_topic_names": weak_topic_names,

            "weakness_logs": mistake_rows,

            "unresolved_count": unresolved_count,

            # Additional mistake tracking information.
            "resolved_count": resolved_count,

            "historical_mistake_count": len(mistake_rows),

            "resolved_mistakes": [
                mistake for mistake in mistake_rows
                if mistake["resolved"]
            ],

            "unresolved_mistakes": [
                mistake for mistake in mistake_rows
                if not mistake["resolved"]
            ],

            "remedial_recommendations": remedial_recommendations,
        }
