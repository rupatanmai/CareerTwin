"""
FAISS Vector Database Store.
Purpose: Ultra-fast similarity search across curated learning resources,
remedial exercises, and interview questions from data/knowledge_base.json.
"""

from __future__ import annotations

import json
import os
import threading
from pathlib import Path
from typing import Optional

from ai.embeddings import HuggingFaceEmbedder
from config import Config


class FAISSStore:
    """Manages FAISS IndexFlatIP persistence and top-K semantic retrieval."""

    _lock = threading.Lock()
    _index = None
    _documents: list[dict] = []

    def __init__(self, embedder: HuggingFaceEmbedder | None = None):
        self.index_dir = Path(Config.FAISS_INDEX_DIR)
        self.knowledge_base_path = Path(Config.KNOWLEDGE_BASE_PATH)
        self.embedder = embedder or HuggingFaceEmbedder()
        self.index_file = self.index_dir / "careertwin.faiss"
        self.meta_file = self.index_dir / "metadata.json"

    def _load_knowledge_base(self) -> list[dict]:
        """Read documents from knowledge_base.json."""
        if not self.knowledge_base_path.exists():
            return []
        with open(self.knowledge_base_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, list) else []

    def build_index(self, force: bool = False) -> int:
        """Build or load the persisted FAISS index from knowledge_base.json."""
        import faiss
        import numpy as np

        with FAISSStore._lock:
            kb_docs = self._load_knowledge_base()
            if (
                not force
                and FAISSStore._index is not None
                and len(FAISSStore._documents) == len(kb_docs)
            ):
                return len(FAISSStore._documents)

            if (
                not force
                and self.index_file.exists()
                and self.meta_file.exists()
            ):
                try:
                    with open(self.meta_file, "r", encoding="utf-8") as f:
                        saved_docs = json.load(f)
                    if len(saved_docs) == len(kb_docs):
                        FAISSStore._index = faiss.read_index(str(self.index_file))
                        FAISSStore._documents = saved_docs
                        return len(saved_docs)
                except Exception:
                    pass

            if not kb_docs:
                FAISSStore._index = None
                FAISSStore._documents = []
                return 0

            texts = [
                f"{doc.get('topic', '')} | {doc.get('doc_type', '')} | "
                f"{doc.get('title', '')}: {doc.get('content', '')}"
                for doc in kb_docs
            ]
            vectors = self.embedder.embed_texts(texts)
            matrix = np.array(vectors, dtype="float32")
            if matrix.ndim != 2 or matrix.shape[0] == 0:
                return 0

            index = faiss.IndexFlatIP(matrix.shape[1])
            index.add(matrix)

            os.makedirs(self.index_dir, exist_ok=True)
            faiss.write_index(index, str(self.index_file))
            with open(self.meta_file, "w", encoding="utf-8") as f:
                json.dump(kb_docs, f, indent=2)

            FAISSStore._index = index
            FAISSStore._documents = kb_docs
            return len(kb_docs)

    def get_status(self) -> dict:
        """Report FAISS store status and indexed document count."""
        doc_count = len(FAISSStore._documents)
        if doc_count == 0 and self.meta_file.exists():
            try:
                with open(self.meta_file, "r", encoding="utf-8") as f:
                    doc_count = len(json.load(f))
            except Exception:
                doc_count = 0

        return {
            "vector_db": "FAISS",
            "index_dir": str(self.index_dir),
            "embedding_model": self.embedder.model_name,
            "dimension": self.embedder.dimension,
            "indexed_documents": doc_count,
            "ready": self.index_file.exists() or FAISSStore._index is not None,
        }

    def search(
        self,
        query: str,
        top_k: int = 3,
        topic: Optional[str] = None,
        doc_type: Optional[str] = None,
    ) -> list[dict]:
        """Semantic similarity search over learning resources and exercises."""
        if not query or not query.strip():
            return []

        try:
            import numpy as np

            count = self.build_index()
            if count == 0 or FAISSStore._index is None:
                return []

            query_vec = np.array([self.embedder.embed_query(query)], dtype="float32")
            search_k = min(count, max(top_k * 3, top_k))
            scores, indices = FAISSStore._index.search(query_vec, search_k)

            results = []
            for score, idx in zip(scores[0], indices[0]):
                if idx < 0 or idx >= len(FAISSStore._documents):
                    continue
                doc = dict(FAISSStore._documents[idx])
                if topic and doc.get("topic", "").lower() != topic.lower():
                    continue
                if doc_type and doc.get("doc_type", "").lower() != doc_type.lower():
                    continue
                doc["similarity_score"] = round(float(score), 4)
                results.append(doc)
                if len(results) >= top_k:
                    break

            return results
        except Exception as exc:
            print(f"FAISS search fallback (non-fatal): {exc}")
            return self._keyword_fallback(query, top_k=top_k, topic=topic, doc_type=doc_type)

    def _keyword_fallback(
        self,
        query: str,
        top_k: int = 3,
        topic: Optional[str] = None,
        doc_type: Optional[str] = None,
    ) -> list[dict]:
        """Lightweight keyword fallback if embedding model cannot be loaded."""
        docs = self._load_knowledge_base()
        terms = {w.lower() for w in query.split() if len(w) > 2}
        scored = []
        for doc in docs:
            if topic and doc.get("topic", "").lower() != topic.lower():
                continue
            if doc_type and doc.get("doc_type", "").lower() != doc_type.lower():
                continue
            haystack = f"{doc.get('topic', '')} {doc.get('title', '')} {doc.get('content', '')}".lower()
            hits = sum(1 for t in terms if t in haystack)
            scored.append((hits, doc))
        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [dict(doc, similarity_score=float(hits)) for hits, doc in scored[:top_k]]
