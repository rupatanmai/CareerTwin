
"""
Feature 6: Practical Skill Assessment Service.
Evaluates student answers using Groq AI with a rule-based fallback,
saves attempts, records mistakes, resolves demonstrated concepts,
and updates learner behaviour.
"""

import json
import re
from datetime import date, timedelta

from database.db import get_db_connection
from ai.groq_client import GroqClient
from ai.chroma_store import ChromaStore


class SkillAssessmentService:
    """Manages practical assessments and student performance."""

    def list_assessments(self) -> list[dict]:
        db = get_db_connection()

        rows = db.execute(
            """
            SELECT a.id, a.title, a.assessment_type, a.difficulty, a.prompt,
                   t.id AS topic_id, t.name AS topic_name, t.category
            FROM assessments a
            JOIN topics t ON a.topic_id = t.id
            ORDER BY a.id ASC
            """
        ).fetchall()

        return [dict(row) for row in rows]

    def get_student_attempts(self, student_id: int) -> list[dict]:
        db = get_db_connection()

        rows = db.execute(
            """
            SELECT aa.id, aa.assessment_id, aa.score, aa.time_taken_sec,
                   aa.ai_feedback, aa.created_at, a.title,
                   t.name AS topic_name
            FROM assessment_attempts aa
            JOIN assessments a ON aa.assessment_id = a.id
            JOIN topics t ON aa.topic_id = t.id
            WHERE aa.student_id = ?
            ORDER BY aa.created_at DESC
            """,
            (student_id,),
        ).fetchall()

        return [dict(row) for row in rows]

    def evaluate_answer(
        self,
        assessment_id: int,
        answer: str,
        expected_concepts: list,
        assessment_prompt: str = ""
    ) -> dict:
        """Evaluate student answers using Groq AI."""

        try:
            groq = GroqClient()

            system_prompt = """
You are CareerTwin, an expert technical assessment evaluator.

Evaluate the student's answer fairly using the question
and expected concepts.

Return ONLY valid JSON in this format:
{
    "message": "Short constructive feedback",
    "matched_concepts": [],
    "missing_concepts": []
}

Rules:
1. Use only the exact concept names provided.
2. Accept logically correct explanations and equivalent code.
3. Do not give credit for concepts not demonstrated.
4. Be fair and encouraging.
5. Do not include Markdown outside the JSON.
"""

            user_prompt = f"""
Assessment question:
{assessment_prompt}

Expected concepts:
{json.dumps(expected_concepts)}

Student answer:
{answer}

Evaluate the answer.
"""

            raw_response = groq.generate_response(
                system_prompt,
                user_prompt
            )

            match = re.search(
                r"\{.*\}",
                raw_response,
                re.DOTALL
            )

            if not match:
                raise ValueError("Invalid JSON response from Groq.")

            result = json.loads(match.group(0))

            matched_raw = result.get("matched_concepts", [])

            if not isinstance(matched_raw, list):
                raise ValueError("Invalid matched concepts.")

            matched = [
                concept for concept in expected_concepts
                if concept in matched_raw
            ]

            missing = [
                concept for concept in expected_concepts
                if concept not in matched
            ]

            score = (
                round(
                    len(matched) / len(expected_concepts) * 100,
                    2
                )
                if expected_concepts else 0
            )

            return {
                "message": str(
                    result.get(
                        "message",
                        "Your answer has been evaluated."
                    )
                ),
                "score": score,
                "matched_concepts": matched,
                "missing_concepts": missing,
                "evaluation_type": "Groq AI evaluation"
            }

        except Exception as error:
            print(
                "Groq evaluation failed. "
                f"Using rule-based fallback: {error}"
            )

            feedback = self._evaluate_answer_rule_based(
                assessment_id,
                answer,
                expected_concepts
            )

            feedback["evaluation_type"] = (
                "Rule-based fallback (Groq unavailable)"
            )

            return feedback

    def _evaluate_answer_rule_based(
        self,
        assessment_id: int,
        answer: str,
        expected_concepts: list
    ) -> dict:
        """Fallback evaluation using concept-based checks."""

        answer_lower = answer.lower()

        checks = {
            1: [
                r"\bfor\b",
                r"\bdict(?:ionary)?\b|\{\}",
                r"\.get\s*\(|\bif\b",
                r"\breturn\b",
            ],
            2: [
                r"\bselect\b",
                r"\bjoin\b",
                r"completion_status|completed",
                r"\bgroup\s+by\b",
            ],
            3: [
                r"@[\w.]*route|\.route\s*\(",
                r"\bjsonify\b",
                r"\b404\b",
                r"\bsqlite\b|\bselect\b",
            ],
            4: [
                r"\busestate\b",
                r"\buseeffect\b",
                r"\bfetch\s*\(",
                r"\bloading\b",
            ],
        }

        patterns = checks.get(assessment_id, [])

        matched = []
        missing = []

        for index, concept in enumerate(expected_concepts):
            pattern = (
                patterns[index]
                if index < len(patterns)
                else None
            )

            if pattern and re.search(pattern, answer_lower):
                matched.append(concept)
            else:
                missing.append(concept)

        score = (
            round(
                len(matched) / len(expected_concepts) * 100,
                2
            )
            if expected_concepts else 0
        )

        if score >= 80:
            message = (
                "Good work! You covered most of the expected concepts."
            )
        elif score >= 50:
            message = (
                "Good attempt. Some important concepts are still missing."
            )
        else:
            message = (
                "Keep practising. Review the missing concepts and try again."
            )

        return {
            "message": message,
            "score": score,
            "matched_concepts": matched,
            "missing_concepts": missing,
            "evaluation_type": "Rule-based concept evaluation",
        }

    def submit_attempt(
        self,
        student_id: int,
        assessment_id: int,
        answer: str,
        time_taken_sec: int = 0
    ) -> tuple[dict, int]:
        """Evaluate and save an assessment attempt."""

        db = get_db_connection()

        student = db.execute(
            "SELECT id FROM students WHERE id = ?",
            (student_id,),
        ).fetchone()

        if not student:
            return {"error": "Student not found."}, 404

        assessment = db.execute(
            """
            SELECT id, topic_id, title, prompt, expected_concepts_json
            FROM assessments
            WHERE id = ?
            """,
            (assessment_id,),
        ).fetchone()

        if not assessment:
            return {"error": "Assessment not found."}, 404

        expected_concepts = json.loads(
            assessment["expected_concepts_json"] or "[]"
        )

        feedback = self.evaluate_answer(
            assessment_id,
            answer,
            expected_concepts,
            assessment["prompt"]
        )

        # Save the current assessment attempt.
        cursor = db.execute(
            """
            INSERT INTO assessment_attempts
            (
                student_id,
                assessment_id,
                topic_id,
                submitted_answer,
                score,
                time_taken_sec,
                ai_feedback
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                student_id,
                assessment_id,
                assessment["topic_id"],
                answer,
                feedback["score"],
                time_taken_sec,
                json.dumps(feedback),
            ),
        )

        attempt_id = cursor.lastrowid

        # Resolve old mistakes when the same concepts are demonstrated
        # correctly in a later assessment for the same topic.
        for concept in feedback["matched_concepts"]:

            db.execute(
                """
                UPDATE mistake_logs
                SET resolved = 1
                WHERE student_id = ?
                  AND topic_id = ?
                  AND mistake_type = 'concept_gap'
                  AND mistake_detail = ?
                  AND resolved = 0
                """,
                (
                    student_id,
                    assessment["topic_id"],
                    "Needs improvement in: " + concept,
                ),
            )

        # Record concepts that are still missing in this attempt.
        for concept in feedback["missing_concepts"]:

            severity = (
                "high" if feedback["score"] < 50 else "medium"
            )

            db.execute(
                """
                INSERT INTO mistake_logs
                (
                    student_id,
                    topic_id,
                    attempt_id,
                    mistake_type,
                    mistake_detail,
                    severity
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    student_id,
                    assessment["topic_id"],
                    attempt_id,
                    "concept_gap",
                    "Needs improvement in: " + concept,
                    severity,
                ),
            )

        # Create behaviour profile if it does not exist.
        db.execute(
            """
            INSERT OR IGNORE INTO learner_behaviour_profiles (student_id)
            VALUES (?)
            """,
            (student_id,),
        )

        # Calculate average assessment mastery.
        mastery_row = db.execute(
            """
            SELECT AVG(score) AS average_score
            FROM assessment_attempts
            WHERE student_id = ?
            """,
            (student_id,),
        ).fetchone()

        mastery = mastery_row["average_score"] or 0

        # Identify weak topics using average scores and active mistakes.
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
                ROUND(ts.average_score, 2) AS average_score,
                COALESCE(ut.unresolved_count, 0) AS unresolved_count
            FROM topics t
            LEFT JOIN topic_scores ts
                ON t.id = ts.topic_id
            LEFT JOIN unresolved_topics ut
                ON t.id = ut.topic_id
            WHERE
                (ts.average_score IS NOT NULL AND ts.average_score < 70)
                OR COALESCE(ut.unresolved_count, 0) > 0
            ORDER BY
                CASE
                    WHEN COALESCE(ut.unresolved_count, 0) > 0 THEN 0
                    ELSE 1
                END,
                ts.average_score ASC
            """,
            (student_id, student_id),
        ).fetchall()

        weak_topic_names = [
            row["name"] for row in weak_topics
        ]

        # Count unresolved mistakes.
        unresolved_count = db.execute(
            """
            SELECT COUNT(*) AS total
            FROM mistake_logs
            WHERE student_id = ? AND resolved = 0
            """,
            (student_id,),
        ).fetchone()["total"]

        # Count resolved historical mistakes.
        resolved_count = db.execute(
            """
            SELECT COUNT(*) AS total
            FROM mistake_logs
            WHERE student_id = ? AND resolved = 1
            """,
            (student_id,),
        ).fetchone()["total"]

        mistake_pattern = (
            "Concept gaps" if unresolved_count > 0 else "None yet"
        )

        summary = (
            f"Assessment mastery is {round(mastery, 2)}%. "
            f"There are {unresolved_count} unresolved concept gaps."
        )

        # Update assessment-related behaviour information.
        db.execute(
            """
            UPDATE learner_behaviour_profiles
            SET overall_mastery = ?,
                weakest_topics_json = ?,
                dominant_mistake_pattern = ?,
                behaviour_summary = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE student_id = ?
            """,
            (
                round(mastery, 2),
                json.dumps(weak_topic_names),
                mistake_pattern,
                summary,
                student_id,
            ),
        )

        # Ensure assessed topic is tracked in knowledge_retention for spaced repetition
        existing_ret = db.execute(
            "SELECT id FROM knowledge_retention WHERE student_id = ? AND topic_id = ?",
            (student_id, assessment["topic_id"]),
        ).fetchone()
        if not existing_ret:
            initial_strength = max(40.0, min(95.0, float(feedback["score"])))
            next_rev = (date.today() + timedelta(days=1 if initial_strength < 75 else 3)).isoformat()
            db.execute(
                """
                INSERT INTO knowledge_retention
                    (student_id, topic_id, memory_strength, repetition_count, next_review_date)
                VALUES (?, ?, ?, 1, ?)
                """,
                (student_id, assessment["topic_id"], round(initial_strength, 2), next_rev),
            )

        db.commit()

        # Persist semantic reflection to ChromaDB (non-fatal)
        try:
            ChromaStore().add_memory(
                student_id=student_id,
                text=(
                    f"Assessment '{assessment['title']}': score {feedback['score']}%. "
                    f"Matched: {feedback['matched_concepts']}. Missing: {feedback['missing_concepts']}."
                ),
                topic=assessment["title"],
                doc_type="assessment_reflection",
                memory_id=f"attempt_{student_id}_{attempt_id}",
            )
        except Exception:
            pass

        return {
            "message": "Assessment submitted successfully.",
            "attempt_id": attempt_id,
            "assessment_title": assessment["title"],
            "feedback": feedback,
            "learner_mastery": round(mastery, 2),
            "weakest_topics": weak_topic_names,
            "unresolved_mistakes": unresolved_count,
            "resolved_mistakes": resolved_count,
        }, 201
