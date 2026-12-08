"""
CENTRAL MODULE (Feature 1 / 2): Learner Behaviour Analysis Engine.
Reads real assessment results, task_history, mistake_logs, study_sessions,
daily_missions, and knowledge_retention from the shared SQLite3 database
to maintain each student's central behaviour profile and live analytics.
"""

from datetime import date, timedelta
import json

from database.db import get_db_connection


class BehaviourAnalyzerService:
    """Central Learner Behaviour Analysis module."""

    def get_or_recompute_profile(self, student_id: int) -> dict | None:
        """Fetch and recompute the student's central behaviour profile from SQLite3."""
        db = get_db_connection()

        student = db.execute(
            "SELECT * FROM students WHERE id = ?",
            (student_id,),
        ).fetchone()

        if not student:
            return None

        profile = db.execute(
            "SELECT * FROM learner_behaviour_profiles WHERE student_id = ?",
            (student_id,),
        ).fetchone()

        if not profile:
            db.execute(
                "INSERT INTO learner_behaviour_profiles (student_id) VALUES (?)",
                (student_id,),
            )
            db.commit()
            profile = db.execute(
                "SELECT * FROM learner_behaviour_profiles WHERE student_id = ?",
                (student_id,),
            ).fetchone()

        # 1. Overall Mastery from actual assessment_attempts
        mastery_row = db.execute(
            """
            SELECT
                AVG(score) AS average_score,
                AVG(time_taken_sec) AS avg_time_sec,
                COUNT(*) AS attempt_count
            FROM assessment_attempts
            WHERE student_id = ?
            """,
            (student_id,),
        ).fetchone()

        attempt_count = mastery_row["attempt_count"] or 0
        mastery = float(mastery_row["average_score"]) if mastery_row["average_score"] is not None else 0.0
        avg_time_sec = float(mastery_row["avg_time_sec"]) if mastery_row["avg_time_sec"] is not None else 0.0

        # 2. Weakest topics from topic scores + unresolved mistakes
        weak_topics = db.execute(
            """
            WITH topic_scores AS (
                SELECT topic_id, AVG(score) AS average_score
                FROM assessment_attempts
                WHERE student_id = ?
                GROUP BY topic_id
            ),
            unresolved_topics AS (
                SELECT topic_id, COUNT(*) AS unresolved_count
                FROM mistake_logs
                WHERE student_id = ? AND resolved = 0
                GROUP BY topic_id
            )
            SELECT
                t.name,
                ts.average_score,
                COALESCE(ut.unresolved_count, 0) AS unresolved_count
            FROM topics t
            LEFT JOIN topic_scores ts ON t.id = ts.topic_id
            LEFT JOIN unresolved_topics ut ON t.id = ut.topic_id
            WHERE (ts.average_score IS NOT NULL AND ts.average_score < 70)
               OR COALESCE(ut.unresolved_count, 0) > 0
            ORDER BY
                CASE WHEN COALESCE(ut.unresolved_count, 0) > 0 THEN 0 ELSE 1 END,
                ts.average_score ASC
            """,
            (student_id, student_id),
        ).fetchall()
        weak_topic_names = [row["name"] for row in weak_topics]

        unresolved_count = db.execute(
            "SELECT COUNT(*) AS total FROM mistake_logs WHERE student_id = ? AND resolved = 0",
            (student_id,),
        ).fetchone()["total"]

        resolved_count = db.execute(
            "SELECT COUNT(*) AS total FROM mistake_logs WHERE student_id = ? AND resolved = 1",
            (student_id,),
        ).fetchone()["total"]

        # 3. Study consistency & duration from study_sessions (last 14 days)
        today = date.today()
        start_14 = (today - timedelta(days=13)).isoformat()
        recent_sessions = db.execute(
            """
            SELECT session_date, minutes_studied, tasks_completed, focus_rating
            FROM study_sessions
            WHERE student_id = ? AND session_date >= ?
            """,
            (student_id, start_14),
        ).fetchall()

        all_sessions_totals = db.execute(
            """
            SELECT
                COALESCE(SUM(minutes_studied), 0) AS total_minutes,
                COUNT(*) AS session_count
            FROM study_sessions
            WHERE student_id = ?
            """,
            (student_id,),
        ).fetchone()

        total_study_minutes = int(all_sessions_totals["total_minutes"] or 0)
        session_count = int(all_sessions_totals["session_count"] or 0)

        active_days = {row["session_date"] for row in recent_sessions}
        daily_goal = max(10, int(student["daily_study_minutes"] or 60))
        minutes_by_day: dict[str, int] = {}
        for row in recent_sessions:
            d = str(row["session_date"])
            minutes_by_day[d] = minutes_by_day.get(d, 0) + int(row["minutes_studied"] or 0)

        # Consistency score blends active days (60%) + goal completion on active days (40%)
        if active_days:
            day_ratio = min(1.0, len(active_days) / 7.0)
            avg_goal_ratio = sum(
                min(1.0, mins / daily_goal) for mins in minutes_by_day.values()
            ) / len(minutes_by_day)
            consistency_score = round((day_ratio * 60.0) + (avg_goal_ratio * 40.0), 2)
        else:
            consistency_score = 0.0

        # 4. Retention health from knowledge_retention
        retention_rows = db.execute(
            """
            SELECT kr.memory_strength, kr.next_review_date, t.name AS topic_name
            FROM knowledge_retention kr
            JOIN topics t ON kr.topic_id = t.id
            WHERE kr.student_id = ?
            """,
            (student_id,),
        ).fetchall()

        if retention_rows:
            retention_health = round(
                sum(float(r["memory_strength"]) for r in retention_rows) / len(retention_rows),
                2,
            )
        else:
            retention_health = 100.0 if attempt_count == 0 else round(mastery, 2)

        # 5. Task completion & missions stats
        task_stats = db.execute(
            """
            SELECT
                COUNT(*) AS total_tasks,
                SUM(CASE WHEN completion_status = 'completed' THEN 1 ELSE 0 END) AS completed_tasks
            FROM task_history
            WHERE student_id = ?
            """,
            (student_id,),
        ).fetchone()
        total_tasks = int(task_stats["total_tasks"] or 0)
        completed_tasks = int(task_stats["completed_tasks"] or 0)

        completed_missions = db.execute(
            "SELECT COUNT(*) AS total FROM daily_missions WHERE student_id = ? AND completed = 1",
            (student_id,),
        ).fetchone()["total"]

        total_learning_activities = (
            attempt_count + completed_tasks + int(completed_missions or 0) + session_count
        )

        # 6. Derive learning pace & focus mode
        if attempt_count == 0 and total_tasks == 0:
            learning_pace = "Calibrating"
        elif avg_time_sec > 0 and avg_time_sec <= 120 and mastery >= 75:
            learning_pace = "Fast"
        elif total_tasks > 0 and (completed_tasks / total_tasks) >= 0.7:
            learning_pace = "Steady"
        else:
            learning_pace = "Deliberate"

        if unresolved_count > 0:
            recommended_focus_mode = "Remedial Focus"
        elif retention_health < 75:
            recommended_focus_mode = "Retention Revision"
        elif consistency_score < 50:
            recommended_focus_mode = "Consistency Builder"
        else:
            recommended_focus_mode = "Career Acceleration"

        mistake_pattern = (
            "Concept gaps"
            if unresolved_count > 0
            else ("Previously resolved" if resolved_count > 0 else "None yet")
        )

        summary = (
            f"Mastery: {round(mastery, 2)}% across {attempt_count} assessment(s), "
            f"Consistency: {consistency_score}% ({total_study_minutes} mins logged), "
            f"Retention Health: {retention_health}%, "
            f"Unresolved concept gaps: {unresolved_count}."
        )

        # Update central behaviour table
        db.execute(
            """
            UPDATE learner_behaviour_profiles
            SET overall_mastery = ?,
                consistency_score = ?,
                retention_health = ?,
                learning_pace = ?,
                weakest_topics_json = ?,
                dominant_mistake_pattern = ?,
                behaviour_summary = ?,
                recommended_focus_mode = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE student_id = ?
            """,
            (
                round(mastery, 2),
                consistency_score,
                retention_health,
                learning_pace,
                json.dumps(weak_topic_names),
                mistake_pattern,
                summary,
                recommended_focus_mode,
                student_id,
            ),
        )
        db.commit()

        # 7. Topic engagement breakdown for Recharts
        engagement_rows = db.execute(
            """
            SELECT
                t.id AS topic_id,
                t.name AS topic_name,
                COUNT(DISTINCT aa.id) AS attempts_count,
                ROUND(AVG(aa.score), 2) AS avg_score,
                (
                    SELECT COUNT(*) FROM adaptive_routines ar
                    WHERE ar.student_id = ? AND ar.topic_id = t.id AND ar.status = 'completed'
                ) AS completed_tasks_count
            FROM topics t
            LEFT JOIN assessment_attempts aa
                ON t.id = aa.topic_id AND aa.student_id = ?
            GROUP BY t.id, t.name
            ORDER BY t.id ASC
            """,
            (student_id, student_id),
        ).fetchall()

        topic_engagement = [
            {
                "topic_id": row["topic_id"],
                "topic_name": row["topic_name"],
                "attempts_count": row["attempts_count"] or 0,
                "avg_score": float(row["avg_score"]) if row["avg_score"] is not None else 0.0,
                "assessed": row["avg_score"] is not None,
                "completed_tasks_count": row["completed_tasks_count"] or 0,
            }
            for row in engagement_rows
        ]

        # 8. 7-day learning trends for Recharts
        attempts_by_day_rows = db.execute(
            """
            SELECT DATE(created_at) AS day, COUNT(*) AS cnt
            FROM assessment_attempts
            WHERE student_id = ? AND DATE(created_at) >= ?
            GROUP BY DATE(created_at)
            """,
            (student_id, (today - timedelta(days=6)).isoformat()),
        ).fetchall()
        attempts_by_day = {str(r["day"]): int(r["cnt"]) for r in attempts_by_day_rows}

        learning_trends = []
        for offset in range(6, -1, -1):
            d_str = (today - timedelta(days=offset)).isoformat()
            learning_trends.append(
                {
                    "date": d_str,
                    "label": d_str[5:],
                    "minutes_studied": minutes_by_day.get(d_str, 0),
                    "assessments": attempts_by_day.get(d_str, 0),
                }
            )

        # 9. Areas requiring improvement & personalized recommendations
        areas_requiring_improvement = list(weak_topic_names)
        for ret in retention_rows:
            if (
                float(ret["memory_strength"]) < 75
                or str(ret["next_review_date"]) <= today.isoformat()
            ) and ret["topic_name"] not in areas_requiring_improvement:
                areas_requiring_improvement.append(f"{ret['topic_name']} (Retention Due)")

        recommendations = []
        if unresolved_count > 0:
            recommendations.append(
                f"Resolve {unresolved_count} active mistake(s) via remedial routine tasks and re-attempt assessments."
            )
        if attempt_count == 0:
            recommendations.append(
                "Take your first Practical Skill Assessment to benchmark your baseline mastery."
            )
        if consistency_score < 60:
            recommendations.append(
                f"Log daily study sessions toward your {daily_goal}-minute goal to strengthen your streak."
            )
        due_ret = [
            r["topic_name"]
            for r in retention_rows
            if float(r["memory_strength"]) < 75 or str(r["next_review_date"]) <= today.isoformat()
        ]
        if due_ret:
            recommendations.append(
                f"Complete spaced-repetition reviews for: {', '.join(due_ret)}."
            )
        if not recommendations:
            recommendations.append(
                f"Great momentum! Generate a placement roadmap and practice interview questions for {student['target_role']}."
            )

        student_dict = dict(student)
        try:
            student_dict["technical_skills"] = json.loads(
                student_dict.pop("technical_skills_json", "[]") or "[]"
            )
        except json.JSONDecodeError:
            student_dict["technical_skills"] = []

        profile = db.execute(
            "SELECT * FROM learner_behaviour_profiles WHERE student_id = ?",
            (student_id,),
        ).fetchone()

        return {
            "student": student_dict,
            "overall_mastery": profile["overall_mastery"],
            "consistency_score": profile["consistency_score"],
            "retention_health": profile["retention_health"],
            "learning_pace": profile["learning_pace"],
            "dominant_mistake_pattern": profile["dominant_mistake_pattern"],
            "weakest_topics": json.loads(profile["weakest_topics_json"] or "[]"),
            "behaviour_summary": profile["behaviour_summary"],
            "recommended_focus_mode": profile["recommended_focus_mode"],
            "task_stats": {
                "total_tasks": total_tasks,
                "completed_tasks": completed_tasks,
            },
            "total_learning_activities": total_learning_activities,
            "total_study_minutes": total_study_minutes,
            "assessment_attempts_count": attempt_count,
            "completed_missions_count": int(completed_missions or 0),
            "resolved_mistakes_count": int(resolved_count or 0),
            "unresolved_mistakes_count": int(unresolved_count or 0),
            "topic_engagement": topic_engagement,
            "learning_trends": learning_trends,
            "areas_requiring_improvement": areas_requiring_improvement,
            "personalized_recommendations": recommendations,
            "updated_at": str(profile["updated_at"]),
        }
