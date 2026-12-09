"""
Shared SQLite3 Database Connection & Initialization Helper.
All core modules and career services share this single SQLite database (careertwin.db).
Includes safe non-destructive schema migrations so existing records are preserved.
"""

import os
import sqlite3
from pathlib import Path
from flask import current_app, g


def get_db_connection():
    """
    Return a per-request SQLite3 connection stored on Flask's `g` object.
    Enables foreign key constraints, WAL mode, busy timeout, and Row access.
    """
    if "db" not in g:
        db_path = current_app.config["SQLITE_DB_PATH"]
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        conn = sqlite3.connect(
            db_path,
            detect_types=sqlite3.PARSE_DECLTYPES,
            timeout=30.0,
            check_same_thread=False,
        )
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.execute("PRAGMA synchronous = NORMAL;")
        conn.execute("PRAGMA busy_timeout = 10000;")
        g.db = conn
    return g.db


def close_db(e=None):
    """Close the SQLite3 connection when the Flask request finishes."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def _apply_safe_migrations(db):
    """Add new optional columns to existing tables without touching existing rows."""
    existing_cols = {
        row["name"]
        for row in db.execute("PRAGMA table_info(students)").fetchall()
    }
    student_migrations = {
        "academic_details": "TEXT NOT NULL DEFAULT ''",
        "technical_skills_json": "TEXT NOT NULL DEFAULT '[]'",
        "learning_preferences": "TEXT NOT NULL DEFAULT 'Hands-on Practice'",
        "career_interests": "TEXT NOT NULL DEFAULT ''",
        "avatar_url": "TEXT NOT NULL DEFAULT ''",
    }
    for col_name, col_def in student_migrations.items():
        if col_name not in existing_cols:
            db.execute(f"ALTER TABLE students ADD COLUMN {col_name} {col_def}")


def init_db():
    """Initialize all tables in careertwin.db from schema.sql and run safe migrations."""
    db = get_db_connection()
    schema_path = Path(__file__).resolve().parent / "schema.sql"
    with open(schema_path, "r", encoding="utf-8") as f:
        db.executescript(f.read())
    _apply_safe_migrations(db)
    db.commit()
