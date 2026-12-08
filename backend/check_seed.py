
import sqlite3

db = sqlite3.connect("data/careertwin.db")

tables = [
    "topics",
    "assessments",
    "career_roles",
    "students",
    "learner_behaviour_profiles",
    "adaptive_routines",
    "task_history",
    "daily_missions",
    "knowledge_retention"
]

print("CAREERTWIN SEED DATA VERIFICATION")
print("---------------------------------")

for table in tables:
    count = db.execute(
        f"SELECT COUNT(*) FROM {table}"
    ).fetchone()[0]

    print(f"{table}: {count} records")

print("---------------------------------")

students = db.execute(
    "SELECT name, email, target_role FROM students"
).fetchall()

print("\nStudent records:")

for student in students:
    print(student)

db.close()
