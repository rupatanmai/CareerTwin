"""
Database Seeder for CareerTwin.
Safely populates starter topics, practical assessments, career roles,
and a demo beginner student profile if the database is empty.
"""

import json
from datetime import date, timedelta
from database.db import get_db_connection


def seed_initial_data():
    """Insert initial starter records idempotently."""
    db = get_db_connection()

    # Skip seeding if topics already exist
    existing_topics = db.execute("SELECT COUNT(*) AS cnt FROM topics").fetchone()["cnt"]
    if existing_topics > 0:
        return

    # 1. Seed Core Curriculum Topics
    topics = [
        (
            "Python Fundamentals",
            "Programming",
            "Beginner",
            "Backend Developer, AI Engineer, Data Analyst",
            "Variables, loops, functions, lists, dictionaries, and clean Python syntax.",
        ),
        (
            "Data Structures & Algorithms",
            "Computer Science",
            "Intermediate",
            "Full Stack Developer, Software Engineer",
            "Arrays, hash maps, stacks, queues, recursion, sorting, and time complexity.",
        ),
        (
            "SQL & Relational Databases",
            "Databases",
            "Beginner",
            "Backend Developer, Full Stack Developer, Data Analyst",
            "SELECT queries, JOINs, GROUP BY, normalization, and SQLite3 CRUD operations.",
        ),
        (
            "REST APIs with Flask",
            "Backend",
            "Intermediate",
            "Backend Developer, Full Stack Developer",
            "HTTP methods, JSON responses, Flask blueprints, status codes, and Gunicorn deployment.",
        ),
        (
            "React & Modern Frontend",
            "Frontend",
            "Beginner",
            "Frontend Developer, Full Stack Developer",
            "Components, props, state hooks, Tailwind CSS styling, and consuming REST APIs.",
        ),
        (
            "Git, GitHub & System Basics",
            "Developer Tools",
            "Beginner",
            "All Roles",
            "Branching, commits, pull requests, environment variables, and deployment workflows.",
        ),
    ]
    db.executemany(
        """
        INSERT INTO topics (name, category, difficulty, role_relevance, description)
        VALUES (?, ?, ?, ?, ?)
        """,
        topics,
    )

    topic_rows = {
        row["name"]: row["id"]
        for row in db.execute("SELECT id, name FROM topics").fetchall()
    }

    # 2. Seed Starter Practical Skill Assessments
    assessments = [
        (
            topic_rows["Python Fundamentals"],
            "List & Dictionary Frequency Counter",
            "coding",
            "Beginner",
            "Write a Python function `count_topics(items)` that takes a list of topic names and returns a dictionary counting how many times each topic appears.",
            json.dumps(["for loop", "dictionary", "get() or conditional check", "return dict"]),
            json.dumps({"max_score": 100, "criteria": ["correctness", "edge_cases", "readability"]}),
        ),
        (
            topic_rows["SQL & Relational Databases"],
            "Student Progress JOIN Query",
            "practical",
            "Beginner",
            "Write an SQLite query to fetch each student's name and total completed tasks by joining `students` and `task_history` where `completion_status = 'completed'`.",
            json.dumps(["SELECT", "JOIN", "WHERE completion_status", "GROUP BY"]),
            json.dumps({"max_score": 100, "criteria": ["join_logic", "filtering", "aggregation"]}),
        ),
        (
            topic_rows["REST APIs with Flask"],
            "Design a Flask Behaviour Endpoint",
            "scenario",
            "Intermediate",
            "Explain how a Flask GET endpoint returns JSON learner behaviour stats safely with status code 200 and handles a missing student with 404.",
            json.dumps(["@bp.route", "jsonify", "404 handling", "SQLite query"]),
            json.dumps({"max_score": 100, "criteria": ["http_semantics", "flask_pattern", "error_handling"]}),
        ),
        (
            topic_rows["React & Modern Frontend"],
            "React State & API Fetch Flow",
            "scenario",
            "Beginner",
            "Describe how to use `useState` and `useEffect` in React to fetch `/api/health` from Flask and show a loading spinner while waiting.",
            json.dumps(["useState", "useEffect", "async fetch", "loading state"]),
            json.dumps({"max_score": 100, "criteria": ["hooks_usage", "async_handling", "ui_state"]}),
        ),
    ]
    db.executemany(
        """
        INSERT INTO assessments (topic_id, title, assessment_type, difficulty, prompt, expected_concepts_json, rubric_json)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        assessments,
    )

    # 3. Seed Target Career Roles for Placement Assistance
    roles = [
        (
            "Full Stack Developer",
            "Builds end-to-end web applications using React/Tailwind on the frontend and Python/Flask + SQL databases on the backend.",
            json.dumps([
                {"topic": "React & Modern Frontend", "target_mastery": 80},
                {"topic": "REST APIs with Flask", "target_mastery": 80},
                {"topic": "SQL & Relational Databases", "target_mastery": 75},
                {"topic": "Data Structures & Algorithms", "target_mastery": 70},
                {"topic": "Git, GitHub & System Basics", "target_mastery": 75},
            ]),
            75.0,
        ),
        (
            "Backend Python Engineer",
            "Designs scalable REST APIs, database schemas, and AI-powered backend services with Python, Flask, Gunicorn, and SQL.",
            json.dumps([
                {"topic": "Python Fundamentals", "target_mastery": 85},
                {"topic": "REST APIs with Flask", "target_mastery": 85},
                {"topic": "SQL & Relational Databases", "target_mastery": 80},
                {"topic": "Data Structures & Algorithms", "target_mastery": 75},
                {"topic": "Git, GitHub & System Basics", "target_mastery": 75},
            ]),
            78.0,
        ),
        (
            "AI Application Developer",
            "Integrates LLM APIs, embeddings, and vector databases (FAISS/ChromaDB) into production web apps.",
            json.dumps([
                {"topic": "Python Fundamentals", "target_mastery": 85},
                {"topic": "REST APIs with Flask", "target_mastery": 75},
                {"topic": "Data Structures & Algorithms", "target_mastery": 70},
                {"topic": "SQL & Relational Databases", "target_mastery": 70},
                {"topic": "React & Modern Frontend", "target_mastery": 65},
            ]),
            75.0,
        ),
    ]
    db.executemany(
        """
        INSERT INTO career_roles (role_name, description, required_skills_json, avg_readiness_threshold)
        VALUES (?, ?, ?, ?)
        """,
        roles,
    )

    # 4. Seed one demo beginner learner so Dashboard works immediately on first boot
    db.execute(
        """
        INSERT INTO students (name, email, target_role, experience_level, daily_study_minutes, xp, current_streak)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        ("Alex Learner", "alex@careertwin.local", "Full Stack Developer", "Beginner", 60, 120, 3),
    )
    student_id = db.execute("SELECT last_insert_rowid() AS id").fetchone()["id"]

    db.execute(
        """
        INSERT INTO learner_behaviour_profiles (
            student_id, overall_mastery, consistency_score, retention_health,
            learning_pace, dominant_mistake_pattern, weakest_topics_json,
            behaviour_summary, recommended_focus_mode
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            student_id,
            58.0,
            72.0,
            84.0,
            "Steady",
            "Concept clarity in backend API routing",
            json.dumps(["REST APIs with Flask", "Data Structures & Algorithms"]),
            "Consistent beginner with solid SQL & React momentum. Focus next on Flask API routing and DSA basics.",
            "Guided Practice",
        ),
    )

    today_str = date.today().isoformat()
    tomorrow_str = (date.today() + timedelta(days=1)).isoformat()

    # Seed starter adaptive routine task + task_history record
    db.execute(
        """
        INSERT INTO adaptive_routines (student_id, topic_id, scheduled_date, task_title, task_type, duration_min, priority, status, reason)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            student_id,
            topic_rows["REST APIs with Flask"],
            today_str,
            "Practice Flask Blueprints & Status Codes",
            "remedial",
            30,
            1,
            "pending",
            "Flagged as priority focus by Learner Behaviour Analysis.",
        ),
    )
    task_id = db.execute("SELECT last_insert_rowid() AS id").fetchone()["id"]

    db.execute(
        """
        INSERT INTO task_history (student_id, task_id, reminder_sent_at, completion_status)
        VALUES (?, ?, CURRENT_TIMESTAMP, ?)
        """,
        (student_id, task_id, "pending"),
    )

    # Seed starter daily mission
    db.execute(
        """
        INSERT INTO daily_missions (student_id, mission_date, title, description, xp_reward, difficulty, completed)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            student_id,
            today_str,
            "Complete 1 Practical Skill Check",
            "Submit an answer in Practical Skill Assessment to calibrate your Learner Behaviour Profile.",
            50,
            "normal",
            0,
        ),
    )

    # Seed initial retention entry
    db.execute(
        """
        INSERT INTO knowledge_retention (student_id, topic_id, memory_strength, repetition_count, next_review_date)
        VALUES (?, ?, ?, ?, ?)
        """,
        (student_id, topic_rows["Python Fundamentals"], 86.0, 2, tomorrow_str),
    )

    db.commit()
