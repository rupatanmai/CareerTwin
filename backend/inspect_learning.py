
from app import create_app
from database.db import get_db_connection

app = create_app()

with app.app_context():
    db = get_db_connection()

    print("\n--- UNRESOLVED WEAKNESSES ---")
    rows = db.execute("""
        SELECT ml.id, ml.student_id, ml.topic_id,
               t.name AS topic_name,
               ml.mistake_detail, ml.severity, ml.resolved
        FROM mistake_logs ml
        JOIN topics t ON t.id = ml.topic_id
        WHERE ml.resolved = 0
    """).fetchall()

    for row in rows:
        print(dict(row))

    print("\n--- EXISTING ADAPTIVE TASKS ---")
    rows = db.execute("""
        SELECT id, student_id, topic_id, scheduled_date,
               task_title, task_type, duration_min,
               priority, status, reason
        FROM adaptive_routines
    """).fetchall()

    for row in rows:
        print(dict(row))

    print("\n--- TASK HISTORY ---")
    rows = db.execute("""
        SELECT * FROM task_history
    """).fetchall()

    for row in rows:
        print(dict(row))
