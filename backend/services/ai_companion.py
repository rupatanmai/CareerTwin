"""
Feature 9 (5): AI Learning Companion Service.
Combines shared SQLite3 Learner Behaviour Profile, ChromaDB student memory,
FAISS curriculum retrieval, and Groq Cloud API for personalized tutoring.
"""

from datetime import datetime
import json

from ai.chroma_store import ChromaStore
from ai.faiss_store import FAISSStore
from ai.groq_client import GroqClient
from database.db import get_db_connection
from services.behaviour_analyzer import BehaviourAnalyzerService


class AICompanionService:
    """Context-aware AI tutor backed by Groq + Hugging Face + FAISS + ChromaDB."""

    def __init__(self):
        self.groq = GroqClient()
        self.chroma = ChromaStore()
        self.faiss = FAISSStore()

    def get_chat_history(self, student_id: int) -> list[dict]:
        """Fetch saved companion conversation messages from SQLite3."""
        db = get_db_connection()
        rows = db.execute(
            """
            SELECT id, role, message, context_topics_json, created_at
            FROM companion_messages
            WHERE student_id = ?
            ORDER BY id ASC
            """,
            (student_id,),
        ).fetchall()

        messages = []
        for row in rows:
            item = dict(row)
            if hasattr(item.get("created_at"), "isoformat"):
                item["created_at"] = item["created_at"].isoformat()
            try:
                item["context_topics"] = json.loads(
                    item.pop("context_topics_json", "[]") or "[]"
                )
            except json.JSONDecodeError:
                item["context_topics"] = []
            messages.append(item)
        return messages

    def get_ai_stack_status(self) -> dict:
        """Return readiness status of Groq, Hugging Face, FAISS, and ChromaDB."""
        return {
            "groq_configured": self.groq.is_configured(),
            "groq_model": self.groq.model,
            "embeddings": self.faiss.embedder.get_status(),
            "faiss": self.faiss.get_status(),
            "chroma": self.chroma.get_status(),
        }

    def chat(self, student_id: int, user_message: str) -> tuple[dict, int]:
        """Generate a personalized AI response grounded in SQLite + FAISS + ChromaDB."""
        cleaned = (user_message or "").strip()
        if not cleaned:
            return {"error": "Message cannot be empty."}, 400

        db = get_db_connection()
        behaviour = BehaviourAnalyzerService().get_or_recompute_profile(student_id)
        if not behaviour:
            return {"error": "Student not found."}, 404

        student = behaviour["student"]
        weak_topics = behaviour.get("weakest_topics", [])

        # Recent assessment performance from SQLite
        recent_attempts = db.execute(
            """
            SELECT a.title, t.name AS topic_name, aa.score
            FROM assessment_attempts aa
            JOIN assessments a ON aa.assessment_id = a.id
            JOIN topics t ON aa.topic_id = t.id
            WHERE aa.student_id = ?
            ORDER BY aa.created_at DESC
            LIMIT 4
            """,
            (student_id,),
        ).fetchall()
        attempts_summary = [dict(r) for r in recent_attempts]

        # Retrieve relevant curriculum docs from FAISS and personal memory from ChromaDB
        faiss_docs = self.faiss.search(cleaned, top_k=3)
        chroma_memories = self.chroma.query_student_memory(student_id, cleaned, top_k=3)

        context_topics = list(
            dict.fromkeys(
                [d.get("topic") for d in faiss_docs if d.get("topic")] + weak_topics[:2]
            )
        )

        # Save user message immediately
        db.execute(
            """
            INSERT INTO companion_messages (student_id, role, message, context_topics_json)
            VALUES (?, 'user', ?, ?)
            """,
            (student_id, cleaned, json.dumps(context_topics)),
        )

        # Recent chat turns for continuity
        history_rows = db.execute(
            """
            SELECT role, message
            FROM companion_messages
            WHERE student_id = ?
            ORDER BY id DESC
            LIMIT 6
            """,
            (student_id,),
        ).fetchall()
        recent_turns = [dict(r) for r in reversed(history_rows)]

        student_context = {
            "name": student["name"],
            "target_role": student["target_role"],
            "experience_level": student["experience_level"],
            "technical_skills": student.get("technical_skills", []),
            "overall_mastery": behaviour["overall_mastery"],
            "consistency_score": behaviour["consistency_score"],
            "retention_health": behaviour["retention_health"],
            "weak_topics": weak_topics,
            "recent_assessments": attempts_summary,
        }

        generation_method = "groq_ai"
        try:
            if not self.groq.is_configured():
                raise RuntimeError("Groq API key not configured.")

            system_prompt = (
                "You are CareerTwin AI Learning Companion, a friendly, accurate tutor "
                "and career mentor for students.\n"
                "Rules:\n"
                "1. Ground advice in the provided student context, FAISS study references, "
                "and ChromaDB student memory.\n"
                "2. Never invent scores, assessments, or progress not present in student_context.\n"
                "3. Give clear, beginner-friendly explanations with practical examples.\n"
                "4. Keep responses concise and actionable."
            )

            user_prompt = (
                f"Student Context:\n{json.dumps(student_context, indent=2)}\n\n"
                f"FAISS Curriculum References:\n{json.dumps(faiss_docs, indent=2)}\n\n"
                f"ChromaDB Personal Memory:\n{json.dumps(chroma_memories, indent=2)}\n\n"
                f"Recent Conversation:\n{json.dumps(recent_turns[:-1], indent=2)}\n\n"
                f"Student Question:\n{cleaned}"
            )

            reply = self.groq.generate_response(system_prompt, user_prompt).strip()
            if not reply:
                raise RuntimeError("Empty response from Groq.")
        except Exception as exc:
            print(f"AI Companion fallback used: {exc}")
            generation_method = "rule_based_fallback"
            reply = self._build_fallback_reply(
                cleaned, student_context, faiss_docs, chroma_memories
            )

        cursor = db.execute(
            """
            INSERT INTO companion_messages (student_id, role, message, context_topics_json)
            VALUES (?, 'assistant', ?, ?)
            """,
            (student_id, reply, json.dumps(context_topics)),
        )
        assistant_msg_id = cursor.lastrowid
        db.commit()

        # Persist conversation insight into ChromaDB (non-fatal if offline)
        self.chroma.add_memory(
            student_id=student_id,
            text=f"Q: {cleaned} | A summary: {reply[:350]}",
            topic=context_topics[0] if context_topics else student["target_role"],
            doc_type="companion_qa",
            memory_id=f"chat_{student_id}_{assistant_msg_id}",
        )

        return {
            "success": True,
            "reply": reply,
            "generation_method": generation_method,
            "context_topics": context_topics,
            "faiss_references": [
                {"title": d.get("title"), "topic": d.get("topic")}
                for d in faiss_docs
            ],
            "chroma_memories_used": len(chroma_memories),
            "timestamp": datetime.utcnow().isoformat(),
        }, 200

    def _build_fallback_reply(
        self,
        question: str,
        student_context: dict,
        faiss_docs: list[dict],
        chroma_memories: list[dict],
    ) -> str:
        """Rule-based grounded fallback response when Groq API is unavailable."""
        lines = [
            f"Hi {student_context['name']}! Based on your profile targeting **{student_context['target_role']}** "
            f"(current mastery: {student_context['overall_mastery']}%):"
        ]
        if faiss_docs:
            lines.append("\nRelevant study guidance from your knowledge base:")
            for doc in faiss_docs[:2]:
                lines.append(f"- **{doc.get('title')}** ({doc.get('topic')}): {doc.get('content')}")
        if student_context.get("weak_topics"):
            lines.append(
                f"\nFocus suggestion: Prioritize {', '.join(student_context['weak_topics'])} in your adaptive routine."
            )
        if chroma_memories:
            lines.append(f"\nRelated note from your history: {chroma_memories[0]['content'][:180]}")
        if not faiss_docs:
            lines.append(
                "\nTip: Break the problem into small steps, test each function in Python/React, "
                "and verify your understanding with a Practical Skill Assessment."
            )
        return "\n".join(lines)
