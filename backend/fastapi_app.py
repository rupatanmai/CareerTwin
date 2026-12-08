"""
FastAPI ASGI Application & Cloud Run Entrypoint for CareerTwin (Stage 4 + Stage 8).

Serves:
  - Native FastAPI MLOps, retrieval, and AI Companion v2 endpoints (/api/v2/*, /api/mlops/*)
  - Interactive OpenAPI Swagger UI (/docs, /redoc)
  - Prometheus metrics endpoint (/metrics)
  - Existing CareerTwin Flask REST API routes mounted cleanly via WSGIMiddleware at /
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.wsgi import WSGIMiddleware
from fastapi.responses import Response
from pydantic import BaseModel, Field

from ai.embeddings import HuggingFaceEmbedder
from ai.faiss_store import FAISSStore
from app import create_app as create_flask_app
from config import Config
from monitoring.metrics import (
    HTTP_IN_FLIGHT_REQUESTS,
    observe_http_request,
    render_prometheus_metrics,
)
from services.ai_companion import AICompanionService


class SemanticSearchRequest(BaseModel):
    query: str = Field(..., min_length=2, description="Natural-language learner query")
    top_k: int = Field(default=3, ge=1, le=10)
    topic: Optional[str] = None
    doc_type: Optional[str] = None


class CompanionChatRequest(BaseModel):
    student_id: int = Field(..., ge=1)
    message: str = Field(..., min_length=1)


def create_fastapi_app() -> FastAPI:
    """Build the unified FastAPI + mounted Flask ASGI application."""
    api = FastAPI(
        title="CareerTwin MLOps & Adaptive Learning API",
        description=(
            "FastAPI gateway for CareerTwin featuring Base & Fine-Tuned "
            "SentenceTransformer retrieval, MLflow experiment inspection, "
            "Prometheus telemetry, and mounted Flask REST APIs."
        ),
        version="2.0.0",
        docs_url="/docs",
        redoc_url="/redoc",
    )

    allowed_origins = list(
        dict.fromkeys(
            Config.CORS_ORIGINS
            + [
                "http://localhost:5173",
                "http://localhost:5174",
                "http://localhost:3000",
            ]
        )
    )

    api.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @api.middleware("http")
    async def prometheus_telemetry_middleware(request: Request, call_next):
        if request.url.path == "/metrics":
            return await call_next(request)

        HTTP_IN_FLIGHT_REQUESTS.inc()
        started = time.perf_counter()
        status_code = 500
        try:
            response = await call_next(request)
            status_code = response.status_code
            return response
        finally:
            HTTP_IN_FLIGHT_REQUESTS.dec()
            observe_http_request(
                request.method,
                request.url.path,
                status_code,
                time.perf_counter() - started,
            )

    @api.get("/health", tags=["Platform"])
    def platform_health():
        embedder = HuggingFaceEmbedder()
        return {
            "status": "ok",
            "service": "CareerTwin FastAPI Gateway",
            "port": Config.FASTAPI_PORT,
            "stages": {
                "base_model": Config.HF_EMBEDDING_MODEL,
                "llm_model": Config.GROQ_MODEL,
                "finetuning": embedder.get_status(),
                "experiment_tracking": {
                    "tool": "MLflow",
                    "tracking_uri": Config.MLFLOW_TRACKING_URI,
                    "experiment_name": Config.MLFLOW_EXPERIMENT_NAME,
                },
                "api_framework": "FastAPI + Mounted Flask WSGI",
                "monitoring": "/metrics (Prometheus)",
            },
        }

    @api.get("/metrics", tags=["Monitoring"])
    def prometheus_metrics():
        payload, content_type = render_prometheus_metrics()
        return Response(content=payload, media_type=content_type)

    @api.get("/api/mlops/status", tags=["MLOps"])
    def mlops_status():
        embedder = HuggingFaceEmbedder()
        eval_file = Path(Config.FINETUNED_EMBEDDING_MODEL_DIR) / "eval_summary.json"
        eval_summary = None
        if eval_file.exists():
            try:
                with open(eval_file, "r", encoding="utf-8") as f:
                    eval_summary = json.load(f)
            except Exception:
                eval_summary = None

        return {
            "base_models": {
                "embeddings": Config.HF_EMBEDDING_MODEL,
                "llm": Config.GROQ_MODEL,
            },
            "embedding_runtime": embedder.get_status(),
            "mlflow": {
                "tracking_uri": Config.MLFLOW_TRACKING_URI,
                "experiment_name": Config.MLFLOW_EXPERIMENT_NAME,
            },
            "latest_evaluation": eval_summary,
        }

    @api.get("/api/mlops/experiments", tags=["MLOps"])
    def list_mlflow_experiments(limit: int = 10):
        try:
            import mlflow
            from mlflow.tracking import MlflowClient

            mlflow.set_tracking_uri(Config.MLFLOW_TRACKING_URI)
            client = MlflowClient(tracking_uri=Config.MLFLOW_TRACKING_URI)
            exp = client.get_experiment_by_name(Config.MLFLOW_EXPERIMENT_NAME)
            if exp is None:
                return {
                    "experiment_name": Config.MLFLOW_EXPERIMENT_NAME,
                    "runs": [],
                }

            runs = client.search_runs(
                experiment_ids=[exp.experiment_id],
                order_by=["attributes.start_time DESC"],
                max_results=max(1, min(limit, 50)),
            )
            serialized = []
            for r in runs:
                serialized.append(
                    {
                        "run_id": r.info.run_id,
                        "run_name": r.info.run_name,
                        "status": r.info.status,
                        "start_time_ms": r.info.start_time,
                        "params": dict(r.data.params),
                        "metrics": dict(r.data.metrics),
                        "tags": dict(r.data.tags),
                    }
                )
            return {
                "experiment_name": Config.MLFLOW_EXPERIMENT_NAME,
                "experiment_id": exp.experiment_id,
                "runs": serialized,
            }
        except Exception as exc:
            raise HTTPException(status_code=500, detail=f"MLflow query failed: {exc}") from exc

    @api.post("/api/v2/embeddings/search", tags=["AI Retrieval"])
    def semantic_search(payload: SemanticSearchRequest):
        store = FAISSStore()
        results = store.search(
            query=payload.query,
            top_k=payload.top_k,
            topic=payload.topic,
            doc_type=payload.doc_type,
        )
        return {
            "query": payload.query,
            "model_info": store.embedder.get_status(),
            "count": len(results),
            "results": results,
        }

    flask_app = create_flask_app()

    @api.post("/api/v2/companion/chat", tags=["AI Companion"])
    def companion_chat_v2(payload: CompanionChatRequest):
        with flask_app.app_context():
            service = AICompanionService()
            result, status_code = service.chat(
                student_id=payload.student_id,
                user_message=payload.message,
            )
            if status_code >= 400:
                raise HTTPException(
                    status_code=status_code,
                    detail=result.get("error", "Companion request failed"),
                )
            return result

    api.mount("/", WSGIMiddleware(flask_app))
    return api


app = create_fastapi_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "fastapi_app:app",
        host=Config.FASTAPI_HOST,
        port=Config.FASTAPI_PORT,
        reload=Config.FLASK_DEBUG,
    )
