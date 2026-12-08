"""
Feature 10: Career and Placement Assistance Service.
Provides career readiness analysis, skill-gap detection, personalized AI/rule-based
placement roadmaps (with phase progress & milestone tracking), curated resources,
and role-specific interview preparation.
"""

import json
import re

from ai.faiss_store import FAISSStore
from ai.groq_client import GroqClient
from database.db import get_db_connection
from services.resource_tracker import ResourceTrackerService
from services.weakness_detector import WeaknessDetectorService


class CareerPlacementService:

    RESOURCE_MAP = {
        "Python Fundamentals": [
            {
                "title": "Python Official Tutorial",
                "url": "https://docs.python.org/3/tutorial/",
            },
            {
                "title": "W3Schools Python",
                "url": "https://www.w3schools.com/python/",
            },
        ],
        "Data Structures & Algorithms": [
            {
                "title": "GeeksforGeeks DSA",
                "url": "https://www.geeksforgeeks.org/data-structures/",
            },
            {
                "title": "LeetCode Practice",
                "url": "https://leetcode.com/problemset/",
            },
        ],
        "SQL & Relational Databases": [
            {
                "title": "W3Schools SQL",
                "url": "https://www.w3schools.com/sql/",
            },
            {
                "title": "SQLite Documentation",
                "url": "https://www.sqlite.org/docs.html",
            },
        ],
        "REST APIs with Flask": [
            {
                "title": "Flask Documentation",
                "url": "https://flask.palletsprojects.com/",
            },
            {
                "title": "Flask RESTful Documentation",
                "url": "https://flask-restful.readthedocs.io/",
            },
        ],
        "React & Modern Frontend": [
            {
                "title": "React Official Documentation",
                "url": "https://react.dev/learn",
            },
            {
                "title": "Tailwind CSS Documentation",
                "url": "https://tailwindcss.com/docs",
            },
        ],
        "Git, GitHub & System Basics": [
            {
                "title": "Git Documentation",
                "url": "https://git-scm.com/doc",
            },
            {
                "title": "GitHub Skills",
                "url": "https://skills.github.com/",
            },
        ],
    }

    DEFAULT_SUBTOPICS = {
        "React & Modern Frontend": [
            "JSX & Reusable Components",
            "State & Hooks (useState, useEffect)",
            "API Fetching & Error States",
            "Tailwind Responsive Layouts",
        ],
        "REST APIs with Flask": [
            "Blueprints & Route Structure",
            "Request Validation & Status Codes",
            "SQLite Integration & JSON Responses",
            "Gunicorn WSGI Deployment",
        ],
        "SQL & Relational Databases": [
            "SELECT, WHERE & Filtering",
            "INNER/LEFT JOINs across Foreign Keys",
            "GROUP BY & Aggregations",
            "Schema Normalization & Constraints",
        ],
        "Data Structures & Algorithms": [
            "Arrays, Hashing & Frequency Maps",
            "Two-Pointer & Sliding Window",
            "Stacks, Queues & Recursion",
            "Sorting & Time Complexity (Big-O)",
        ],
        "Git, GitHub & System Basics": [
            "Branching & Pull Requests",
            "Environment Variables & .gitignore",
            "CORS & Client-Server Architecture",
            "Deployment & Production Checklist",
        ],
        "Python Fundamentals": [
            "Control Flow & Loops",
            "Lists, Dictionaries & .get()",
            "Functions & Error Handling",
            "Modular Code & Virtual Environments",
        ],
    }

    DEFAULT_PROJECTS = {
        "React & Modern Frontend": "Build a responsive CareerTwin-style multi-page dashboard with React Router and live API states.",
        "REST APIs with Flask": "Create a modular Flask Blueprint REST API with SQLite CRUD and Gunicorn WSGI configuration.",
        "SQL & Relational Databases": "Design normalized SQLite tables with foreign keys and analytical JOIN + GROUP BY queries.",
        "Data Structures & Algorithms": "Implement a curated set of 15 hash map, two-pointer, and recursion coding problems.",
        "Git, GitHub & System Basics": "Set up a clean GitHub repository with .gitignore, .env.example, feature branches, and deployment docs.",
        "Python Fundamentals": "Build a modular Python CLI analyzer using dictionaries, functions, and unit tests.",
    }

    # --------------------------------------------------
    # HELPERS
    # --------------------------------------------------

    def _serialize_datetime(self, data):
        if isinstance(data, dict):
            return {k: self._serialize_datetime(v) for k, v in data.items()}
        if isinstance(data, list):
            return [self._serialize_datetime(item) for item in data]
        if hasattr(data, "isoformat"):
            return data.isoformat()
        return data

    def _get_role(self, db, role_name):
        role = db.execute(
            """
            SELECT *
            FROM career_roles
            WHERE LOWER(role_name) = LOWER(?)
            LIMIT 1
            """,
            (role_name,),
        ).fetchone()
        if not role:
            raise ValueError(f"Career role '{role_name}' was not found.")
        return role

    def _get_student(self, db, student_id):
        student = db.execute(
            "SELECT * FROM students WHERE id = ?",
            (student_id,),
        ).fetchone()
        if not student:
            raise ValueError(f"Student with ID {student_id} was not found.")
        return student

    CANONICAL_PHASES = [
        "Phase 1: Core Remediation",
        "Phase 2: Applied Practice",
        "Phase 3: Interview Mastery",
    ]

    @classmethod
    def _normalize_phase(cls, raw_phase: str | None, status: str = "") -> str:
        """Map any phase string or skill status into one of the 3 canonical phases."""
        text = (raw_phase or "").lower()
        if "3" in text or "interview" in text or "mastery" in text or "advanced" in text:
            return cls.CANONICAL_PHASES[2]
        if "2" in text or "applied" in text or "practice" in text or "intermediate" in text:
            return cls.CANONICAL_PHASES[1]
        if "1" in text or "remediation" in text or "foundation" in text or "core" in text:
            return cls.CANONICAL_PHASES[0]

        if status == "target_reached":
            return cls.CANONICAL_PHASES[2]
        if status == "needs_improvement":
            return cls.CANONICAL_PHASES[1]
        return cls.CANONICAL_PHASES[0]

    @classmethod
    def _compute_progress_summary(cls, roadmap_items: list[dict]) -> dict:
        """
        Compute overall and phase-wise progress strictly from actual roadmap task
        completion flags (never from skill mastery or target_reached status).
        """
        total = len(roadmap_items)
        completed = sum(1 for item in roadmap_items if bool(item.get("completed")))
        overall_pct = round((completed / total) * 100.0, 1) if total else 0.0

        phase_map: dict[str, dict] = {
            phase_name: {
                "phase": phase_name,
                "completed": 0,
                "total": 0,
                "percentage": 0.0,
            }
            for phase_name in cls.CANONICAL_PHASES
        }

        for item in roadmap_items:
            phase = cls._normalize_phase(item.get("phase"))
            entry = phase_map[phase]
            entry["total"] += 1
            if bool(item.get("completed")):
                entry["completed"] += 1

        phase_progress = []
        for phase_name in cls.CANONICAL_PHASES:
            entry = phase_map[phase_name]
            if entry["total"] > 0:
                entry["percentage"] = round(
                    (entry["completed"] / entry["total"]) * 100.0, 1
                )
            phase_progress.append(entry)

        return {
            "total_items": total,
            "completed_items": completed,
            "overall_completion_percentage": overall_pct,
            "phase_progress": phase_progress,
        }

    # --------------------------------------------------
    # ANALYZE ROLE SKILLS
    # --------------------------------------------------

    def _analyze_role(self, student_id, role):
        db = get_db_connection()
        required_skills = json.loads(role["required_skills_json"])
        skill_analysis = []
        total_readiness = 0.0
        assessed_count = 0

        for required_skill in required_skills:
            topic_name = required_skill["topic"]
            target_mastery = float(required_skill["target_mastery"])

            topic = db.execute(
                "SELECT id, name FROM topics WHERE LOWER(name) = LOWER(?) LIMIT 1",
                (topic_name,),
            ).fetchone()

            if not topic:
                skill_analysis.append(
                    {
                        "topic": topic_name,
                        "current_mastery": None,
                        "latest_score": None,
                        "target_mastery": target_mastery,
                        "gap": target_mastery,
                        "status": "not_assessed",
                        "assessment_count": 0,
                    }
                )
                continue

            attempts = db.execute(
                """
                SELECT score, created_at
                FROM assessment_attempts
                WHERE student_id = ? AND topic_id = ?
                ORDER BY created_at DESC, id DESC
                """,
                (student_id, topic["id"]),
            ).fetchall()

            scores = [float(a["score"]) for a in attempts if a["score"] is not None]
            if not scores:
                skill_analysis.append(
                    {
                        "topic": topic_name,
                        "current_mastery": None,
                        "latest_score": None,
                        "target_mastery": target_mastery,
                        "gap": target_mastery,
                        "status": "not_assessed",
                        "assessment_count": 0,
                    }
                )
                continue

            current_mastery = round(sum(scores) / len(scores), 2)
            latest_score = float(attempts[0]["score"])
            gap = round(max(target_mastery - current_mastery, 0.0), 2)

            if current_mastery >= target_mastery:
                status = "target_reached"
            elif current_mastery >= target_mastery * 0.75:
                status = "needs_improvement"
            else:
                status = "weak"

            readiness = (
                min(current_mastery / target_mastery, 1.0) * 100.0
                if target_mastery > 0
                else 0.0
            )
            total_readiness += readiness
            assessed_count += 1

            skill_analysis.append(
                {
                    "topic": topic_name,
                    "current_mastery": current_mastery,
                    "latest_score": latest_score,
                    "target_mastery": target_mastery,
                    "gap": gap,
                    "status": status,
                    "assessment_count": len(scores),
                }
            )

        total_skills = len(required_skills)
        readiness_score = total_readiness / total_skills if total_skills else 0.0
        readiness_threshold = float(role["avg_readiness_threshold"])

        return {
            "target_role": role["role_name"],
            "description": role["description"],
            "readiness_score": round(readiness_score, 2),
            "readiness_threshold": readiness_threshold,
            "placement_ready": (
                readiness_score >= readiness_threshold
                and assessed_count == total_skills
            ),
            "assessed_skills": assessed_count,
            "total_skills": total_skills,
            "skills": skill_analysis,
        }

    # --------------------------------------------------
    # GET SKILL GAPS
    # --------------------------------------------------

    def get_skill_gaps(self, student_id, role_name=None):
        db = get_db_connection()
        student = self._get_student(db, student_id)
        selected_role = role_name or student["target_role"] or "Full Stack Developer"
        role = self._get_role(db, selected_role)
        analysis = self._analyze_role(student_id, role)

        return {
            "success": True,
            "target_role": selected_role,
            "readiness_score": analysis["readiness_score"],
            "readiness_threshold": analysis["readiness_threshold"],
            "placement_ready": analysis["placement_ready"],
            "assessed_skills": analysis["assessed_skills"],
            "total_skills": analysis["total_skills"],
            "skills": analysis["skills"],
            "skill_gaps": [
                skill
                for skill in analysis["skills"]
                if skill["status"] != "target_reached"
            ],
        }

    # --------------------------------------------------
    # RULE-BASED PERSONALIZED FALLBACK ROADMAP
    # --------------------------------------------------

    def _estimate_duration(self, gap: float, daily_minutes: int) -> str:
        hours = max(2, round(max(gap, 15.0) / 15.0))
        mins_per_day = max(15, daily_minutes or 60)
        days = max(1, round((hours * 60) / mins_per_day))
        return f"{hours} hours (~{days} day{'s' if days > 1 else ''} @ {mins_per_day} min/day)"

    def _normalize_roadmap_item(
        self,
        raw_item: dict,
        skill_info: dict,
        unresolved_by_topic: dict,
        daily_minutes: int,
    ) -> dict:
        """Ensure every roadmap entry contains all 10 required structured fields grounded in SQLite."""
        topic = skill_info["topic"]
        status = skill_info["status"]
        gap = skill_info["gap"]
        unresolved_list = unresolved_by_topic.get(topic, [])

        if status in ("weak", "not_assessed"):
            default_phase = self.CANONICAL_PHASES[0]
            default_priority = "High"
        elif status == "needs_improvement":
            default_phase = self.CANONICAL_PHASES[1]
            default_priority = "Medium"
        else:
            default_phase = self.CANONICAL_PHASES[2]
            default_priority = "Low"

        priority = raw_item.get("priority")
        if priority not in ("High", "Medium", "Low"):
            priority = default_priority

        subtopics = raw_item.get("subtopics")
        if not isinstance(subtopics, list) or not subtopics:
            base_subs = list(self.DEFAULT_SUBTOPICS.get(topic, [f"{topic} Fundamentals"]))
            for detail in unresolved_list[:2]:
                clean_detail = detail.replace("Needs improvement in: ", "").strip()
                if clean_detail and clean_detail not in base_subs:
                    base_subs.insert(0, f"Fix gap: {clean_detail}")
            subtopics = base_subs[:4]

        objectives = raw_item.get("learning_objectives")
        if not isinstance(objectives, list) or not objectives:
            objectives = [
                f"Close the {gap}% mastery gap in {topic}",
                f"Demonstrate practical fluency through hands-on coding exercises",
            ]

        exercises = raw_item.get("practical_exercises")
        if not isinstance(exercises, list) or not exercises:
            exercises = [
                f"Complete a Practical Skill Assessment in {topic}",
                f"Solve 3 targeted practice tasks addressing {subtopics[0]}",
            ]

        catalog_for_topic = ResourceTrackerService.get_resources_for_topic(topic)
        resources = raw_item.get("resources")
        if not isinstance(resources, list) or not resources:
            resources = catalog_for_topic or self.RESOURCE_MAP.get(topic, [])
        else:
            valid_urls = {r["url"]: r for r in catalog_for_topic}
            cleaned_res = []
            for r in resources:
                if isinstance(r, dict) and isinstance(r.get("url"), str) and r["url"] in valid_urls:
                    cleaned_res.append(valid_urls[r["url"]])
            resources = cleaned_res or catalog_for_topic or self.RESOURCE_MAP.get(topic, [])

        mini_project = (
            raw_item.get("mini_project")
            or raw_item.get("project")
            or self.DEFAULT_PROJECTS.get(topic, f"Build a mini-project using {topic}.")
        )
        completion_criteria = (
            raw_item.get("completion_criteria")
            or raw_item.get("milestone")
            or f"Achieve at least {skill_info['target_mastery']}% mastery in {topic} with 0 unresolved mistakes."
        )
        estimated_duration = raw_item.get("estimated_duration") or self._estimate_duration(
            gap, daily_minutes
        )
        action = (
            raw_item.get("action")
            or f"Focus on {subtopics[0]} and complete the practical exercises for {topic}."
        )

        return {
            "phase": self._normalize_phase(raw_item.get("phase") or default_phase, status),
            "skill": str(raw_item.get("skill") or topic),
            "topic": topic,
            "subtopics": [str(s) for s in subtopics],
            "learning_objectives": [str(o) for o in objectives],
            "resources": resources,
            "practical_exercises": [str(e) for e in exercises],
            "mini_project": str(mini_project),
            "estimated_duration": str(estimated_duration),
            "priority": priority,
            "completion_criteria": str(completion_criteria),
            # Grounded strictly in real DB scores — never AI-invented
            "current_mastery": skill_info["current_mastery"],
            "target_mastery": skill_info["target_mastery"],
            "action": str(action),
            "project": str(mini_project),
            "milestone": str(completion_criteria),
            # Strictly driven by explicit roadmap task completion (never auto-completed from mastery)
            "completed": bool(raw_item.get("completed", False)),
        }

    def _fallback_roadmap(
        self, analysis: dict, unresolved_by_topic: dict, daily_minutes: int
    ) -> list[dict]:
        """Deterministic personalized roadmap driven by real SQLite skill gaps & mistakes."""
        roadmap = []
        # Sort so weak & high-gap topics appear first
        ordered_skills = sorted(
            analysis["skills"],
            key=lambda s: (
                0 if s["status"] == "weak" else 1 if s["status"] == "not_assessed" else 2 if s["status"] == "needs_improvement" else 3,
                -float(s["gap"]),
            ),
        )

        for skill_info in ordered_skills:
            topic = skill_info["topic"]
            status = skill_info["status"]
            unresolved = unresolved_by_topic.get(topic, [])

            if status == "weak":
                action = (
                    f"Revise {topic} fundamentals, resolve {len(unresolved)} concept gap(s), "
                    "and retake a Practical Skill Assessment."
                )
            elif status == "not_assessed":
                action = f"Review {topic} core concepts and complete your baseline assessment."
            elif status == "needs_improvement":
                action = f"Close the remaining {skill_info['gap']}% gap with applied practice and a mini project."
            else:
                action = f"Target reached ({skill_info['current_mastery']}%). Practice advanced interview questions."

            roadmap.append(
                self._normalize_roadmap_item(
                    {"action": action},
                    skill_info,
                    unresolved_by_topic,
                    daily_minutes,
                )
            )
        return roadmap

    # --------------------------------------------------
    # GENERATE PERSONALIZED ROADMAP
    # --------------------------------------------------

    def generate_roadmap(self, student_id, role_name=None, force=False):
        db = get_db_connection()
        student = self._get_student(db, student_id)
        selected_role = role_name or student["target_role"] or "Full Stack Developer"
        role = self._get_role(db, selected_role)
        analysis = self._analyze_role(student_id, role)

        daily_minutes = int(student["daily_study_minutes"] or 60)
        experience_level = student["experience_level"] or "Beginner"
        try:
            student_skills = json.loads(student["technical_skills_json"] or "[]")
        except Exception:
            student_skills = []

        # Pull unresolved mistakes & weak topics from WeaknessDetectorService
        weakness_data = WeaknessDetectorService().get_weak_topics(student_id)
        unresolved_by_topic: dict[str, list[str]] = {}
        for m in weakness_data.get("unresolved_mistakes", []):
            unresolved_by_topic.setdefault(m["topic_name"], []).append(
                m["mistake_detail"]
            )

        # Pull semantic tips from FAISS
        faiss_hints = {}
        try:
            faiss_store = FAISSStore()
            for skill in analysis["skills"]:
                matches = faiss_store.search(skill["topic"], top_k=1, topic=skill["topic"])
                if matches:
                    faiss_hints[skill["topic"]] = matches[0].get("title")
        except Exception:
            pass

        roadmap = self._fallback_roadmap(analysis, unresolved_by_topic, daily_minutes)
        generation_method = "rule_based_fallback"
        ai_fallback_reason = None

        try:
            ai = GroqClient()
            if not ai.is_configured():
                ai_fallback_reason = "Groq API key is not configured."
            else:
                system_prompt = (
                    "You are CareerTwin, an expert career placement architect. "
                    "Generate a personalized structured placement roadmap based ONLY on the "
                    "supplied student skill gaps, experience level, unresolved mistakes, and study budget. "
                    "Return ONLY valid JSON (an array of objects)."
                )

                prompt_context = {
                    "target_role": selected_role,
                    "experience_level": experience_level,
                    "daily_study_minutes": daily_minutes,
                    "declared_technical_skills": student_skills,
                    "readiness_score": analysis["readiness_score"],
                    "skills": analysis["skills"],
                    "unresolved_mistakes_by_topic": unresolved_by_topic,
                    "faiss_study_references": faiss_hints,
                }

                user_prompt = (
                    f"Generate a personalized {len(analysis['skills'])}-item placement roadmap "
                    f"(one object per supplied skill topic, ordered highest priority first).\n"
                    "Each JSON object MUST include:\n"
                    "- phase (string, e.g. 'Phase 1: Core Remediation', 'Phase 2: Applied Practice', 'Phase 3: Interview Mastery')\n"
                    "- topic (exact topic name from supplied skills)\n"
                    "- priority ('High' | 'Medium' | 'Low')\n"
                    "- subtopics (array of 2-3 concise strings)\n"
                    "- learning_objectives (array of 2 concise strings)\n"
                    "- practical_exercises (array of 2 concise strings)\n"
                    "- mini_project (concise 1-sentence string)\n"
                    "- estimated_duration (concise string based on daily_study_minutes)\n"
                    "- completion_criteria (concise measurable milestone string)\n"
                    "- action (concise 1-sentence summary)\n\n"
                    "Rules:\n"
                    "1. Use ONLY the exact topic names in skills.\n"
                    "2. Never invent scores or fake URLs.\n"
                    "3. Address any unresolved_mistakes_by_topic directly in subtopics and action.\n"
                    "4. Return ONLY a valid JSON array with no markdown or commentary.\n\n"
                    + json.dumps(prompt_context)
                )

                response = ai.generate_response(
                    system_prompt, user_prompt, max_tokens=3000
                )

                cleaned = re.sub(
                    r"```(?:json)?|```", "", response, flags=re.IGNORECASE
                ).strip()

                try:
                    generated = json.loads(cleaned)
                except json.JSONDecodeError:
                    start = cleaned.find("[")
                    end = cleaned.rfind("]")
                    if start != -1 and end > start:
                        generated = json.loads(cleaned[start : end + 1])
                    else:
                        raise

                skill_map = {s["topic"]: s for s in analysis["skills"]}
                if isinstance(generated, list) and len(generated) > 0:
                    normalized_items = []
                    seen_topics = set()
                    for item in generated:
                        if not isinstance(item, dict):
                            continue
                        topic = item.get("topic")
                        if topic in skill_map and topic not in seen_topics:
                            seen_topics.add(topic)
                            normalized_items.append(
                                self._normalize_roadmap_item(
                                    item,
                                    skill_map[topic],
                                    unresolved_by_topic,
                                    daily_minutes,
                                )
                            )

                    # Fill any topic Groq omitted from real DB data
                    for topic, s_info in skill_map.items():
                        if topic not in seen_topics:
                            normalized_items.append(
                                self._normalize_roadmap_item(
                                    {}, s_info, unresolved_by_topic, daily_minutes
                                )
                            )

                    if normalized_items:
                        roadmap = normalized_items
                        generation_method = "groq_ai"
                    else:
                        ai_fallback_reason = "AI output did not match required career topics."
                else:
                    ai_fallback_reason = "AI returned invalid roadmap JSON structure."

        except Exception as error:
            ai_fallback_reason = f"{type(error).__name__}: {error}"
            print("Roadmap AI fallback:", ai_fallback_reason)

        skill_gaps = [
            skill
            for skill in analysis["skills"]
            if skill["status"] != "target_reached"
        ]

        # Check latest roadmap for this (student_id, selected_role) to avoid duplicate inserts
        latest = db.execute(
            """
            SELECT id, readiness_score, skill_gaps_json, roadmap_json
            FROM placement_roadmaps
            WHERE student_id = ? AND LOWER(target_role) = LOWER(?)
            ORDER BY id DESC
            LIMIT 1
            """,
            (student_id, selected_role),
        ).fetchone()

        new_gaps_json = json.dumps(skill_gaps)
        new_roadmap_json = json.dumps(roadmap)

        should_insert = (
            force
            or latest is None
            or abs(float(latest["readiness_score"]) - float(analysis["readiness_score"])) > 0.01
            or latest["skill_gaps_json"] != new_gaps_json
        )

        if should_insert:
            cursor = db.execute(
                """
                INSERT INTO placement_roadmaps
                (student_id, target_role, readiness_score, skill_gaps_json, roadmap_json)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    student_id,
                    selected_role,
                    analysis["readiness_score"],
                    new_gaps_json,
                    new_roadmap_json,
                ),
            )
            roadmap_id = cursor.lastrowid
        else:
            # Preserve completion flags if user hasn't forced regeneration and gaps didn't change
            try:
                old_items = json.loads(latest["roadmap_json"] or "[]")
                old_done = {i.get("topic"): bool(i.get("completed")) for i in old_items}
                for item in roadmap:
                    if item["topic"] in old_done:
                        item["completed"] = old_done[item["topic"]]
                new_roadmap_json = json.dumps(roadmap)
            except Exception:
                pass
            db.execute(
                """
                UPDATE placement_roadmaps
                SET readiness_score = ?, roadmap_json = ?
                WHERE id = ?
                """,
                (analysis["readiness_score"], new_roadmap_json, latest["id"]),
            )
            roadmap_id = latest["id"]

        db.commit()
        progress = self._compute_progress_summary(roadmap)

        return {
            "success": True,
            "roadmap_id": roadmap_id,
            "target_role": selected_role,
            "readiness_score": analysis["readiness_score"],
            "readiness_threshold": analysis["readiness_threshold"],
            "placement_ready": analysis["placement_ready"],
            "roadmap": roadmap,
            "progress": progress,
            "generation_method": generation_method,
            "ai_fallback_reason": ai_fallback_reason,
        }

    # --------------------------------------------------
    # GET LATEST ROADMAP
    # --------------------------------------------------

    def get_latest_roadmap(self, student_id, role_name=None):
        db = get_db_connection()
        student = self._get_student(db, student_id)
        selected_role = role_name or student["target_role"] or "Full Stack Developer"

        roadmap = db.execute(
            """
            SELECT *
            FROM placement_roadmaps
            WHERE student_id = ? AND LOWER(target_role) = LOWER(?)
            ORDER BY id DESC
            LIMIT 1
            """,
            (student_id, selected_role),
        ).fetchone()

        history_count = db.execute(
            """
            SELECT COUNT(*) AS cnt
            FROM placement_roadmaps
            WHERE student_id = ? AND LOWER(target_role) = LOWER(?)
            """,
            (student_id, selected_role),
        ).fetchone()["cnt"]

        if not roadmap:
            return {
                "success": True,
                "target_role": selected_role,
                "roadmap": None,
                "history_count": 0,
                "message": f"No placement roadmap generated yet for {selected_role}.",
            }

        result = dict(roadmap)
        result["skill_gaps"] = json.loads(result.pop("skill_gaps_json") or "[]")
        raw_items = json.loads(result.pop("roadmap_json") or "[]")
        items = []
        for idx, item in enumerate(raw_items):
            normalized_item = dict(item)
            normalized_item["index"] = idx
            normalized_item["phase"] = self._normalize_phase(item.get("phase"))
            normalized_item["completed"] = bool(item.get("completed", False))
            items.append(normalized_item)

        from services.task_verifier import TaskVerifierService

        items = TaskVerifierService().attach_verifications_to_roadmap(
            student_id, int(result["id"]), items
        )
        result["roadmap"] = items
        result["progress"] = self._compute_progress_summary(items)
        result["history_count"] = history_count

        return {
            "success": True,
            "target_role": selected_role,
            "roadmap": self._serialize_datetime(result),
        }

    # --------------------------------------------------
    # GET LEARNING RESOURCES
    # --------------------------------------------------

    def get_learning_resources(self, student_id, role_name=None):
        db = get_db_connection()
        student = self._get_student(db, student_id)
        selected_role = role_name or student["target_role"] or "Full Stack Developer"
        role = self._get_role(db, selected_role)
        analysis = self._analyze_role(student_id, role)

        faiss_store = FAISSStore()
        tracker = ResourceTrackerService()
        allowed_topics = [s["topic"] for s in analysis["skills"]]
        dashboard = tracker.get_resources_dashboard(student_id, allowed_topics=allowed_topics)
        tracked_by_topic: dict[str, list[dict]] = {}
        for res_item in dashboard["resources"]:
            tracked_by_topic.setdefault(res_item["topic"], []).append(res_item)

        resources = []

        for skill in analysis["skills"]:
            topic = skill["topic"]
            try:
                semantic_tips = faiss_store.search(topic, top_k=2, topic=topic)
            except Exception:
                semantic_tips = []

            resources.append(
                {
                    "topic": topic,
                    "current_mastery": skill["current_mastery"],
                    "target_mastery": skill["target_mastery"],
                    "status": skill["status"],
                    "resources": tracked_by_topic.get(
                        topic, self.RESOURCE_MAP.get(topic, [])
                    ),
                    "semantic_tips": [
                        {
                            "title": tip.get("title"),
                            "doc_type": tip.get("doc_type"),
                            "content": tip.get("content"),
                        }
                        for tip in semantic_tips
                    ],
                }
            )

        return {
            "success": True,
            "target_role": selected_role,
            "resources": resources,
            "resource_dashboard": dashboard,
        }

    # --------------------------------------------------
    # GENERATE INTERVIEW QUESTIONS
    # --------------------------------------------------

    def generate_interview_questions(self, student_id, role_name=None):
        db = get_db_connection()
        student = self._get_student(db, student_id)
        selected_role = role_name or student["target_role"] or "Full Stack Developer"
        role = self._get_role(db, selected_role)
        analysis = self._analyze_role(student_id, role)

        allowed_topics = [skill["topic"] for skill in analysis["skills"]]

        fallback_questions = [
            {
                "topic": topic,
                "difficulty": "Beginner",
                "question": f"Explain the core concepts of {topic} and describe one practical project example.",
                "explanation": f"Focus on defining {topic}, explaining when to use it, and walking through a real implementation.",
            }
            for topic in allowed_topics
        ]

        questions = fallback_questions
        generation_method = "rule_based_fallback"

        try:
            ai = GroqClient()
            if ai.is_configured():
                system_prompt = (
                    "You are a technical placement interviewer. "
                    "Generate relevant interview questions with concise answer explanations. "
                    "Return only valid JSON."
                )

                user_prompt = (
                    "Generate exactly 5 technical interview questions "
                    f"for this career role: {selected_role}.\n\n"
                    f"Allowed topics:\n{json.dumps(allowed_topics)}\n\n"
                    "Rules:\n"
                    "1. Use only the allowed topics.\n"
                    "2. Each question must contain topic, difficulty, question, explanation.\n"
                    "3. Difficulty must be Beginner, Intermediate, or Advanced.\n"
                    "4. Return only a JSON array.\n"
                )

                response = ai.generate_response(system_prompt, user_prompt)
                cleaned = re.sub(
                    r"```(?:json)?|```", "", response, flags=re.IGNORECASE
                ).strip()

                try:
                    generated = json.loads(cleaned)
                except json.JSONDecodeError:
                    start = cleaned.find("[")
                    end = cleaned.rfind("]")
                    if start != -1 and end > start:
                        generated = json.loads(cleaned[start : end + 1])
                    else:
                        raise

                valid_questions = (
                    isinstance(generated, list)
                    and len(generated) >= 3
                    and all(
                        isinstance(item, dict)
                        and item.get("topic") in allowed_topics
                        and isinstance(item.get("question"), str)
                        and bool(item["question"].strip())
                        and item.get("difficulty")
                        in ["Beginner", "Intermediate", "Advanced"]
                        for item in generated
                    )
                )

                if valid_questions:
                    for item in generated[:5]:
                        item.setdefault(
                            "explanation",
                            f"Review core principles and tradeoffs in {item['topic']}.",
                        )
                    questions = generated[:5]
                    generation_method = "groq_ai"

        except Exception as error:
            print("Interview question AI fallback:", error)

        return {
            "success": True,
            "target_role": selected_role,
            "questions": questions,
            "generation_method": generation_method,
        }

    # --------------------------------------------------
    # CAREER OVERVIEW & MILESTONE TOGGLE
    # --------------------------------------------------

    def get_career_overview(self, student_id):
        db = get_db_connection()
        student = self._get_student(db, student_id)
        roles = db.execute("SELECT * FROM career_roles ORDER BY role_name").fetchall()

        available_roles = []
        for role in roles:
            role_data = dict(role)
            role_data["required_skills"] = json.loads(
                role_data.pop("required_skills_json")
            )
            available_roles.append(role_data)

        latest = self.get_latest_roadmap(student_id, role_name=student["target_role"])

        return {
            "success": True,
            "target_role": student["target_role"],
            "available_roles": available_roles,
            "latest_roadmap": latest.get("roadmap"),
        }
