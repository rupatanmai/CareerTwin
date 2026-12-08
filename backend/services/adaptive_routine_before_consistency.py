
"""
Feature 2: Adaptive Learning Routine Service.

Schedules personalized study tasks using Learner Behaviour Analysis
and Smart Weakness Detector results.

Also records pending tasks in the shared task_history table
and supports task completion.
"""

from datetime import date

from database.db import get_db_connection


class AdaptiveRoutineService:
    """Manages personalized study routines and task history."""

    def create_weakness_tasks(self, student_id: int) -> dict:
        """
        Create remedial tasks for unresolved weaknesses.
        Prevent duplicate tasks using the weakness log ID.
        """

        db = get_db_connection()

        weaknesses = db.execute(
            """
            SELECT ml.id, ml.topic_id, ml.mistake_detail,
                   ml.severity, t.name AS topic_name
            FROM mistake_logs ml
            JOIN topics t ON t.id = ml.topic_id
            WHERE ml.student_id = ? AND ml.resolved = 0
            ORDER BY ml.created_at ASC
            """,
            (student_id,),
        ).fetchall()

        created_tasks = []

        for weakness in weaknesses:

            marker = f"[weakness_log_id:{weakness['id']}]"

            existing = db.execute(
                """
                SELECT id
                FROM adaptive_routines
                WHERE student_id = ? AND reason LIKE ?
                LIMIT 1
                """,
                (student_id, f"%{marker}%"),
            ).fetchone()

            if existing:
                continue

            severity = (weakness["severity"] or "medium").lower()

            if severity == "high":
                priority = 1
                duration = 35
            elif severity == "low":
                priority = 3
                duration = 20
            else:
                priority = 2
                duration = 25

            detail = weakness["mistake_detail"] or "Review this topic"

            prefix = "Needs improvement in:"

            if detail.startswith(prefix):
                detail = detail[len(prefix):].strip()

            title = f"Practice {weakness['topic_name']}: {detail}"

            reason = (
                "Automatically scheduled from Smart Weakness Detector. "
                f"Severity: {severity}. {marker}"
            )

            cursor = db.execute(
                """
                INSERT INTO adaptive_routines (
                    student_id,
                    topic_id,
                    scheduled_date,
                    task_title,
                    task_type,
                    duration_min,
                    priority,
                    status,
                    reason
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    student_id,
                    weakness["topic_id"],
                    date.today().isoformat(),
                    title,
                    "remedial",
                    duration,
                    priority,
                    "pending",
                    reason,
                ),
            )

            task_id = cursor.lastrowid

            db.execute(
                """
                INSERT INTO task_history (
                    student_id,
                    task_id,
                    completion_status
                )
                VALUES (?, ?, ?)
                """,
                (student_id, task_id, "pending"),
            )

            created_tasks.append({
                "task_id": task_id,
                "weakness_log_id": weakness["id"],
                "topic_name": weakness["topic_name"],
                "task_title": title,
                "priority": priority,
                "duration_min": duration,
            })

        db.commit()

        return {
            "created_count": len(created_tasks),
            "tasks": created_tasks
        }

    def get_student_routine(self, student_id: int) -> dict:
        """Return scheduled routine tasks and task history."""

        db = get_db_connection()

        rows = db.execute(
            """
            SELECT ar.id, ar.scheduled_date, ar.task_title, ar.task_type,
                   ar.duration_min, ar.priority, ar.status, ar.reason,
                   t.name AS topic_name,
                   th.reminder_sent_at, th.completion_status, th.completed_at
            FROM adaptive_routines ar
            JOIN topics t ON ar.topic_id = t.id
            LEFT JOIN task_history th
                ON th.task_id = ar.id
                AND th.student_id = ar.student_id
            WHERE ar.student_id = ?
            ORDER BY ar.scheduled_date ASC, ar.priority ASC
            """,
            (student_id,),
        ).fetchall()

        tasks = [dict(row) for row in rows]

        return {
            "tasks": tasks,
            "pending_count": sum(
                1 for task in tasks
                if task["status"] == "pending"
            ),
            "completed_count": sum(
                1 for task in tasks
                if task["status"] == "completed"
            )
        }

    def complete_task(self, student_id: int, task_id: int) -> dict:
        """
        Mark a student's task as completed.
        Update both adaptive_routines and task_history.
        """

        db = get_db_connection()

        task = db.execute(
            """
            SELECT id, status
            FROM adaptive_routines
            WHERE id = ? AND student_id = ?
            """,
            (task_id, student_id),
        ).fetchone()

        if not task:
            return {
                "success": False,
                "message": "Task not found for this student."
            }

        if task["status"] == "completed":
            return {
                "success": True,
                "message": "Task is already completed.",
                "task_id": task_id
            }

        db.execute(
            """
            UPDATE adaptive_routines
            SET status = 'completed'
            WHERE id = ? AND student_id = ?
            """,
            (task_id, student_id),
        )

        db.execute(
            """
            UPDATE task_history
            SET completion_status = 'completed',
                completed_at = CURRENT_TIMESTAMP
            WHERE task_id = ? AND student_id = ?
            """,
            (task_id, student_id),
        )

        db.commit()

        return {
            "success": True,
            "message": "Task completed successfully.",
            "task_id": task_id
        }
