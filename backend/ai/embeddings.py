"""
Hugging Face Embeddings Service.
Model: sentence-transformers/all-MiniLM-L6-v2 (384-dimensional dense vectors).
Shared by both FAISSStore and ChromaStore for consistent embedding dimensions.
"""

from __future__ import annotations

import os
import threading
import time
from pathlib import Path
from typing import List

from config import Config


class HuggingFaceEmbedder:
    """Singleton-cached wrapper around Hugging Face SentenceTransformer (Base or Fine-Tuned)."""

    _lock = threading.Lock()
    _shared_model = None
    _shared_model_source: str | None = None
    _load_error: str | None = None

    def __init__(self):
        self.base_model_name = Config.HF_EMBEDDING_MODEL
        self.finetuned_dir = Path(Config.FINETUNED_EMBEDDING_MODEL_DIR)
        self.model_name = self._resolve_model_source()
        self.dimension = 384

    def _has_finetuned_model(self) -> bool:
        return (
            Config.USE_FINETUNED_EMBEDDINGS
            and (self.finetuned_dir / "modules.json").exists()
        )

    def _resolve_model_source(self) -> str:
        if self._has_finetuned_model():
            return str(self.finetuned_dir)
        return self.base_model_name

    def _ensure_model(self):
        """Lazy-load SentenceTransformer once across the process (reloading if source changes)."""
        target_source = self._resolve_model_source()
        if (
            HuggingFaceEmbedder._shared_model is not None
            and HuggingFaceEmbedder._shared_model_source == target_source
        ):
            self.model_name = target_source
            return HuggingFaceEmbedder._shared_model

        with HuggingFaceEmbedder._lock:
            target_source = self._resolve_model_source()
            if (
                HuggingFaceEmbedder._shared_model is not None
                and HuggingFaceEmbedder._shared_model_source == target_source
            ):
                self.model_name = target_source
                return HuggingFaceEmbedder._shared_model
            try:
                from sentence_transformers import SentenceTransformer

                kwargs = {}
                if Config.HF_TOKEN and not os.path.isdir(target_source):
                    kwargs["token"] = Config.HF_TOKEN
                try:
                    # Prefer locally cached or fine-tuned weights first
                    model = SentenceTransformer(
                        target_source, local_files_only=True, **kwargs
                    )
                except Exception:
                    model = SentenceTransformer(target_source, **kwargs)
                HuggingFaceEmbedder._shared_model = model
                HuggingFaceEmbedder._shared_model_source = target_source
                HuggingFaceEmbedder._load_error = None
                self.model_name = target_source
                dim = model.get_sentence_embedding_dimension()
                if dim:
                    self.dimension = int(dim)
            except Exception as exc:
                HuggingFaceEmbedder._load_error = f"{type(exc).__name__}: {exc}"
                raise RuntimeError(
                    f"Unable to load Hugging Face model '{target_source}': {exc}"
                ) from exc

        return HuggingFaceEmbedder._shared_model

    def get_status(self) -> dict:
        """Report base model, fine-tuned override, and load status."""
        active = self._resolve_model_source()
        return {
            "provider": "Hugging Face",
            "base_model": self.base_model_name,
            "model": active,
            "is_finetuned": self._has_finetuned_model(),
            "finetuned_dir": str(self.finetuned_dir),
            "dimension": self.dimension,
            "loaded": HuggingFaceEmbedder._shared_model is not None,
            "error": HuggingFaceEmbedder._load_error,
        }

    def embed_texts(self, texts: List[str]) -> List[List[float]]:
        """Encode a list of strings into L2-normalized 384-d float vectors."""
        cleaned = [str(t or "").strip() for t in texts]
        if not cleaned:
            return []

        started = time.perf_counter()
        model = self._ensure_model()
        vectors = model.encode(
            cleaned,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        duration = time.perf_counter() - started
        try:
            from monitoring.metrics import observe_ai_inference

            observe_ai_inference("embedding", self._resolve_model_source(), duration, True)
        except Exception:
            pass
        return vectors.astype("float32").tolist()

    def embed_query(self, query: str) -> List[float]:
        """Encode a single search query into a normalized float vector."""
        vectors = self.embed_texts([query])
        return vectors[0] if vectors else []
