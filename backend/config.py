"""
Central Configuration for CareerTwin Backend.
Loads all settings and API keys securely from backend/.env environment variables.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


class Config:
    """Application configuration loaded from environment variables."""

    SECRET_KEY = os.getenv("SECRET_KEY", "dev-careertwin-secret-key")
    FLASK_ENV = os.getenv("FLASK_ENV", "development")
    FLASK_DEBUG = os.getenv("FLASK_DEBUG", "True").lower() == "true"
    FLASK_HOST = os.getenv("FLASK_HOST", "0.0.0.0")
    FLASK_PORT = int(os.getenv("FLASK_PORT", "5000"))

    # Comma-separated frontend origins allowed by CORS
    CORS_ORIGINS = [
        origin.strip()
        for origin in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
        if origin.strip()
    ]

    # Single shared SQLite3 database path across all 8 features + career module
    SQLITE_DB_PATH = str(
        (BASE_DIR / os.getenv("SQLITE_DB_PATH", "data/careertwin.db")).resolve()
    )

    # AI & Embeddings (Base Model + Fine-Tuned Model + Groq LLM)
    GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
    GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
    HF_EMBEDDING_MODEL = os.getenv(
        "HF_EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2"
    )
    HF_TOKEN = os.getenv("HF_TOKEN", "")
    FINETUNED_EMBEDDING_MODEL_DIR = str(
        (
            BASE_DIR
            / os.getenv(
                "FINETUNED_EMBEDDING_MODEL_DIR",
                "models/careertwin-minilm-finetuned",
            )
        ).resolve()
    )
    USE_FINETUNED_EMBEDDINGS = (
        os.getenv("USE_FINETUNED_EMBEDDINGS", "True").lower() == "true"
    )

    # MLOps: MLflow Experiment Tracking & FastAPI Server
    MLFLOW_TRACKING_URI = os.getenv(
        "MLFLOW_TRACKING_URI",
        f"sqlite:///{(BASE_DIR / 'mlruns.db').resolve().as_posix()}",
    )
    MLFLOW_ARTIFACT_DIR = str((BASE_DIR / "mlruns").resolve())
    MLFLOW_EXPERIMENT_NAME = os.getenv(
        "MLFLOW_EXPERIMENT_NAME", "careertwin-embedding-finetuning"
    )
    FASTAPI_HOST = os.getenv("FASTAPI_HOST", "0.0.0.0")
    FASTAPI_PORT = int(os.getenv("FASTAPI_PORT", os.getenv("PORT", "8000")))

    # Vector Database storage paths
    FAISS_INDEX_DIR = str(
        (BASE_DIR / os.getenv("FAISS_INDEX_DIR", "data/faiss_index")).resolve()
    )
    CHROMA_DB_DIR = str(
        (BASE_DIR / os.getenv("CHROMA_DB_DIR", "data/chroma_db")).resolve()
    )
    KNOWLEDGE_BASE_PATH = str((BASE_DIR / "data/knowledge_base.json").resolve())

    # Live Users Presence & Session Security settings
    PRESENCE_ONLINE_TIMEOUT_SEC = int(
        os.getenv("PRESENCE_ONLINE_TIMEOUT_SEC", "60")
    )
    PRESENCE_AWAY_TIMEOUT_SEC = int(
        os.getenv("PRESENCE_AWAY_TIMEOUT_SEC", "180")
    )
    SESSION_TOKEN_MAX_AGE_SEC = int(
        os.getenv("SESSION_TOKEN_MAX_AGE_SEC", "86400")
    )

    # AI-Verified Task Completion Rules
    TASK_VERIFICATION_QUIZ_PASS_PCT = float(
        os.getenv("TASK_VERIFICATION_QUIZ_PASS_PCT", "70.0")
    )
    TASK_VERIFICATION_EXPLANATION_PASS_PCT = float(
        os.getenv("TASK_VERIFICATION_EXPLANATION_PASS_PCT", "60.0")
    )
