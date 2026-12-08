"""
Hugging Face Embeddings Service.
Model: sentence-transformers/all-MiniLM-L6-v2 (384-dimensional dense vectors).
Shared by both FAISSStore and ChromaStore for consistent embedding dimensions.
"""

from __future__ import annotations

import threading
from typing import List

from config import Config


class HuggingFaceEmbedder:
    """Singleton-cached wrapper around Hugging Face SentenceTransformer."""

    _lock = threading.Lock()
    _shared_model = None
    _load_error: str | None = None

    def __init__(self):
        self.model_name = Config.HF_EMBEDDING_MODEL
        self.dimension = 384

    def _ensure_model(self):
        """Lazy-load SentenceTransformer once across the process."""
        if HuggingFaceEmbedder._shared_model is not None:
            return HuggingFaceEmbedder._shared_model

        with HuggingFaceEmbedder._lock:
            if HuggingFaceEmbedder._shared_model is not None:
                return HuggingFaceEmbedder._shared_model
            try:
                from sentence_transformers import SentenceTransformer

                kwargs = {}
                if Config.HF_TOKEN:
                    kwargs["token"] = Config.HF_TOKEN
                try:
                    # Prefer locally cached weights first to avoid network hangs
                    model = SentenceTransformer(
                        self.model_name, local_files_only=True, **kwargs
                    )
                except Exception:
                    model = SentenceTransformer(self.model_name, **kwargs)
                HuggingFaceEmbedder._shared_model = model
                HuggingFaceEmbedder._load_error = None
                dim = model.get_sentence_embedding_dimension()
                if dim:
                    self.dimension = int(dim)
            except Exception as exc:
                HuggingFaceEmbedder._load_error = f"{type(exc).__name__}: {exc}"
                raise RuntimeError(
                    f"Unable to load Hugging Face model '{self.model_name}': {exc}"
                ) from exc

        return HuggingFaceEmbedder._shared_model

    def get_status(self) -> dict:
        """Report embedding model configuration and load status."""
        return {
            "provider": "Hugging Face",
            "model": self.model_name,
            "dimension": self.dimension,
            "loaded": HuggingFaceEmbedder._shared_model is not None,
            "error": HuggingFaceEmbedder._load_error,
        }

    def embed_texts(self, texts: List[str]) -> List[List[float]]:
        """Encode a list of strings into L2-normalized 384-d float vectors."""
        cleaned = [str(t or "").strip() for t in texts]
        if not cleaned:
            return []

        model = self._ensure_model()
        vectors = model.encode(
            cleaned,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        return vectors.astype("float32").tolist()

    def embed_query(self, query: str) -> List[float]:
        """Encode a single search query into a normalized float vector."""
        vectors = self.embed_texts([query])
        return vectors[0] if vectors else []
