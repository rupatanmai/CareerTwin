"""
Learning Resource Reading & Understanding Tracker Service.
Tracks resource opens, visits, bounded active reading sessions (anti-idle & multi-tab safe),
explicit completion confirmations, and topic-based verification quizzes.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import json
import re

from ai.faiss_store import FAISSStore
from ai.groq_client import GroqClient
from database.db import get_db_connection


class ResourceTrackerService:
    """Manages learning resource progress, reading sessions, and knowledge verification quizzes."""

    PASSING_THRESHOLD = 70.0
    MAX_PING_STEP_SEC = 60  # Cap active seconds credited per heartbeat ping
    STALE_SESSION_SEC = 300  # Auto-close reading sessions inactive for >5 min

    # Canonical resource catalog matching CareerPlacementService.RESOURCE_MAP
    RESOURCE_CATALOG = [
        {
            "resource_id": "python-official-tutorial",
            "topic": "Python Fundamentals",
            "title": "Python Official Tutorial",
            "url": "https://docs.python.org/3/tutorial/",
            "resource_type": "Documentation",
        },
        {
            "resource_id": "python-w3schools",
            "topic": "Python Fundamentals",
            "title": "W3Schools Python",
            "url": "https://www.w3schools.com/python/",
            "resource_type": "Tutorial",
        },
        {
            "resource_id": "dsa-geeksforgeeks",
            "topic": "Data Structures & Algorithms",
            "title": "GeeksforGeeks DSA",
            "url": "https://www.geeksforgeeks.org/data-structures/",
            "resource_type": "Tutorial",
        },
        {
            "resource_id": "dsa-leetcode",
            "topic": "Data Structures & Algorithms",
            "title": "LeetCode Practice",
            "url": "https://leetcode.com/problemset/",
            "resource_type": "Practice",
        },
        {
            "resource_id": "sql-w3schools",
            "topic": "SQL & Relational Databases",
            "title": "W3Schools SQL",
            "url": "https://www.w3schools.com/sql/",
            "resource_type": "Tutorial",
        },
        {
            "resource_id": "sql-sqlite-docs",
            "topic": "SQL & Relational Databases",
            "title": "SQLite Documentation",
            "url": "https://www.sqlite.org/docs.html",
            "resource_type": "Documentation",
        },
        {
            "resource_id": "flask-docs",
            "topic": "REST APIs with Flask",
            "title": "Flask Documentation",
            "url": "https://flask.palletsprojects.com/",
            "resource_type": "Documentation",
        },
        {
            "resource_id": "flask-restful-docs",
            "topic": "REST APIs with Flask",
            "title": "Flask RESTful Documentation",
            "url": "https://flask-restful.readthedocs.io/",
            "resource_type": "Documentation",
        },
        {
            "resource_id": "react-official-docs",
            "topic": "React & Modern Frontend",
            "title": "React Official Documentation",
            "url": "https://react.dev/learn",
            "resource_type": "Documentation",
        },
        {
            "resource_id": "tailwind-css-docs",
            "topic": "React & Modern Frontend",
            "title": "Tailwind CSS Documentation",
            "url": "https://tailwindcss.com/docs",
            "resource_type": "Documentation",
        },
        {
            "resource_id": "git-official-docs",
            "topic": "Git, GitHub & System Basics",
            "title": "Git Documentation",
            "url": "https://git-scm.com/doc",
            "resource_type": "Documentation",
        },
        {
            "resource_id": "github-skills",
            "topic": "Git, GitHub & System Basics",
            "title": "GitHub Skills",
            "url": "https://skills.github.com/",
            "resource_type": "Interactive Course",
        },
    ]

    TOPIC_QUIZ_BANK = {
        "Python Fundamentals": [
            {
                "question": "Which dictionary method safely returns a default value when a key does not exist without raising KeyError?",
                "options": ["dict.find()", "dict.get(key, default)", "dict.fetch()", "dict.lookup()"],
                "correct_index": 1,
                "explanation": "dict.get(key, default) returns the default value if key is missing instead of raising KeyError.",
            },
            {
                "question": "What is the time complexity of looking up a key in a Python dictionary on average?",
                "options": ["O(n)", "O(n log n)", "O(1)", "O(n^2)"],
                "correct_index": 2,
                "explanation": "Python dictionaries use hash tables, providing O(1) average lookup time.",
            },
            {
                "question": "Which keyword sends a computed value back from a Python function to its caller?",
                "options": ["yield_back", "output", "return", "export"],
                "correct_index": 2,
                "explanation": "The `return` statement exits a function and passes the resulting value back to the caller.",
            },
        ],
        "Data Structures & Algorithms": [
            {
                "question": "Which data structure lets you solve the Two Sum problem in O(n) single-pass time?",
                "options": ["Hash Map / Dictionary", "Singly Linked List", "Binary Tree", "Bubble Sort Array"],
                "correct_index": 0,
                "explanation": "Storing visited values in a hash map allows O(1) complement lookups per element.",
            },
            {
                "question": "Which Big-O complexity describes binary search on a sorted list of size n?",
                "options": ["O(1)", "O(log n)", "O(n)", "O(n^2)"],
                "correct_index": 1,
                "explanation": "Binary search halves the remaining search space on each comparison, giving O(log n).",
            },
            {
                "question": "Which data structure follows Last-In, First-Out (LIFO) ordering?",
                "options": ["Queue", "Stack", "Hash Set", "Graph"],
                "correct_index": 1,
                "explanation": "A Stack pushes and pops from the top, following LIFO order.",
            },
        ],
        "SQL & Relational Databases": [
            {
                "question": "Which SQL clause filters rows BEFORE grouping with GROUP BY?",
                "options": ["HAVING", "ORDER BY", "WHERE", "LIMIT"],
                "correct_index": 2,
                "explanation": "WHERE filters individual rows prior to aggregation, whereas HAVING filters aggregated groups.",
            },
            {
                "question": "Why should `PRAGMA foreign_keys = ON;` be enabled on SQLite connections?",
                "options": [
                    "To speed up SELECT queries",
                    "Because SQLite disables foreign key enforcement by default",
                    "To encrypt database files",
                    "To convert SQLite into PostgreSQL",
                ],
                "correct_index": 1,
                "explanation": "SQLite requires PRAGMA foreign_keys = ON per connection to enforce referential integrity.",
            },
            {
                "question": "Which JOIN returns all rows from the left table and matching rows from the right table?",
                "options": ["INNER JOIN", "CROSS JOIN", "LEFT JOIN", "SELF JOIN"],
                "correct_index": 2,
                "explanation": "LEFT JOIN keeps every row from the left table even when no match exists on the right.",
            },
        ],
        "REST APIs with Flask": [
            {
                "question": "Which HTTP status code should a Flask REST endpoint return when a requested student ID does not exist?",
                "options": ["200 OK", "201 Created", "404 Not Found", "500 Internal Server Error"],
                "correct_index": 2,
                "explanation": "404 Not Found accurately communicates that the requested resource does not exist.",
            },
            {
                "question": "Why is Gunicorn used in front of Flask in production?",
                "options": [
                    "To compile React JSX",
                    "To run multiple concurrent WSGI worker processes reliably",
                    "To replace SQLite",
                    "To generate CSS styles",
                ],
                "correct_index": 1,
                "explanation": "Flask's built-in server is for local development; Gunicorn manages concurrent WSGI workers in production.",
            },
            {
                "question": "Which Flask feature lets you organize routes into modular groups like auth, learning, and career?",
                "options": ["Blueprints", "Jinja Filters", "Virtualenvs", "Middleware Chains"],
                "correct_index": 0,
                "explanation": "Flask Blueprints split large applications into clean, reusable route modules.",
            },
        ],
        "React & Modern Frontend": [
            {
                "question": "Which React hook is used to perform side effects like fetching API data after rendering?",
                "options": ["useMemo", "useEffect", "useRef", "useId"],
                "correct_index": 1,
                "explanation": "useEffect runs side effects such as async fetch calls when components mount or dependencies change.",
            },
            {
                "question": "Why should async API calls in React wrap state updates in try/catch/finally?",
                "options": [
                    "To disable Tailwind CSS",
                    "To stop loading spinners cleanly and display user-friendly errors if a request fails",
                    "To store API keys in localStorage",
                    "To bypass CORS",
                ],
                "correct_index": 1,
                "explanation": "Using try/catch/finally ensures loading states always clear and errors are surfaced gracefully.",
            },
            {
                "question": "What does `useState` return in a React functional component?",
                "options": [
                    "A promise and a router",
                    "The current state value and a setter function",
                    "Only a read-only constant",
                    "A DOM element reference",
                ],
                "correct_index": 1,
                "explanation": "useState returns a 2-element array: [currentValue, setValue].",
            },
        ],
        "Git, GitHub & System Basics": [
            {
                "question": "Where should sensitive credentials like GROQ_API_KEY be stored?",
                "options": [
                    "Committed in frontend/src/api/client.js",
                    "Hardcoded in README.md",
                    "In a gitignored backend .env file / server environment variables",
                    "In browser localStorage",
                ],
                "correct_index": 2,
                "explanation": "API keys belong strictly in backend environment variables excluded from Git via .gitignore.",
            },
            {
                "question": "What is the purpose of `.gitignore` in a GitHub repository?",
                "options": [
                    "To delete local files automatically",
                    "To prevent secrets, node_modules, venv, and local DBs from being tracked or committed",
                    "To merge pull requests faster",
                    "To deploy directly to Vercel",
                ],
                "correct_index": 1,
                "explanation": ".gitignore keeps sensitive .env files, dependency folders, and local runtime files out of Git history.",
            },
            {
                "question": "Why create feature branches in Git instead of committing unfinished experiments directly to main?",
                "options": [
                    "To isolate work, test safely, and review changes via pull requests",
                    "Because main cannot hold Python files",
                    "To avoid installing dependencies",
                    "To speed up CPU clock speed",
                ],
                "correct_index": 0,
                "explanation": "Feature branches keep the main branch stable while changes are built and verified.",
            },
        ],
    }

    @staticmethod
    def _utc_now() -> datetime:
        return datetime.now(timezone.utc)

    @staticmethod
    def _fmt_dt(dt: datetime) -> str:
        return dt.strftime("%Y-%m-%d %H:%M:%S")

    @staticmethod
    def _parse_dt(value) -> datetime | None:
        if not value:
            return None
        if isinstance(value, datetime):
            return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
        text = str(value).strip()
        try:
            parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
            return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
        except ValueError:
            pass
        cleaned = text.replace("T", " ").replace("Z", "")
        for fmt in ("%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%d %H:%M:%S"):
            try:
                return datetime.strptime(cleaned[:26], fmt).replace(tzinfo=timezone.utc)
            except ValueError:
                continue
        return None

    @classmethod
    def get_resource_meta(cls, resource_id: str) -> dict | None:
        for item in cls.RESOURCE_CATALOG:
            if item["resource_id"] == resource_id:
                return dict(item)
        return None

    @classmethod
    def get_resources_for_topic(cls, topic_name: str) -> list[dict]:
        return [
            dict(item)
            for item in cls.RESOURCE_CATALOG
            if item["topic"].lower() == (topic_name or "").lower()
        ]

    def _require_student(self, db, student_id: int):
        row = db.execute("SELECT id FROM students WHERE id = ?", (student_id,)).fetchone()
        if not row:
            raise ValueError(f"Student with ID {student_id} was not found.")

    def _close_stale_sessions(self, db, student_id: int):
        cutoff = self._fmt_dt(self._utc_now() - timedelta(seconds=self.STALE_SESSION_SEC))
        db.execute(
            """
            UPDATE resource_reading_sessions
            SET is_active = 0,
                ended_at = COALESCE(ended_at, last_ping_at)
            WHERE student_id = ? AND is_active = 1 AND last_ping_at < ?
            """,
            (student_id, cutoff),
        )

    # --------------------------------------------------
    # 1. OPEN RESOURCE & START READING SESSION
    # --------------------------------------------------

    def open_resource(self, student_id: int, resource_id: str, tab_id: str = "default") -> dict:
        meta = self.get_resource_meta(resource_id)
        if not meta:
            raise ValueError(f"Resource '{resource_id}' was not found.")

        db = get_db_connection()
        self._require_student(db, student_id)
        self._close_stale_sessions(db, student_id)

        now_str = self._fmt_dt(self._utc_now())
        clean_tab = (tab_id or "default")[:64]

        existing = db.execute(
            "SELECT * FROM resource_progress WHERE student_id = ? AND resource_id = ?",
            (student_id, resource_id),
        ).fetchone()

        if existing:
            # Never downgrade Completed or Quiz Passed; never mark Completed just by opening!
            new_status = (
                "Opened" if existing["status"] == "Not Started" else existing["status"]
            )
            db.execute(
                """
                UPDATE resource_progress
                SET first_opened_at = COALESCE(first_opened_at, ?),
                    last_accessed_at = ?,
                    visit_count = visit_count + 1,
                    status = ?,
                    updated_at = ?
                WHERE id = ?
                """,
                (now_str, now_str, new_status, now_str, existing["id"]),
            )
        else:
            db.execute(
                """
                INSERT INTO resource_progress (
                    student_id, resource_id, resource_title, resource_url,
                    topic_name, first_opened_at, last_accessed_at,
                    total_time_seconds, visit_count, status, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, 0, 1, 'Opened', ?)
                """,
                (
                    student_id,
                    meta["resource_id"],
                    meta["title"],
                    meta["url"],
                    meta["topic"],
                    now_str,
                    now_str,
                    now_str,
                ),
            )

        # Close any existing active session for this exact tab so reopening doesn't duplicate sessions
        db.execute(
            """
            UPDATE resource_reading_sessions
            SET is_active = 0, ended_at = ?
            WHERE student_id = ? AND resource_id = ? AND tab_id = ? AND is_active = 1
            """,
            (now_str, student_id, resource_id, clean_tab),
        )

        cursor = db.execute(
            """
            INSERT INTO resource_reading_sessions (
                student_id, resource_id, tab_id, started_at, last_ping_at, active_seconds, is_active
            )
            VALUES (?, ?, ?, ?, ?, 0, 1)
            """,
            (student_id, resource_id, clean_tab, now_str, now_str),
        )
        session_id = cursor.lastrowid
        db.commit()

        progress = db.execute(
            "SELECT * FROM resource_progress WHERE student_id = ? AND resource_id = ?",
            (student_id, resource_id),
        ).fetchone()

        return {
            "success": True,
            "session_id": session_id,
            "resource": self._serialize_progress(progress, meta),
        }

    # --------------------------------------------------
    # 2. PING & CLOSE READING SESSION (ACTIVE TIME ONLY)
    # --------------------------------------------------

    def ping_reading_session(
        self,
        student_id: int,
        resource_id: str,
        session_id: int | None = None,
        tab_id: str = "default",
        is_tab_visible: bool = True,
    ) -> dict:
        meta = self.get_resource_meta(resource_id)
        if not meta:
            raise ValueError(f"Resource '{resource_id}' was not found.")

        db = get_db_connection()
        self._require_student(db, student_id)
        now = self._utc_now()
        now_str = self._fmt_dt(now)
        clean_tab = (tab_id or "default")[:64]

        if session_id is not None:
            session = db.execute(
                """
                SELECT * FROM resource_reading_sessions
                WHERE id = ? AND student_id = ? AND resource_id = ? AND is_active = 1
                """,
                (session_id, student_id, resource_id),
            ).fetchone()
        else:
            session = db.execute(
                """
                SELECT * FROM resource_reading_sessions
                WHERE student_id = ? AND resource_id = ? AND tab_id = ? AND is_active = 1
                ORDER BY id DESC LIMIT 1
                """,
                (student_id, resource_id, clean_tab),
            ).fetchone()

        if not session:
            return {"success": False, "message": "No active reading session found."}

        last_ping = self._parse_dt(session["last_ping_at"]) or now
        raw_delta = max(0, int((now - last_ping).total_seconds()))

        # Prevent idle-tab inflation & duplicate multi-tab counting
        credited = 0
        if is_tab_visible:
            credited = min(raw_delta, self.MAX_PING_STEP_SEC)
            # Check if another tab already credited this resource within the last 10 seconds
            recent_other = db.execute(
                """
                SELECT id FROM resource_reading_sessions
                WHERE student_id = ? AND resource_id = ? AND id != ?
                  AND is_active = 1 AND last_ping_at >= ?
                LIMIT 1
                """,
                (
                    student_id,
                    resource_id,
                    session["id"],
                    self._fmt_dt(now - timedelta(seconds=10)),
                ),
            ).fetchone()
            if recent_other:
                credited = 0

        db.execute(
            """
            UPDATE resource_reading_sessions
            SET last_ping_at = ?,
                active_seconds = active_seconds + ?
            WHERE id = ?
            """,
            (now_str, credited, session["id"]),
        )

        progress = db.execute(
            "SELECT * FROM resource_progress WHERE student_id = ? AND resource_id = ?",
            (student_id, resource_id),
        ).fetchone()

        if progress:
            new_total = int(progress["total_time_seconds"] or 0) + credited
            new_status = progress["status"]
            if new_status == "Opened" and new_total >= 15:
                new_status = "In Progress"
            db.execute(
                """
                UPDATE resource_progress
                SET total_time_seconds = ?,
                    last_accessed_at = ?,
                    status = ?,
                    updated_at = ?
                WHERE id = ?
                """,
                (new_total, now_str, new_status, now_str, progress["id"]),
            )

        db.commit()

        updated_progress = db.execute(
            "SELECT * FROM resource_progress WHERE student_id = ? AND resource_id = ?",
            (student_id, resource_id),
        ).fetchone()
        return {
            "success": True,
            "credited_seconds": credited,
            "session_id": session["id"],
            "resource": self._serialize_progress(updated_progress, meta),
        }

    def close_reading_session(
        self,
        student_id: int,
        resource_id: str,
        session_id: int | None = None,
        tab_id: str = "default",
        is_tab_visible: bool = True,
    ) -> dict:
        meta = self.get_resource_meta(resource_id)
        if not meta:
            raise ValueError(f"Resource '{resource_id}' was not found.")

        db = get_db_connection()
        self._require_student(db, student_id)

        # Credit final active delta before closing
        ping_res = self.ping_reading_session(
            student_id=student_id,
            resource_id=resource_id,
            session_id=session_id,
            tab_id=tab_id,
            is_tab_visible=is_tab_visible,
        )

        now_str = self._fmt_dt(self._utc_now())
        if session_id is not None:
            db.execute(
                """
                UPDATE resource_reading_sessions
                SET is_active = 0, ended_at = ?
                WHERE id = ? AND student_id = ? AND is_active = 1
                """,
                (now_str, session_id, student_id),
            )
        else:
            db.execute(
                """
                UPDATE resource_reading_sessions
                SET is_active = 0, ended_at = ?
                WHERE student_id = ? AND resource_id = ? AND tab_id = ? AND is_active = 1
                """,
                (now_str, student_id, resource_id, (tab_id or "default")[:64]),
            )
        db.commit()

        progress = db.execute(
            "SELECT * FROM resource_progress WHERE student_id = ? AND resource_id = ?",
            (student_id, resource_id),
        ).fetchone()

        return {
            "success": True,
            "credited_seconds": ping_res.get("credited_seconds", 0),
            "resource": self._serialize_progress(progress, meta),
        }

    # --------------------------------------------------
    # 3. EXPLICIT STUDENT COMPLETION CONFIRMATION
    # --------------------------------------------------

    def mark_resource_completed(self, student_id: int, resource_id: str) -> dict:
        meta = self.get_resource_meta(resource_id)
        if not meta:
            raise ValueError(f"Resource '{resource_id}' was not found.")

        db = get_db_connection()
        self._require_student(db, student_id)
        now_str = self._fmt_dt(self._utc_now())

        progress = db.execute(
            "SELECT * FROM resource_progress WHERE student_id = ? AND resource_id = ?",
            (student_id, resource_id),
        ).fetchone()

        if not progress or int(progress["visit_count"] or 0) < 1:
            return {
                "success": False,
                "message": "Open and study the resource before marking it completed.",
            }

        new_status = "Quiz Passed" if progress["quiz_passed"] else "Completed"
        db.execute(
            """
            UPDATE resource_progress
            SET status = ?,
                completed_at = COALESCE(completed_at, ?),
                updated_at = ?
            WHERE id = ?
            """,
            (new_status, now_str, now_str, progress["id"]),
        )
        db.commit()

        updated = db.execute(
            "SELECT * FROM resource_progress WHERE id = ?",
            (progress["id"],),
        ).fetchone()
        return {
            "success": True,
            "message": f"Marked '{meta['title']}' as {new_status}. Take the verification quiz to earn Quiz Passed!",
            "resource": self._serialize_progress(updated, meta),
        }

    # --------------------------------------------------
    # 4. KNOWLEDGE VERIFICATION QUIZZES (GROQ + FALLBACK)
    # --------------------------------------------------

    def generate_resource_quiz(self, student_id: int, resource_id: str) -> dict:
        meta = self.get_resource_meta(resource_id)
        if not meta:
            raise ValueError(f"Resource '{resource_id}' was not found.")

        db = get_db_connection()
        self._require_student(db, student_id)

        topic = meta["topic"]
        questions = list(self.TOPIC_QUIZ_BANK.get(topic, self.TOPIC_QUIZ_BANK["Python Fundamentals"]))
        generation_method = "rule_based_fallback"

        # Pull FAISS notes for grounded question generation
        faiss_notes = []
        try:
            faiss_notes = FAISSStore().search(topic, top_k=2, topic=topic)
        except Exception:
            pass

        try:
            ai = GroqClient()
            if ai.is_configured():
                system_prompt = (
                    "You are CareerTwin, a technical learning verifier. "
                    "Create exactly 3 clear beginner-to-intermediate multiple-choice questions "
                    "to verify understanding of the resource topic. Return ONLY valid JSON."
                )
                user_prompt = (
                    f"Resource: {meta['title']}\nTopic: {topic}\n"
                    f"Context notes: {json.dumps([n.get('content') for n in faiss_notes])}\n\n"
                    "Return ONLY a JSON array of 3 objects. Each object MUST have:\n"
                    "- question (string)\n"
                    "- options (array of exactly 4 concise strings)\n"
                    "- correct_index (integer 0, 1, 2, or 3)\n"
                    "- explanation (concise 1-sentence string)"
                )
                raw = ai.generate_response(system_prompt, user_prompt, max_tokens=1200)
                cleaned = re.sub(r"```(?:json)?|```", "", raw, flags=re.IGNORECASE).strip()
                try:
                    parsed = json.loads(cleaned)
                except json.JSONDecodeError:
                    s, e = cleaned.find("["), cleaned.rfind("]")
                    if s != -1 and e > s:
                        parsed = json.loads(cleaned[s : e + 1])
                    else:
                        raise

                valid = (
                    isinstance(parsed, list)
                    and len(parsed) >= 3
                    and all(
                        isinstance(q, dict)
                        and isinstance(q.get("question"), str)
                        and bool(q["question"].strip())
                        and isinstance(q.get("options"), list)
                        and len(q["options"]) == 4
                        and isinstance(q.get("correct_index"), int)
                        and 0 <= q["correct_index"] <= 3
                        for q in parsed[:3]
                    )
                )
                if valid:
                    questions = [
                        {
                            "question": q["question"].strip(),
                            "options": [str(opt) for opt in q["options"]],
                            "correct_index": q["correct_index"],
                            "explanation": str(q.get("explanation") or "Review the core topic concept."),
                        }
                        for q in parsed[:3]
                    ]
                    generation_method = "groq_ai"
        except Exception as err:
            print("Resource quiz AI fallback:", err)

        cursor = db.execute(
            """
            INSERT INTO resource_quizzes (student_id, resource_id, topic_name, questions_json, generation_method)
            VALUES (?, ?, ?, ?, ?)
            """,
            (student_id, resource_id, topic, json.dumps(questions), generation_method),
        )
        quiz_id = cursor.lastrowid
        db.commit()

        # Strip answer keys before sending to frontend!
        public_questions = [
            {
                "index": idx,
                "question": q["question"],
                "options": q["options"],
            }
            for idx, q in enumerate(questions)
        ]

        return {
            "success": True,
            "quiz_id": quiz_id,
            "resource_id": resource_id,
            "resource_title": meta["title"],
            "topic": topic,
            "passing_threshold": self.PASSING_THRESHOLD,
            "generation_method": generation_method,
            "questions": public_questions,
        }

    def submit_resource_quiz(
        self, student_id: int, resource_id: str, quiz_id: int, answers: list
    ) -> dict:
        meta = self.get_resource_meta(resource_id)
        if not meta:
            raise ValueError(f"Resource '{resource_id}' was not found.")

        db = get_db_connection()
        self._require_student(db, student_id)

        quiz = db.execute(
            """
            SELECT * FROM resource_quizzes
            WHERE id = ? AND student_id = ? AND resource_id = ?
            """,
            (quiz_id, student_id, resource_id),
        ).fetchone()
        if not quiz:
            raise ValueError("Quiz not found for this student and resource.")

        questions = json.loads(quiz["questions_json"])
        if not isinstance(answers, list) or len(answers) != len(questions):
            raise ValueError(f"Please answer all {len(questions)} questions.")

        correct_count = 0
        detailed_results = []
        for idx, q in enumerate(questions):
            chosen = answers[idx]
            if not isinstance(chosen, int) or isinstance(chosen, bool) or chosen < 0 or chosen >= len(q["options"]):
                raise ValueError(f"Invalid answer choice for question {idx + 1}.")
            is_correct = chosen == q["correct_index"]
            if is_correct:
                correct_count += 1
            detailed_results.append(
                {
                    "index": idx,
                    "question": q["question"],
                    "chosen_index": chosen,
                    "correct_index": q["correct_index"],
                    "is_correct": is_correct,
                    "explanation": q.get("explanation", ""),
                }
            )

        score = round((correct_count / len(questions)) * 100.0, 1)
        passed = score >= self.PASSING_THRESHOLD

        db.execute(
            """
            INSERT INTO resource_quiz_attempts (
                student_id, quiz_id, resource_id, topic_name,
                answers_json, results_json, score, passing_threshold, passed
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                student_id,
                quiz_id,
                resource_id,
                meta["topic"],
                json.dumps(answers),
                json.dumps(detailed_results),
                score,
                self.PASSING_THRESHOLD,
                1 if passed else 0,
            ),
        )

        now_str = self._fmt_dt(self._utc_now())
        existing = db.execute(
            "SELECT * FROM resource_progress WHERE student_id = ? AND resource_id = ?",
            (student_id, resource_id),
        ).fetchone()

        if existing:
            if passed:
                new_status = "Quiz Passed"
                new_passed = 1
                completed_at = existing["completed_at"] or now_str
            else:
                new_status = (
                    "Quiz Passed"
                    if existing["quiz_passed"]
                    else ("Completed" if existing["status"] == "Completed" else "In Progress")
                )
                new_passed = int(existing["quiz_passed"] or 0)
                completed_at = existing["completed_at"]

            best_score = max(
                float(existing["latest_quiz_score"] or 0.0), score
            ) if existing["quiz_passed"] else score

            db.execute(
                """
                UPDATE resource_progress
                SET status = ?,
                    latest_quiz_score = ?,
                    quiz_passed = ?,
                    completed_at = ?,
                    last_accessed_at = ?,
                    updated_at = ?
                WHERE id = ?
                """,
                (
                    new_status,
                    best_score if existing["quiz_passed"] and not passed else score,
                    new_passed,
                    completed_at,
                    now_str,
                    now_str,
                    existing["id"],
                ),
            )
        else:
            db.execute(
                """
                INSERT INTO resource_progress (
                    student_id, resource_id, resource_title, resource_url,
                    topic_name, first_opened_at, last_accessed_at,
                    total_time_seconds, visit_count, status, completed_at,
                    latest_quiz_score, quiz_passed, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, 0, 1, ?, ?, ?, ?, ?)
                """,
                (
                    student_id,
                    meta["resource_id"],
                    meta["title"],
                    meta["url"],
                    meta["topic"],
                    now_str,
                    now_str,
                    "Quiz Passed" if passed else "In Progress",
                    now_str if passed else None,
                    score,
                    1 if passed else 0,
                    now_str,
                ),
            )

        # Integration WITHOUT falsely increasing skill mastery:
        # When passed, enroll/reinforce spaced-repetition retention for the topic!
        if passed:
            topic_row = db.execute(
                "SELECT id FROM topics WHERE LOWER(name) = LOWER(?) LIMIT 1",
                (meta["topic"],),
            ).fetchone()
            if topic_row:
                ret = db.execute(
                    "SELECT id, memory_strength FROM knowledge_retention WHERE student_id = ? AND topic_id = ?",
                    (student_id, topic_row["id"]),
                ).fetchone()
                if not ret:
                    db.execute(
                        """
                        INSERT INTO knowledge_retention
                            (student_id, topic_id, memory_strength, repetition_count, next_review_date)
                        VALUES (?, ?, 75.0, 1, ?)
                        """,
                        (student_id, topic_row["id"], (date.today() + timedelta(days=3)).isoformat()),
                    )
                else:
                    boosted = min(100.0, float(ret["memory_strength"]) + 5.0)
                    db.execute(
                        "UPDATE knowledge_retention SET memory_strength = ?, last_reviewed_at = CURRENT_TIMESTAMP WHERE id = ?",
                        (boosted, ret["id"]),
                    )

        db.commit()

        updated_progress = db.execute(
            "SELECT * FROM resource_progress WHERE student_id = ? AND resource_id = ?",
            (student_id, resource_id),
        ).fetchone()

        return {
            "success": True,
            "score": score,
            "correct_count": correct_count,
            "total_questions": len(questions),
            "passing_threshold": self.PASSING_THRESHOLD,
            "passed": passed,
            "results": detailed_results,
            "resource": self._serialize_progress(updated_progress, meta),
            "message": (
                f"Quiz passed with {score}%! Resource status updated to Quiz Passed."
                if passed
                else f"Scored {score}% (passing threshold is {self.PASSING_THRESHOLD}%). Review the resource and try again."
            ),
        }

    # --------------------------------------------------
    # 5. DASHBOARD & TOPIC PROGRESS
    # --------------------------------------------------

    def _serialize_progress(self, row, meta: dict) -> dict:
        if not row:
            return {
                "resource_id": meta["resource_id"],
                "title": meta["title"],
                "url": meta["url"],
                "topic": meta["topic"],
                "resource_type": meta["resource_type"],
                "first_opened_at": None,
                "last_accessed_at": None,
                "total_time_seconds": 0,
                "visit_count": 0,
                "status": "Not Started",
                "completed_at": None,
                "latest_quiz_score": None,
                "quiz_passed": False,
            }

        d = dict(row)
        for key in ("first_opened_at", "last_accessed_at", "completed_at"):
            if hasattr(d.get(key), "isoformat"):
                d[key] = d[key].isoformat()
        return {
            "resource_id": d["resource_id"],
            "title": d["resource_title"],
            "url": d["resource_url"],
            "topic": d["topic_name"],
            "resource_type": meta["resource_type"],
            "first_opened_at": d["first_opened_at"],
            "last_accessed_at": d["last_accessed_at"],
            "total_time_seconds": int(d["total_time_seconds"] or 0),
            "visit_count": int(d["visit_count"] or 0),
            "status": d["status"] or "Not Started",
            "completed_at": d["completed_at"],
            "latest_quiz_score": d["latest_quiz_score"],
            "quiz_passed": bool(d["quiz_passed"]),
        }

    def get_resources_dashboard(
        self, student_id: int, allowed_topics: list[str] | None = None
    ) -> dict:
        db = get_db_connection()
        self._require_student(db, student_id)
        self._close_stale_sessions(db, student_id)
        db.commit()

        rows = db.execute(
            "SELECT * FROM resource_progress WHERE student_id = ?",
            (student_id,),
        ).fetchall()
        by_res_id = {r["resource_id"]: r for r in rows}

        catalog = (
            [
                item
                for item in self.RESOURCE_CATALOG
                if item["topic"] in allowed_topics
            ]
            if allowed_topics
            else self.RESOURCE_CATALOG
        )

        resources = []
        topic_stats: dict[str, dict] = {}

        not_started = 0
        opened = 0
        in_progress = 0
        completed = 0
        quiz_passed = 0
        total_seconds = 0

        for meta in catalog:
            item = self._serialize_progress(by_res_id.get(meta["resource_id"]), meta)
            resources.append(item)
            st = item["status"]
            secs = item["total_time_seconds"]
            total_seconds += secs

            if st == "Not Started":
                not_started += 1
            elif st == "Opened":
                opened += 1
            elif st == "In Progress":
                in_progress += 1
            elif st == "Completed":
                completed += 1
            elif st == "Quiz Passed":
                quiz_passed += 1

            t_entry = topic_stats.setdefault(
                item["topic"],
                {
                    "topic": item["topic"],
                    "total": 0,
                    "completed_or_passed": 0,
                    "quiz_passed": 0,
                    "total_time_seconds": 0,
                    "progress_percentage": 0.0,
                },
            )
            t_entry["total"] += 1
            t_entry["total_time_seconds"] += secs
            if st in ("Completed", "Quiz Passed"):
                t_entry["completed_or_passed"] += 1
            if item["quiz_passed"]:
                t_entry["quiz_passed"] += 1

        topic_progress = []
        for entry in topic_stats.values():
            entry["progress_percentage"] = round(
                (entry["completed_or_passed"] / entry["total"]) * 100.0, 1
            ) if entry["total"] else 0.0
            topic_progress.append(entry)

        # Actual quiz pass rate across attempts for these resources
        res_ids = {m["resource_id"] for m in catalog}
        attempt_rows = db.execute(
            "SELECT resource_id, passed FROM resource_quiz_attempts WHERE student_id = ?",
            (student_id,),
        ).fetchall()
        scoped_attempts = [a for a in attempt_rows if a["resource_id"] in res_ids]
        quiz_pass_rate = (
            round(
                (sum(1 for a in scoped_attempts if a["passed"]) / len(scoped_attempts)) * 100.0,
                1,
            )
            if scoped_attempts
            else 0.0
        )

        return {
            "summary": {
                "total_resources": len(resources),
                "not_started": not_started,
                "opened": opened,
                "in_progress": opened + in_progress,
                "active_in_progress": in_progress,
                "completed": completed + quiz_passed,
                "completed_only": completed,
                "quiz_passed": quiz_passed,
                "quiz_attempts": len(scoped_attempts),
                "quiz_pass_rate": quiz_pass_rate,
                "total_learning_seconds": total_seconds,
            },
            "topic_progress": topic_progress,
            "resources": resources,
            "transparency_note": (
                "External websites cannot be directly monitored inside third-party domains. "
                "CareerTwin combines visit tracking, active tab reading time, explicit completion confirmation, "
                "and verification quizzes as evidence of study."
            ),
        }
