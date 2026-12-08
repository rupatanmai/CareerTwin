"""
Prometheus Metrics Registry for CareerTwin (Stage 8: Monitoring).
Exposes HTTP throughput/latency, AI inference metrics (Groq LLM + Hugging Face
Base/Fine-tuned embeddings), and active MLflow model metadata at /metrics.
"""

from __future__ import annotations

import time
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    Counter,
    Gauge,
    Histogram,
    generate_latest,
)

HTTP_REQUESTS_TOTAL = Counter(
    "careertwin_http_requests_total",
    "Total HTTP requests processed by CareerTwin API",
    ["method", "path", "status"],
)

HTTP_REQUEST_DURATION_SECONDS = Histogram(
    "careertwin_http_request_duration_seconds",
    "HTTP request latency in seconds",
    ["method", "path"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0),
)

HTTP_IN_FLIGHT_REQUESTS = Gauge(
    "careertwin_http_in_flight_requests",
    "Number of HTTP requests currently in progress",
)

AI_INFERENCE_REQUESTS_TOTAL = Counter(
    "careertwin_ai_inference_requests_total",
    "Total AI / embedding inference calls",
    ["provider", "model", "status"],
)

AI_INFERENCE_DURATION_SECONDS = Histogram(
    "careertwin_ai_inference_duration_seconds",
    "Latency of AI / embedding inference calls in seconds",
    ["provider", "model"],
    buckets=(0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 15.0, 30.0),
)

MODEL_DEPLOYMENT_INFO = Gauge(
    "careertwin_model_info",
    "Active base/fine-tuned model state (1 = active)",
    ["base_model", "active_embedding_model", "is_finetuned", "llm_model"],
)

MLFLOW_BEST_SCORE = Gauge(
    "careertwin_finetuned_eval_top1_accuracy",
    "Latest recorded fine-tuned retrieval Top-1 accuracy from evaluation summary",
)


def observe_http_request(method: str, path: str, status_code: int, duration_sec: float) -> None:
    """Record a single HTTP request metric sample."""
    HTTP_REQUESTS_TOTAL.labels(
        method=str(method).upper(),
        path=str(path),
        status=str(status_code),
    ).inc()
    HTTP_REQUEST_DURATION_SECONDS.labels(
        method=str(method).upper(),
        path=str(path),
    ).observe(max(0.0, float(duration_sec)))


def observe_ai_inference(
    provider: str, model: str, duration_sec: float, success: bool = True
) -> None:
    """Record latency and outcome for an AI/embedding inference call."""
    status = "success" if success else "error"
    AI_INFERENCE_REQUESTS_TOTAL.labels(
        provider=str(provider), model=str(model), status=status
    ).inc()
    AI_INFERENCE_DURATION_SECONDS.labels(
        provider=str(provider), model=str(model)
    ).observe(max(0.0, float(duration_sec)))


def refresh_model_metrics() -> None:
    """Refresh active model gauges from Config and saved evaluation summary."""
    import json
    from pathlib import Path
    from config import Config

    finetuned_dir = Path(Config.FINETUNED_EMBEDDING_MODEL_DIR)
    is_finetuned = Config.USE_FINETUNED_EMBEDDINGS and (finetuned_dir / "modules.json").exists()
    active_emb = str(finetuned_dir.name) if is_finetuned else Config.HF_EMBEDDING_MODEL

    MODEL_DEPLOYMENT_INFO.clear()
    MODEL_DEPLOYMENT_INFO.labels(
        base_model=Config.HF_EMBEDDING_MODEL,
        active_embedding_model=active_emb,
        is_finetuned=str(is_finetuned).lower(),
        llm_model=Config.GROQ_MODEL,
    ).set(1)

    eval_file = finetuned_dir / "eval_summary.json"
    if eval_file.exists():
        try:
            with open(eval_file, "r", encoding="utf-8") as f:
                summary = json.load(f)
            top1 = summary.get("finetuned_metrics", {}).get("top1_accuracy")
            if top1 is not None:
                MLFLOW_BEST_SCORE.set(float(top1))
        except Exception:
            pass


def render_prometheus_metrics() -> tuple[bytes, str]:
    """Generate latest Prometheus exposition format bytes and content-type."""
    refresh_model_metrics()
    return generate_latest(), CONTENT_TYPE_LATEST


class Timer:
    """Simple helper context manager for timing code blocks."""

    def __enter__(self):
        self.start = time.perf_counter()
        self.elapsed = 0.0
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.elapsed = time.perf_counter() - self.start
