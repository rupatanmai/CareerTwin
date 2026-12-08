"""
AI-Verified Roadmap Task Completion Service.
Enforces evidence-based completion across Coding, Practical/Project,
Theory, and Resource-backed roadmap tasks:
- Topic MCQs (default >= 70% pass threshold)
- Isolated Python subprocess test execution for coding tasks
- Project / GitHub URL + rubric evaluation for practical tasks
- Groq AI concept explanation evaluation (with rule-based fallback)
- Full SQLite persistence of attempts, requirements, feedback, and status
"""

from __future__ import annotations

import json
import re
from urllib.parse import urlparse

from ai.faiss_store import FAISSStore
from ai.groq_client import GroqClient
from config import Config
from database.db import get_db_connection
from services.code_sandbox import CodeSandbox
from services.resource_tracker import ResourceTrackerService


class TaskVerifierService:
    """Backend-enforced AI verification engine for roadmap tasks."""

    CODING_TOPICS = {
        "Python Fundamentals",
        "Data Structures & Algorithms",
    }

    CODING_CHALLENGES = {
        "Python Fundamentals": {
            "title": "Topic Frequency Counter",
            "prompt": "Write a Python function `count_items(items)` that takes a list of strings and returns a dictionary mapping each unique string to its occurrence count.",
            "function_name": "count_items",
            "starter_code": "def count_items(items):\n    # Return a dict of item -> frequency\n    pass\n",
            "test_cases": [
                {"args": [["python", "sql", "python"]], "expected": {"python": 2, "sql": 1}},
                {"args": [[]], "expected": {}},
                {"args": [["flask"]], "expected": {"flask": 1}},
            ],
        },
        "Data Structures & Algorithms": {
            "title": "Two Sum Indices (O(n) Hash Map)",
            "prompt": "Write a Python function `two_sum(nums, target)` that returns a list `[i, j]` of the two indices whose values add up to `target` (assume one valid pair exists).",
            "function_name": "two_sum",
            "starter_code": "def two_sum(nums, target):\n    # Return [i, j] such that nums[i] + nums[j] == target\n    pass\n",
            "test_cases": [
                {"args": [[2, 7, 11, 15], 9], "expected": [0, 1]},
                {"args": [[3, 2, 4], 6], "expected": [1, 2]},
                {"args": [[3, 3], 6], "expected": [0, 1]},
            ],
        },
    }

    EXPLANATION_DEFAULTS = {
        "Python Fundamentals": {
            "prompt": "Explain how using `dict.get(key, 0)` avoids `KeyError` and keeps counting logic O(n).",
            "expected_concepts": ["dictionary", "default", "keyerror", "loop"],
        },
        "Data Structures & Algorithms": {
            "prompt": "Explain why a hash map reduces Two Sum from O(n^2) nested loops to O(n) time.",
            "expected_concepts": ["hash", "lookup", "o(1)", "o(n)"],
        },
        "SQL & Relational Databases": {
            "prompt": "Explain the difference between `WHERE` and `HAVING`, and why foreign keys matter in relational schemas.",
            "expected_concepts": ["where", "having", "group", "foreign key"],
        },
        "REST APIs with Flask": {
            "prompt": "Explain how Flask Blueprints organize endpoints and why HTTP status codes like 400 and 404 matter.",
            "expected_concepts": ["blueprint", "status", "json", "404"],
        },
        "React & Modern Frontend": {
            "prompt": "Explain how `useState` and `useEffect` work together when fetching API data with loading and error handling.",
            "expected_concepts": ["usestate", "useeffect", "fetch", "loading"],
        },
        "Git, GitHub & System Basics": {
            "prompt": "Explain why `.env` secrets belong in `.gitignore` and how feature branches protect the main branch.",
            "expected_concepts": [".env", ".gitignore", "branch", "secret"],
        },
    }

    @classmethod
    def get_task_method(cls, topic_name: str, task_item: dict) -> str:
        if topic_name in cls.CODING_TOPICS:
            return "coding"
        if task_item.get("mini_project") or task_item.get("project"):
            return "practical"
        return "theory"

    @staticmethod
    def _is_valid_project_url(url: str) -> bool:
        if not url or not isinstance(url, str):
            return False
        cleaned = url.strip()
        if len(cleaned) < 12 or len(cleaned) > 300:
            return False
        parsed = urlparse(cleaned)
        return (
            parsed.scheme in ("http", "https")
            and bool(parsed.netloc)
            and "." in parsed.netloc
        )

    def _get_student_roadmap_and_task(
        self, student_id: int, task_index: int, role_name: str | None = None
    ) -> tuple[dict, list[dict], dict]:
        db = get_db_connection()
        student = db.execute(
            "SELECT id, target_role FROM students WHERE id = ?",
            (student_id,),
        ).fetchone()
        if not student:
            raise ValueError("Student not found.")

        selected_role = role_name or student["target_role"] or "Full Stack Developer"
        roadmap_row = db.execute(
            """
            SELECT *
            FROM placement_roadmaps
            WHERE student_id = ? AND LOWER(target_role) = LOWER(?)
            ORDER BY id DESC
            LIMIT 1
            """,
            (student_id, selected_role),
        ).fetchone()
        if not roadmap_row:
            raise ValueError(f"No roadmap found for {selected_role}.")

        items = json.loads(roadmap_row["roadmap_json"] or "[]")
        if task_index < 0 or task_index >= len(items):
            raise ValueError("Invalid roadmap task index.")

        return dict(roadmap_row), items, dict(items[task_index])

    # --------------------------------------------------
    # 1. ATTACH VERIFICATION METADATA TO ROADMAP READS
    # --------------------------------------------------

    def attach_verifications_to_roadmap(
        self, student_id: int, roadmap_id: int, items: list[dict]
    ) -> list[dict]:
        db = get_db_connection()
        rows = db.execute(
            """
            SELECT *
            FROM roadmap_task_verifications
            WHERE student_id = ? AND roadmap_id = ?
            """,
            (student_id, roadmap_id),
        ).fetchall()
        by_index = {int(r["task_index"]): dict(r) for r in rows}

        tracker_dash = ResourceTrackerService().get_resources_dashboard(student_id)
        topic_resources = {}
        for res in tracker_dash["resources"]:
            topic_resources.setdefault(res["topic"], []).append(res)

        enriched = []
        for idx, item in enumerate(items):
            topic = item.get("topic") or item.get("skill") or ""
            method = self.get_task_method(topic, item)
            v = by_index.get(idx)

            res_list = topic_resources.get(topic, [])
            res_passed = any(r.get("quiz_passed") for r in res_list)
            res_completed = any(
                r.get("status") in ("Completed", "Quiz Passed") for r in res_list
            )

            if v:
                status = v["status"]
                if status not in ("Not Started", "In Progress", "Verified Completed"):
                    status = "Not Started"
                verification_meta = {
                    "status": status,
                    "task_method": v["task_method"] or method,
                    "attempts_count": int(v["attempts_count"] or 0),
                    "latest_score": v["latest_score"],
                    "best_score": v["best_score"],
                    "completed_requirements": json.loads(
                        v["completed_requirements_json"] or "[]"
                    ),
                    "pending_requirements": json.loads(
                        v["pending_requirements_json"] or "[]"
                    ),
                    "latest_feedback": v["latest_feedback"] or "",
                    "verified_at": (
                        v["verified_at"].isoformat()
                        if hasattr(v["verified_at"], "isoformat")
                        else v["verified_at"]
                    ),
                    "resource_evidence": {
                        "completed_resource": res_completed,
                        "passed_resource_quiz": res_passed,
                    },
                }
                # Enforce truth: roadmap task `completed` matches verified completion only
                item["completed"] = status == "Verified Completed"
            else:
                default_pending = self._initial_pending_requirements(method, item)
                verification_meta = {
                    "status": "Verified Completed" if item.get("completed") else "Not Started",
                    "task_method": method,
                    "attempts_count": 0,
                    "latest_score": None,
                    "best_score": None,
                    "completed_requirements": (
                        ["Resource study/quiz completed"] if res_passed else []
                    ),
                    "pending_requirements": default_pending,
                    "latest_feedback": "",
                    "verified_at": None,
                    "resource_evidence": {
                        "completed_resource": res_completed,
                        "passed_resource_quiz": res_passed,
                    },
                }

            item["verification"] = verification_meta
            enriched.append(item)

        return enriched

    @staticmethod
    def _initial_pending_requirements(method: str, task_item: dict) -> list[str]:
        reqs = [
            f"Pass topic quiz (>= {int(Config.TASK_VERIFICATION_QUIZ_PASS_PCT)}%)",
            "Pass short AI concept explanation check",
            "Submit practical exercise response",
        ]
        if method == "coding":
            reqs.append("Pass all automated Python sandbox test cases")
        elif task_item.get("mini_project") or task_item.get("project"):
            reqs.append("Submit valid project / GitHub repository link")
        return reqs

    # --------------------------------------------------
    # 2. START VERIFICATION WORKFLOW (GROQ + FALLBACK)
    # --------------------------------------------------

    def start_verification(
        self, student_id: int, task_index: int, role_name: str | None = None
    ) -> dict:
        roadmap_row, _, task_item = self._get_student_roadmap_and_task(
            student_id, task_index, role_name
        )
        roadmap_id = int(roadmap_row["id"])
        topic = task_item.get("topic") or task_item.get("skill") or "Python Fundamentals"
        method = self.get_task_method(topic, task_item)

        # Build fallback MCQs + explanation prompt
        fallback_mcqs = list(
            ResourceTrackerService.TOPIC_QUIZ_BANK.get(
                topic, ResourceTrackerService.TOPIC_QUIZ_BANK["Python Fundamentals"]
            )
        )
        exp_default = self.EXPLANATION_DEFAULTS.get(
            topic,
            {
                "prompt": f"Explain the core principles of {topic} and how you applied them in this task.",
                "expected_concepts": [topic.split()[0].lower(), "example", "practice"],
            },
        )
        questions = fallback_mcqs
        explanation_prompt = exp_default["prompt"]
        expected_concepts = list(exp_default["expected_concepts"])
        generation_method = "rule_based_fallback"

        faiss_notes = []
        try:
            faiss_notes = FAISSStore().search(topic, top_k=2, topic=topic)
        except Exception:
            pass

        try:
            ai = GroqClient()
            if ai.is_configured():
                system_prompt = (
                    "You are CareerTwin's task verification assessment designer. "
                    "Generate verification questions strictly based on the roadmap task. "
                    "Return ONLY valid JSON."
                )
                user_prompt = (
                    f"Roadmap Task: {json.dumps(task_item)}\n"
                    f"Reference Notes: {json.dumps([n.get('content') for n in faiss_notes])}\n\n"
                    "Return ONLY a JSON object with keys:\n"
                    "- questions: array of 3 objects, each with `question` (string), `options` (4 strings), `correct_index` (0-3), `explanation` (string)\n"
                    "- explanation_prompt: 1 concise open-ended technical question testing conceptual understanding of the topic\n"
                    "- expected_concepts: array of 3 short lowercase technical keywords/concepts expected in a strong answer (only technical CS/coding concepts, no platform or milestone names)"
                )
                raw = ai.generate_response(system_prompt, user_prompt, max_tokens=1600)
                cleaned = re.sub(r"```(?:json)?|```", "", raw, flags=re.IGNORECASE).strip()
                try:
                    parsed = json.loads(cleaned)
                except json.JSONDecodeError:
                    s, e = cleaned.find("{"), cleaned.rfind("}")
                    if s != -1 and e > s:
                        parsed = json.loads(cleaned[s : e + 1])
                    else:
                        raise

                q_list = parsed.get("questions") if isinstance(parsed, dict) else None
                valid_q = (
                    isinstance(q_list, list)
                    and len(q_list) >= 3
                    and all(
                        isinstance(q, dict)
                        and isinstance(q.get("question"), str)
                        and bool(q["question"].strip())
                        and isinstance(q.get("options"), list)
                        and len(q["options"]) == 4
                        and isinstance(q.get("correct_index"), int)
                        and 0 <= q["correct_index"] <= 3
                        for q in q_list[:3]
                    )
                )
                if (
                    valid_q
                    and isinstance(parsed.get("explanation_prompt"), str)
                    and parsed["explanation_prompt"].strip()
                    and isinstance(parsed.get("expected_concepts"), list)
                    and len(parsed["expected_concepts"]) >= 2
                ):
                    questions = [
                        {
                            "question": q["question"].strip(),
                            "options": [str(o) for o in q["options"]],
                            "correct_index": q["correct_index"],
                            "explanation": str(q.get("explanation") or "Review the task fundamentals."),
                        }
                        for q in q_list[:3]
                    ]
                    explanation_prompt = parsed["explanation_prompt"].strip()
                    expected_concepts = [
                        str(c).strip().lower()
                        for c in parsed["expected_concepts"][:5]
                        if str(c).strip()
                    ]
                    generation_method = "groq_ai"
        except Exception as err:
            print("Task verification question fallback:", err)

        coding_challenge = (
            self.CODING_CHALLENGES.get(topic, self.CODING_CHALLENGES["Python Fundamentals"])
            if method == "coding"
            else {}
        )
        rubric = {
            "requires_project_url": bool(
                method == "practical"
                and (task_item.get("mini_project") or task_item.get("project"))
            ),
            "requires_coding_tests": method == "coding",
            "requires_practical_exercise": True,
            "quiz_pass_pct": Config.TASK_VERIFICATION_QUIZ_PASS_PCT,
            "explanation_pass_pct": Config.TASK_VERIFICATION_EXPLANATION_PASS_PCT,
        }

        db = get_db_connection()
        cursor = db.execute(
            """
            INSERT INTO roadmap_task_quizzes (
                student_id, roadmap_id, task_index, topic_name, task_method,
                questions_json, explanation_prompt, expected_concepts_json,
                coding_challenge_json, rubric_json, generation_method
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                student_id,
                roadmap_id,
                task_index,
                topic,
                method,
                json.dumps(questions),
                explanation_prompt,
                json.dumps(expected_concepts),
                json.dumps(coding_challenge),
                json.dumps(rubric),
                generation_method,
            ),
        )
        quiz_id = cursor.lastrowid

        # Ensure verification status row exists (set In Progress if Not Started)
        existing_v = db.execute(
            """
            SELECT id, status FROM roadmap_task_verifications
            WHERE student_id = ? AND roadmap_id = ? AND task_index = ?
            """,
            (student_id, roadmap_id, task_index),
        ).fetchone()
        if not existing_v:
            db.execute(
                """
                INSERT INTO roadmap_task_verifications (
                    student_id, roadmap_id, task_index, topic_name, task_method,
                    status, pending_requirements_json
                )
                VALUES (?, ?, ?, ?, ?, 'In Progress', ?)
                """,
                (
                    student_id,
                    roadmap_id,
                    task_index,
                    topic,
                    method,
                    json.dumps(self._initial_pending_requirements(method, task_item)),
                ),
            )
        elif existing_v["status"] == "Not Started":
            db.execute(
                "UPDATE roadmap_task_verifications SET status = 'In Progress', updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                (existing_v["id"],),
            )

        db.commit()

        # Resource evidence snapshot
        tracker = ResourceTrackerService()
        topic_res = [
            r
            for r in tracker.get_resources_dashboard(student_id)["resources"]
            if r["topic"].lower() == topic.lower()
        ]

        # Strip answer keys before sending to frontend
        public_questions = [
            {"index": i, "question": q["question"], "options": q["options"]}
            for i, q in enumerate(questions)
        ]

        public_coding = (
            {
                "title": coding_challenge["title"],
                "prompt": coding_challenge["prompt"],
                "function_name": coding_challenge["function_name"],
                "starter_code": coding_challenge["starter_code"],
                "test_count": len(coding_challenge["test_cases"]),
            }
            if coding_challenge
            else None
        )

        return {
            "success": True,
            "quiz_id": quiz_id,
            "roadmap_id": roadmap_id,
            "task_index": task_index,
            "topic": topic,
            "task_method": method,
            "task": task_item,
            "questions": public_questions,
            "explanation_prompt": explanation_prompt,
            "coding_challenge": public_coding,
            "rubric": rubric,
            "passing_threshold": Config.TASK_VERIFICATION_QUIZ_PASS_PCT,
            "generation_method": generation_method,
            "topic_resources": topic_res,
        }

    # --------------------------------------------------
    # 3. AI EXPLANATION EVALUATION (GROQ + FALLBACK)
    # --------------------------------------------------

    def _evaluate_explanation(
        self,
        topic: str,
        prompt: str,
        answer: str,
        expected_concepts: list[str],
    ) -> dict:
        cleaned = (answer or "").strip()
        if len(cleaned) < 20:
            return {
                "score": 0.0,
                "matched_concepts": [],
                "missing_concepts": expected_concepts,
                "feedback": "Explanation is too brief. Provide a clear explanation covering the task concepts.",
                "method": "validation_rejected",
            }

        try:
            ai = GroqClient()
            if ai.is_configured():
                system_prompt = (
                    "You are CareerTwin's strict technical evaluator. "
                    "Evaluate the student's explanation honestly against the expected concepts. "
                    "Do NOT approve vague or empty answers. Return ONLY valid JSON."
                )
                user_prompt = (
                    f"Topic: {topic}\nQuestion: {prompt}\n"
                    f"Expected Concepts: {json.dumps(expected_concepts)}\n"
                    f"Student Explanation: {cleaned}\n\n"
                    "Return ONLY JSON:\n"
                    '{"matched_concepts": [], "missing_concepts": [], "feedback": "1-2 sentence constructive feedback"}'
                )
                raw = ai.generate_response(system_prompt, user_prompt, max_tokens=500)
                match = re.search(r"\{.*\}", raw, re.DOTALL)
                if match:
                    parsed = json.loads(match.group(0))
                    m_raw = parsed.get("matched_concepts", [])
                    if isinstance(m_raw, list):
                        matched = [c for c in expected_concepts if c in m_raw or c.lower() in [str(x).lower() for x in m_raw]]
                        missing = [c for c in expected_concepts if c not in matched]
                        score = round((len(matched) / len(expected_concepts)) * 100.0, 1) if expected_concepts else 100.0
                        return {
                            "score": score,
                            "matched_concepts": matched,
                            "missing_concepts": missing,
                            "feedback": str(parsed.get("feedback") or "Explanation evaluated."),
                            "method": "groq_ai",
                        }
        except Exception as err:
            print("Explanation AI fallback:", err)

        lower = cleaned.lower()
        matched = [c for c in expected_concepts if c.lower() in lower]
        missing = [c for c in expected_concepts if c not in matched]
        score = round((len(matched) / len(expected_concepts)) * 100.0, 1) if expected_concepts else 100.0
        fb = (
            "Good concept coverage in your explanation."
            if score >= Config.TASK_VERIFICATION_EXPLANATION_PASS_PCT
            else f"Include clearer discussion of: {', '.join(missing)}."
        )
        return {
            "score": score,
            "matched_concepts": matched,
            "missing_concepts": missing,
            "feedback": fb,
            "method": "rule_based_fallback",
        }

    # --------------------------------------------------
    # 4. SUBMIT & VERIFY TASK COMPLETION
    # --------------------------------------------------

    def submit_verification(
        self,
        student_id: int,
        task_index: int,
        payload: dict,
    ) -> dict:
        role_name = payload.get("role")
        roadmap_row, items, task_item = self._get_student_roadmap_and_task(
            student_id, task_index, role_name
        )
        roadmap_id = int(roadmap_row["id"])

        quiz_id = payload.get("quiz_id")
        if not isinstance(quiz_id, int) or isinstance(quiz_id, bool):
            raise ValueError("A valid quiz_id is required.")

        db = get_db_connection()
        quiz_row = db.execute(
            """
            SELECT * FROM roadmap_task_quizzes
            WHERE id = ? AND student_id = ? AND roadmap_id = ? AND task_index = ?
            """,
            (quiz_id, student_id, roadmap_id, task_index),
        ).fetchone()
        if not quiz_row:
            raise ValueError("Verification quiz not found for this student and task.")

        questions = json.loads(quiz_row["questions_json"])
        expected_concepts = json.loads(quiz_row["expected_concepts_json"] or "[]")
        coding_challenge = json.loads(quiz_row["coding_challenge_json"] or "{}")
        rubric = json.loads(quiz_row["rubric_json"] or "{}")
        method = quiz_row["task_method"]
        topic = quiz_row["topic_name"]

        # 1. Grade Topic MCQs
        answers = payload.get("quiz_answers")
        if not isinstance(answers, list) or len(answers) != len(questions):
            raise ValueError(f"Please answer all {len(questions)} quiz questions.")

        correct_q = 0
        quiz_breakdown = []
        for idx, q in enumerate(questions):
            chosen = answers[idx]
            if not isinstance(chosen, int) or isinstance(chosen, bool) or chosen < 0 or chosen >= len(q["options"]):
                raise ValueError(f"Invalid option selected for question {idx + 1}.")
            is_ok = chosen == q["correct_index"]
            if is_ok:
                correct_q += 1
            quiz_breakdown.append(
                {
                    "index": idx,
                    "question": q["question"],
                    "is_correct": is_ok,
                    "explanation": q.get("explanation", ""),
                }
            )
        quiz_score = round((correct_q / len(questions)) * 100.0, 1)
        quiz_passed = quiz_score >= Config.TASK_VERIFICATION_QUIZ_PASS_PCT

        # 2. Practical Exercise Evidence
        practical_text = str(payload.get("practical_exercise_text") or "").strip()
        practical_passed = len(practical_text) >= 25

        # 3. Coding Sandbox OR Project / GitHub Evidence
        submitted_code = str(payload.get("submitted_code") or "")
        code_results = {}
        coding_passed = True
        if method == "coding" and coding_challenge:
            code_results = CodeSandbox.run_python_tests(
                submitted_code,
                coding_challenge["function_name"],
                coding_challenge["test_cases"],
            )
            coding_passed = bool(code_results.get("all_passed"))

        project_url = str(payload.get("project_url") or "").strip()
        project_notes = str(payload.get("project_notes") or "").strip()
        project_passed = True
        if rubric.get("requires_project_url"):
            project_passed = self._is_valid_project_url(project_url)

        # 4. Short AI Explanation Evaluation
        explanation_answer = str(payload.get("explanation_answer") or "").strip()
        exp_eval = self._evaluate_explanation(
            topic, quiz_row["explanation_prompt"], explanation_answer, expected_concepts
        )
        explanation_score = float(exp_eval["score"])
        explanation_passed = explanation_score >= Config.TASK_VERIFICATION_EXPLANATION_PASS_PCT

        # 5. Build Completed & Pending Requirements Checklist
        completed_reqs = []
        pending_reqs = []

        if quiz_passed:
            completed_reqs.append(
                f"Topic assessment passed ({quiz_score}% >= {int(Config.TASK_VERIFICATION_QUIZ_PASS_PCT)}%)"
            )
        else:
            pending_reqs.append(
                f"Score >= {int(Config.TASK_VERIFICATION_QUIZ_PASS_PCT)}% on topic quiz (scored {quiz_score}%)"
            )

        if explanation_passed:
            completed_reqs.append(f"AI concept explanation verified ({explanation_score}%)")
        else:
            pending_reqs.append(
                f"Improve concept explanation (scored {explanation_score}%, need >= {int(Config.TASK_VERIFICATION_EXPLANATION_PASS_PCT)}%)"
            )

        if practical_passed:
            completed_reqs.append("Practical exercise submitted")
        else:
            pending_reqs.append("Provide detailed practical exercise response (>= 25 characters)")

        if method == "coding":
            if coding_passed:
                completed_reqs.append(
                    f"All {code_results.get('passed_count', 0)}/{code_results.get('total_count', 0)} isolated coding tests passed"
                )
            else:
                pending_reqs.append(
                    code_results.get("error")
                    or f"Pass all automated coding test cases ({code_results.get('passed_count', 0)}/{code_results.get('total_count', 0)} passed)"
                )

        if rubric.get("requires_project_url"):
            if project_passed:
                completed_reqs.append("Valid project / GitHub link submitted")
            else:
                pending_reqs.append("Submit a valid https:// project or GitHub repository URL")

        # Supporting reading resource evidence (bonus context)
        tracker_dash = ResourceTrackerService().get_resources_dashboard(student_id)
        topic_res_passed = any(
            r["topic"].lower() == topic.lower() and r.get("quiz_passed")
            for r in tracker_dash["resources"]
        )
        if topic_res_passed:
            completed_reqs.append("Learning resource verification quiz passed")

        # Weighted overall score
        components = [quiz_score, explanation_score, 100.0 if practical_passed else 0.0]
        if method == "coding" and code_results.get("total_count"):
            code_pct = (code_results.get("passed_count", 0) / code_results["total_count"]) * 100.0
            components.append(code_pct)
        if rubric.get("requires_project_url"):
            components.append(100.0 if project_passed else 0.0)
        overall_score = round(sum(components) / len(components), 1)

        all_passed = (
            quiz_passed
            and explanation_passed
            and practical_passed
            and coding_passed
            and project_passed
        )

        # Compose actionable AI feedback
        feedback_parts = [exp_eval["feedback"]]
        if not quiz_passed:
            wrong_exps = [q["explanation"] for q in quiz_breakdown if not q["is_correct"] and q["explanation"]]
            if wrong_exps:
                feedback_parts.append("Quiz review: " + " ".join(wrong_exps[:2]))
        if method == "coding" and not coding_passed:
            feedback_parts.append(
                code_results.get("error")
                or "Check edge cases in your Python function and rerun the test suite."
            )
        if rubric.get("requires_project_url") and not project_passed:
            feedback_parts.append("Provide a valid https:// GitHub or live project URL.")
        combined_feedback = " ".join(feedback_parts).strip()

        # Persist verification status & submission row in SQLite
        existing_v = db.execute(
            """
            SELECT * FROM roadmap_task_verifications
            WHERE student_id = ? AND roadmap_id = ? AND task_index = ?
            """,
            (student_id, roadmap_id, task_index),
        ).fetchone()

        already_verified = bool(existing_v and existing_v["status"] == "Verified Completed")
        new_status = "Verified Completed" if (all_passed or already_verified) else "In Progress"
        prev_best = float(existing_v["best_score"]) if (existing_v and existing_v["best_score"] is not None) else 0.0
        new_best = max(prev_best, overall_score)

        if existing_v:
            verification_id = existing_v["id"]
            db.execute(
                """
                UPDATE roadmap_task_verifications
                SET status = ?,
                    attempts_count = attempts_count + 1,
                    latest_score = ?,
                    best_score = ?,
                    completed_requirements_json = ?,
                    pending_requirements_json = ?,
                    latest_feedback = ?,
                    verified_at = CASE WHEN ? = 'Verified Completed' THEN COALESCE(verified_at, CURRENT_TIMESTAMP) ELSE verified_at END,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (
                    new_status,
                    overall_score,
                    new_best,
                    json.dumps(completed_reqs),
                    json.dumps(pending_reqs),
                    combined_feedback,
                    new_status,
                    verification_id,
                ),
            )
        else:
            cur_v = db.execute(
                """
                INSERT INTO roadmap_task_verifications (
                    student_id, roadmap_id, task_index, topic_name, task_method,
                    status, attempts_count, latest_score, best_score,
                    completed_requirements_json, pending_requirements_json,
                    latest_feedback, verified_at
                )
                VALUES (?, ?, ?, ?, ?, ?, 1, ?, ?, ?, ?, ?, CASE WHEN ? = 'Verified Completed' THEN CURRENT_TIMESTAMP ELSE NULL END)
                """,
                (
                    student_id,
                    roadmap_id,
                    task_index,
                    topic,
                    method,
                    new_status,
                    overall_score,
                    new_best,
                    json.dumps(completed_reqs),
                    json.dumps(pending_reqs),
                    combined_feedback,
                    new_status,
                ),
            )
            verification_id = cur_v.lastrowid

        db.execute(
            """
            INSERT INTO roadmap_task_submissions (
                verification_id, student_id, roadmap_id, task_index, quiz_id,
                quiz_answers_json, quiz_score, submitted_code, code_test_results_json,
                practical_exercise_text, project_url, project_notes,
                explanation_answer, explanation_score, overall_score,
                completed_requirements_json, pending_requirements_json, ai_feedback, passed
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                verification_id,
                student_id,
                roadmap_id,
                task_index,
                quiz_id,
                json.dumps(answers),
                quiz_score,
                submitted_code,
                json.dumps(code_results),
                practical_text,
                project_url,
                project_notes,
                explanation_answer,
                explanation_score,
                overall_score,
                json.dumps(completed_reqs),
                json.dumps(pending_reqs),
                combined_feedback,
                1 if all_passed else 0,
            ),
        )

        # ONLY mark roadmap task completed in SQLite when backend verification passes!
        if new_status == "Verified Completed":
            items[task_index]["completed"] = True
            db.execute(
                "UPDATE placement_roadmaps SET roadmap_json = ? WHERE id = ?",
                (json.dumps(items), roadmap_id),
            )

        db.commit()

        from services.career_placement import CareerPlacementService

        updated_roadmap = CareerPlacementService().get_latest_roadmap(
            student_id, role_name=roadmap_row["target_role"]
        )

        return {
            "success": True,
            "passed": all_passed,
            "status": new_status,
            "overall_score": overall_score,
            "quiz_score": quiz_score,
            "quiz_breakdown": quiz_breakdown,
            "explanation_score": explanation_score,
            "explanation_eval": exp_eval,
            "code_test_results": code_results,
            "completed_requirements": completed_reqs,
            "pending_requirements": pending_reqs,
            "ai_feedback": combined_feedback,
            "roadmap": updated_roadmap.get("roadmap"),
            "message": (
                f"Task verified and completed ({overall_score}%)!"
                if all_passed
                else f"Verification incomplete ({overall_score}%). Review pending requirements and retry."
            ),
        }

    def get_task_submissions(
        self, student_id: int, task_index: int, role_name: str | None = None
    ) -> dict:
        roadmap_row, _, task_item = self._get_student_roadmap_and_task(
            student_id, task_index, role_name
        )
        roadmap_id = int(roadmap_row["id"])
        db = get_db_connection()

        rows = db.execute(
            """
            SELECT id, quiz_score, explanation_score, overall_score, passed,
                   completed_requirements_json, pending_requirements_json,
                   ai_feedback, created_at
            FROM roadmap_task_submissions
            WHERE student_id = ? AND roadmap_id = ? AND task_index = ?
            ORDER BY id DESC
            """,
            (student_id, roadmap_id, task_index),
        ).fetchall()

        submissions = []
        for r in rows:
            d = dict(r)
            if hasattr(d.get("created_at"), "isoformat"):
                d["created_at"] = d["created_at"].isoformat()
            d["completed_requirements"] = json.loads(d.pop("completed_requirements_json") or "[]")
            d["pending_requirements"] = json.loads(d.pop("pending_requirements_json") or "[]")
            d["passed"] = bool(d["passed"])
            submissions.append(d)

        return {
            "success": True,
            "task_index": task_index,
            "topic": task_item.get("topic"),
            "submissions": submissions,
        }
