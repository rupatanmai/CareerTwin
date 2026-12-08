"""
End-to-End Verification for CareerTwin's 8 MLOps & Deployment Stages:
1. Base model (Hugging Face MiniLM + Groq LLM)
2. Fine-tuning (SentenceTransformer domain fine-tuning)
3. Experiment tracking (MLflow)
4. API development (FastAPI + mounted Flask WSGI)
5. Containerization (Docker / Compose config verification)
6. Cloud deployment (Google Cloud Run manifests/scripts verification)
7. CI/CD (GitHub Actions workflow verification)
8. Monitoring (Prometheus /metrics + Grafana dashboard provisioning)
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


def test_base_and_finetuning_with_mlflow(tmp_path: Path):
    """Verify Stages 1, 2, 3: Base model fine-tuning + MLflow tracking."""
    from ml.dataset import build_finetuning_splits
    from ml.finetune_embeddings import run_finetuning

    train_pairs, eval_pairs, corpus_docs = build_finetuning_splits()
    assert len(train_pairs) >= 10
    assert len(eval_pairs) >= 6
    assert len(corpus_docs) >= 6

    model_out = tmp_path / "careertwin-minilm-test"
    mlflow_db = tmp_path / "mlruns_test.db"
    tracking_uri = f"sqlite:///{mlflow_db.as_posix()}"

    summary = run_finetuning(
        epochs=1,
        batch_size=8,
        learning_rate=2e-5,
        output_dir=str(model_out),
        tracking_uri=tracking_uri,
        experiment_name="careertwin-test-experiment",
    )

    assert (model_out / "modules.json").exists()
    assert (model_out / "eval_summary.json").exists()
    assert summary["base_model"] == "sentence-transformers/all-MiniLM-L6-v2"
    assert summary["mlflow_run_id"]
    assert 0.0 <= summary["base_metrics"]["top1_accuracy"] <= 1.0
    assert 0.0 <= summary["finetuned_metrics"]["top1_accuracy"] <= 1.0

    import mlflow
    from mlflow.tracking import MlflowClient

    mlflow.set_tracking_uri(tracking_uri)
    client = MlflowClient(tracking_uri=tracking_uri)
    run = client.get_run(summary["mlflow_run_id"])
    assert run.info.status == "FINISHED"
    assert "finetuned_top1_accuracy" in run.data.metrics
    assert "base_mrr" in run.data.metrics


def test_fastapi_endpoints_and_prometheus_metrics():
    """Verify Stages 4 & 8: FastAPI endpoints, mounted Flask API, and Prometheus /metrics."""
    import fastapi_app

    client = TestClient(fastapi_app.app)

    health = client.get("/health")
    assert health.status_code == 200
    body = health.json()
    assert body["status"] == "ok"
    assert "base_model" in body["stages"]
    assert "experiment_tracking" in body["stages"]

    docs = client.get("/docs")
    assert docs.status_code == 200

    mlops_status = client.get("/api/mlops/status")
    assert mlops_status.status_code == 200
    assert mlops_status.json()["base_models"]["embeddings"] == "sentence-transformers/all-MiniLM-L6-v2"

    search = client.post(
        "/api/v2/embeddings/search",
        json={"query": "How do I avoid KeyError with Python dictionary counts?", "top_k": 3},
    )
    assert search.status_code == 200
    search_data = search.json()
    assert search_data["count"] >= 1

    # Existing Flask routes must remain reachable through the FastAPI ASGI/WSGI bridge
    flask_health = client.get("/api/health")
    assert flask_health.status_code == 200
    assert flask_health.json()["service"] == "CareerTwin Backend API"

    # Prometheus metrics endpoint must include HTTP, AI inference, and model info metrics
    metrics = client.get("/metrics")
    assert metrics.status_code == 200
    text = metrics.text
    assert "careertwin_http_requests_total" in text
    assert "careertwin_model_info" in text
    assert "careertwin_ai_inference_requests_total" in text


def test_docker_cloudrun_cicd_and_monitoring_files_exist():
    """Verify Stages 5, 6, 7, 8 artifacts exist and Grafana dashboard is valid JSON."""
    expected_files = [
        REPO_ROOT / "docker-compose.yml",
        REPO_ROOT / "backend" / "Dockerfile",
        REPO_ROOT / "frontend" / "Dockerfile",
        REPO_ROOT / "frontend" / "nginx.conf",
        REPO_ROOT / "deploy" / "cloudrun" / "backend-service.yaml",
        REPO_ROOT / "deploy" / "cloudrun" / "frontend-service.yaml",
        REPO_ROOT / "deploy" / "cloudrun" / "deploy.sh",
        REPO_ROOT / "deploy" / "cloudrun" / "deploy.ps1",
        REPO_ROOT / ".github" / "workflows" / "ci-cd.yml",
        REPO_ROOT / "monitoring" / "prometheus" / "prometheus.yml",
        REPO_ROOT / "monitoring" / "grafana" / "provisioning" / "datasources" / "prometheus.yml",
        REPO_ROOT / "monitoring" / "grafana" / "provisioning" / "dashboards" / "dashboards.yml",
        REPO_ROOT / "monitoring" / "grafana" / "dashboards" / "careertwin-overview.json",
    ]
    for fpath in expected_files:
        assert fpath.exists(), f"Missing artifact: {fpath}"

    with open(
        REPO_ROOT / "monitoring" / "grafana" / "dashboards" / "careertwin-overview.json",
        "r",
        encoding="utf-8",
    ) as f:
        dashboard = json.load(f)
    assert dashboard["title"] == "CareerTwin API & AI Observability"
    assert len(dashboard["panels"]) >= 4
