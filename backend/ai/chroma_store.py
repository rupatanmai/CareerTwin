"""
ChromaDB Persistent Vector Store.
Purpose: Persistent student-specific semantic memory (mistake history,
assessment reflections, AI companion context, and career notes)
filtered by `student_id` and metadata using Hugging Face 384-d embeddings.
"""

from __future__ import annotations

import os
import threading
import uuid
from datetime import datetime, timezone
from typing import Optional

from ai.embeddings import HuggingFaceEmbedder
from config import Config


class ChromaStore:
    """Manages persistent ChromaDB collections for personalized student memory."""

    _lock = threading.Lock()
    _client = None
    _collection = None

    COLLECTION_NAME = "careertwin_student_memory"

    def __init__(self, embedder: HuggingFaceEmbedder | None = None):
        self.persist_dir = Config.CHROMA_DB_DIR
        self.embedder = embedder or HuggingFaceEmbedder()

    def _get_collection(self):
        """Initialize persistent ChromaDB client and collection lazily."""
        if ChromaStore._collection is not None:
            return ChromaStore._collection

        with ChromaStore._lock:
            if ChromaStore._collection is not None:
                return ChromaStore._collection
            import chromadb

            os.makedirs(self.persist_dir, exist_ok=True)
            client = chromadb.PersistentClient(path=self.persist_dir)
            collection = client.get_or_create_collection(
                name=self.COLLECTION_NAME,
                metadata={"hnsw:space": "cosine", "dimension": self.embedder.dimension},
            )
            ChromaStore._client = client
            ChromaStore._collection = collection
            return collection

    def get_status(self) -> dict:
        """Report ChromaDB configuration and persisted record count."""
        count = 0
        ready = False
        error = None
        try:
            col = self._get_collection()
            count = col.count()
            ready = True
        except Exception as exc:
            error = f"{type(exc).__name__}: {exc}"

        return {
            "vector_db": "ChromaDB",
            "persist_dir": self.persist_dir,
            "collection": self.COLLECTION_NAME,
            "embedding_model": self.embedder.model_name,
            "dimension": self.embedder.dimension,
            "stored_memories": count,
            "ready": ready,
            "error": error,
        }

    def add_memory(
        self,
        student_id: int,
        text: str,
        topic: str = "General",
        doc_type: str = "companion_note",
        memory_id: Optional[str] = None,
    ) -> bool:
        """Persist a student-specific memory embedding into ChromaDB."""
        cleaned = (text or "").strip()
        if not cleaned:
            return False

        try:
            collection = self._get_collection()
            embedding = self.embedder.embed_query(cleaned)
            if not embedding:
                return False

            doc_id = memory_id or f"stu_{student_id}_{uuid.uuid4().hex[:12]}"
            collection.upsert(
                ids=[doc_id],
                embeddings=[embedding],
                documents=[cleaned],
                metadatas=[
                    {
                        "student_id": int(student_id),
                        "topic": str(topic or "General"),
                        "doc_type": str(doc_type or "companion_note"),
                        "created_at": datetime.now(timezone.utc).isoformat(),
                    }
                ],
            )
            return True
        except Exception as exc:
            print(f"ChromaDB add_memory skipped (non-fatal): {exc}")
            return False

    def query_student_memory(
        self,
        student_id: int,
        query: str,
        top_k: int = 3,
        doc_type: Optional[str] = None,
    ) -> list[dict]:
        """Retrieve relevant persisted memories isolated to a single student_id."""
        if not query or not query.strip():
            return []

        try:
            collection = self._get_collection()
            total = collection.count()
            if total == 0:
                return []

            query_vec = self.embedder.embed_query(query)
            if not query_vec:
                return []

            where_filter: dict
            if doc_type:
                where_filter = {
                    "$and": [
                        {"student_id": {"$eq": int(student_id)}},
                        {"doc_type": {"$eq": str(doc_type)}},
                    ]
                }
            else:
                where_filter = {"student_id": {"$eq": int(student_id)}}

            result = collection.query(
                query_embeddings=[query_vec],
                n_results=min(top_k, total),
                where=where_filter,
                include=["documents", "metadatas", "distances"],
            )

            docs = (result.get("documents") or [[]])[0]
            metas = (result.get("metadatas") or [[]])[0]
            dists = (result.get("distances") or [[]])[0]

            memories = []
            for doc, meta, dist in zip(docs, metas, dists):
                memories.append(
                    {
                        "content": doc,
                        "topic": (meta or {}).get("topic", "General"),
                        "doc_type": (meta or {}).get("doc_type", "memory"),
                        "created_at": (meta or {}).get("created_at", ""),
                        "similarity_score": round(max(0.0, 1.0 - float(dist)), 4),
                    }
                )
            return memories
        except Exception as exc:
            print(f"ChromaDB query fallback (non-fatal): {exc}")
            return []
