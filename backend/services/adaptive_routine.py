"""
Feature 3 (2): Adaptive Learning Routine Service.
Manages personalized daily study schedules based on learner skill levels,
weak topics, target role goals, retention needs, and available study time.
"""

from datetime import date, timedelta
import json

from database.db import get_db_connection


class AdaptiveRoutineService:
    """Manages personalized adaptive learning routines and task history."""

    def create_weakness_tasks(self, student_id: int) -> dict:
        """
        Creates adaptive learning tasks from unresolved mistakes.
        Avoids creating duplicate tasks for the same weakness.
        """
        db = get_db_connection()

        try:
            weaknesses = db.execute(
                """
                SELECT ml.id, ml.topic_id, ml.mistake_detail, ml.severity,
                       t.name AS topic_name
                FROM mistake_logs ml
                JOIN topics t ON ml.topic_id = t.id
                WHERE ml.student_id = ? AND ml.resolved = 0
                ORDER BY ml.created_at DESC
                """,
                (student_id,),
            ).fetchall()

            created_tasks = []

            for weakness in weaknesses:
                weakness_id = weakness["id"]
                topic_id = weakness["topic_id"]
                severity = (weakness["severity"] or "low").lower()
                reason_tag = f"[weakness_log_id:{weakness_id}]"

                existing = db.execute(
                    """
                    SELECT id FROM adaptive_routines
                    WHERE student_id = ? AND reason LIKE ?
                    LIMIT 1
                    """,
                    (student_id, f"%{reason_tag}%"),
                ).fetchone()

                if existing:
                    continue

                if severity == "high":
                    priority, duration = 1, 35
                elif severity == "medium":
                    priority, duration = 2, 25
                else:
                    priority, duration = 3, 20

                task_title = f"Practice {weakness['topic_name']} - {weakness['mistake_detail']}"
                reason = f"Generated from student weakness: {weakness['mistake_detail']} {reason_tag}"

                cursor = db.execute(
                    """
                    INSERT INTO adaptive_routines (
                        student_id, topic_id, scheduled_date, task_title,
                        task_type, duration_min, priority, status, reason
                    )
                    VALUES (?, ?, ?, ?, 'weakness_practice', ?, ?, 'pending', ?)
                    """,
                    (
                        student_id,
                        topic_id,
                        date.today().isoformat(),
                        task_title,
                        duration,
                        priority,
                        reason,
                    ),
                )
                task_id = cursor.lastrowid

                db.execute(
                    """
                    INSERT INTO task_history (student_id, task_id, completion_status)
                    VALUES (?, ?, 'pending')
                    """,
                    (student_id, task_id),
                )

                created_tasks.append(
                    {
                        "task_id": task_id,
                        "topic_id": topic_id,
                        "topic_name": weakness["topic_name"],
                        "task_title": task_title,
                        "duration_min": duration,
                        "priority": priority,
                        "severity": severity,
                        "status": "pending",
                    }
                )

            db.commit()
            return {"created_count": len(created_tasks), "tasks": created_tasks}

        except Exception:
            db.rollback()
            raise

    def generate_personalized_routine(self, student_id: int) -> dict:
        """
        Generate or top-up today's personalized adaptive schedule considering:
        - Weak topics & unresolved mistakes (Priority 1)
        - Due spaced-repetition topics (Priority 1-2)
        - Target career role skills not yet mastered (Priority 2-3)
        - Student's daily_study_minutes budget
        """
        db = get_db_connection()

        student = db.execute(
            "SELECT id, target_role, experience_level, daily_study_minutes FROM students WHERE id = ?",
            (student_id,),
        ).fetchone()
        if not student:
            return {"success": False, "message": "Student not found."}

        # Ensure any unresolved weakness tasks exist first
        self.create_weakness_tasks(student_id)

        today = date.today().isoformat()
        daily_budget = max(20, int(student["daily_study_minutes"] or 60))

        # Check already-pending minutes scheduled for today
        existing_pending = db.execute(
            """
            SELECT id, topic_id, task_type, duration_min
            FROM adaptive_routines
            WHERE student_id = ? AND status = 'pending'
            """,
            (student_id,),
        ).fetchall()
        allocated_minutes = sum(int(r["duration_min"] or 0) for r in existing_pending)
        pending_topic_types = {(r["topic_id"], r["task_type"]) for r in existing_pending}

        created_tasks = []

        try:
            # 1. Schedule spaced-repetition revision for due retention topics
            due_retention = db.execute(
                """
                SELECT kr.topic_id, t.name AS topic_name, kr.memory_strength
                FROM knowledge_retention kr
                JOIN topics t ON kr.topic_id = t.id
                WHERE kr.student_id = ?
                  AND (kr.memory_strength < 75 OR kr.next_review_date <= ?)
                ORDER BY kr.memory_strength ASC
                """,
                (student_id, today),
            ).fetchall()

            for item in due_retention:
                if allocated_minutes >= daily_budget:
                    break
                if (item["topic_id"], "revision") in pending_topic_types:
                    continue
                dur = min(20, max(15, daily_budget - allocated_minutes))
                title = f"Retention Revision: {item['topic_name']} ({item['memory_strength']}%)"
                reason = "Scheduled because Knowledge Retention Tracker flagged topic as due for review."
                cur = db.execute(
                    """
                    INSERT INTO adaptive_routines (
                        student_id, topic_id, scheduled_date, task_title,
                        task_type, duration_min, priority, status, reason
                    )
                    VALUES (?, ?, ?, ?, 'revision', ?, 1, 'pending', ?)
                    """,
                    (student_id, item["topic_id"], today, title, dur, reason),
                )
                task_id = cur.lastrowid
                db.execute(
                    "INSERT INTO task_history (student_id, task_id, reminder_sent_at, completion_status) VALUES (?, ?, CURRENT_TIMESTAMP, 'pending')",
                    (student_id, task_id),
                )
                allocated_minutes += dur
                pending_topic_types.add((item["topic_id"], "revision"))
                created_tasks.append({"task_id": task_id, "task_title": title, "duration_min": dur})

            # 2. Schedule target-role skill practice for unassessed or below-target topics
            role_row = db.execute(
                "SELECT required_skills_json FROM career_roles WHERE LOWER(role_name) = LOWER(?) LIMIT 1",
                (student["target_role"],),
            ).fetchone()
            required_skills = json.loads(role_row["required_skills_json"]) if role_row else []

            for skill in required_skills:
                if allocated_minutes >= daily_budget:
                    break
                topic = db.execute(
                    "SELECT id, name FROM topics WHERE LOWER(name) = LOWER(?) LIMIT 1",
                    (skill["topic"],),
                ).fetchone()
                if not topic:
                    continue

                avg_row = db.execute(
                    "SELECT AVG(score) AS avg_score FROM assessment_attempts WHERE student_id = ? AND topic_id = ?",
                    (student_id, topic["id"]),
                ).fetchone()
                avg_score = avg_row["avg_score"]

                if avg_score is not None and float(avg_score) >= float(skill["target_mastery"]):
                    continue

                task_type = "learn" if avg_score is None else "practice"
                if (topic["id"], task_type) in pending_topic_types:
                    continue

                dur = min(30, max(15, daily_budget - allocated_minutes))
                if avg_score is None:
                    title = f"Build Baseline in {topic['name']}"
                    reason = f"Aligned with your {student['target_role']} goal ({student['experience_level']} level)."
                else:
                    title = f"Advance {topic['name']} toward {skill['target_mastery']}% target"
                    reason = f"Current mastery {round(float(avg_score), 1)}% is below target {skill['target_mastery']}%."

                cur = db.execute(
                    """
                    INSERT INTO adaptive_routines (
                        student_id, topic_id, scheduled_date, task_title,
                        task_type, duration_min, priority, status, reason
                    )
                    VALUES (?, ?, ?, ?, ?, ?, 2, 'pending', ?)
                    """,
                    (student_id, topic["id"], today, title, task_type, dur, reason),
                )
                task_id = cur.lastrowid
                db.execute(
                    "INSERT INTO task_history (student_id, task_id, reminder_sent_at, completion_status) VALUES (?, ?, CURRENT_TIMESTAMP, 'pending')",
                    (student_id, task_id),
                )
                allocated_minutes += dur
                pending_topic_types.add((topic["id"], task_type))
                created_tasks.append({"task_id": task_id, "task_title": title, "duration_min": dur})

            db.commit()
            routine = self.get_student_routine(student_id)
            return {
                "success": True,
                "message": (
                    f"Added {len(created_tasks)} personalized task(s) for {student['target_role']}."
                    if created_tasks
                    else "Your daily routine already covers your priority study budget."
                ),
                "created_count": len(created_tasks),
                **routine,
            }
        except Exception:
            db.rollback()
            raise

    def get_student_routine(self, student_id: int) -> dict:
        """Retrieves personalized learning tasks for a student with task history."""
        db = get_db_connection()

        rows = db.execute(
            """
            SELECT
                ar.id,
                ar.scheduled_date,
                ar.task_title,
                ar.task_type,
                ar.duration_min,
                ar.priority,
                ar.status,
                ar.reason,
                t.name AS topic_name,
                th.reminder_sent_at,
                th.completion_status,
                th.completed_at
            FROM adaptive_routines ar
            LEFT JOIN topics t ON ar.topic_id = t.id
            LEFT JOIN task_history th
                ON ar.id = th.task_id AND ar.student_id = th.student_id
            WHERE ar.student_id = ?
            ORDER BY
                CASE WHEN ar.status = 'pending' THEN 0 ELSE 1 END,
                ar.scheduled_date DESC,
                ar.priority ASC,
                ar.id DESC
            """,
            (student_id,),
        ).fetchall()

        tasks = []
        for row in rows:
            d = dict(row)
            for dt_key in ("reminder_sent_at", "completed_at"):
                if hasattr(d.get(dt_key), "isoformat"):
                    d[dt_key] = d[dt_key].isoformat()
            tasks.append(d)

        pending_count = sum(1 for task in tasks if task["status"] == "pending")
        completed_count = sum(1 for task in tasks if task["status"] == "completed")

        return {
            "tasks": tasks,
            "pending_count": pending_count,
            "completed_count": completed_count,
        }

    def complete_task(self, student_id: int, task_id: int) -> dict:
        """
        Completes a task, updates task_history, logs a study_session,
        recalculates streak, and refreshes the central behaviour profile.
        """
        db = get_db_connection()

        try:
            task = db.execute(
                """
                SELECT id, status, duration_min, task_title
                FROM adaptive_routines
                WHERE id = ? AND student_id = ?
                """,
                (task_id, student_id),
            ).fetchone()

            if not task:
                return {"success": False, "message": "Task not found for this student."}

            if task["status"] == "completed":
                return {
                    "success": True,
                    "message": "Task is already completed.",
                    "task_id": task_id,
                }

            db.execute(
                "UPDATE adaptive_routines SET status = 'completed' WHERE id = ? AND student_id = ?",
                (task_id, student_id),
            )

            history = db.execute(
                """
                UPDATE task_history
                SET completion_status = 'completed',
                    completed_at = CURRENT_TIMESTAMP
                WHERE task_id = ? AND student_id = ?
                """,
                (task_id, student_id),
            )

            if history.rowcount == 0:
                db.execute(
                    """
                    INSERT INTO task_history (student_id, task_id, completion_status, completed_at)
                    VALUES (?, ?, 'completed', CURRENT_TIMESTAMP)
                    """,
                    (student_id, task_id),
                )

            today = date.today().isoformat()
            duration = task["duration_min"] or 0

            db.execute(
                """
                INSERT INTO study_sessions (
                    student_id, session_date, minutes_studied,
                    tasks_completed, focus_rating, notes
                )
                VALUES (?, ?, ?, 1, 4, ?)
                """,
                (student_id, today, duration, f"Completed task #{task_id}: {task['task_title']}"),
            )

            rows = db.execute(
                """
                SELECT DISTINCT session_date
                FROM study_sessions
                WHERE student_id = ?
                ORDER BY session_date DESC
                """,
                (student_id,),
            ).fetchall()

            study_dates = {date.fromisoformat(str(row["session_date"])) for row in rows}
            current_day = date.today()
            yesterday = current_day - timedelta(days=1)

            if current_day in study_dates:
                check_day = current_day
            elif yesterday in study_dates:
                check_day = yesterday
            else:
                check_day = None

            streak = 0
            while check_day and check_day in study_dates:
                streak += 1
                check_day -= timedelta(days=1)

            db.execute(
                "UPDATE students SET current_streak = ? WHERE id = ?",
                (streak, student_id),
            )

            db.commit()

            # Sync central Learner Behaviour Analysis profile
            from services.behaviour_analyzer import BehaviourAnalyzerService

            BehaviourAnalyzerService().get_or_recompute_profile(student_id)

            return {
                "success": True,
                "message": "Task completed and study session recorded.",
                "task_id": task_id,
                "minutes_studied": duration,
                "tasks_completed": 1,
                "current_streak": streak,
            }

        except Exception:
            db.rollback()
            raise
