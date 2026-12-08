# CareerTwin — Agentic AI Adaptive Learning & Placement Platform

An integrated full-stack adaptive learning and career guidance platform powered by **React + Vite + Tailwind CSS + Recharts**, **Python + Flask + Gunicorn**, **SQLite3**, **Groq Cloud API**, **Hugging Face (`sentence-transformers/all-MiniLM-L6-v2`)**, **FAISS**, and **ChromaDB**.

## Core Modules & Features
1. **Student Setup & Profile Management** — Registration, profile switching, academic details, technical skills, learning preferences, and target career roles.
2. **Learner Behaviour Analysis (Central Engine)** — Real-time synthesis of assessment mastery, study consistency, retention health, mistake patterns, and Recharts analytics.
3. **Adaptive Learning Routine** — Personalized daily study schedules driven by weaknesses, due retention reviews, and target-role gaps, tracked in `task_history`.
4. **Daily Mission & Motivation System** — Adaptive daily XP missions, streaks, achievement badges, and duplicate-completion protection.
5. **Smart Study Consistency Monitor** — Study session logging, 14-day trend charts, weekly/monthly summaries, and missed-day tracking.
6. **Practical Skill Assessment** — Hands-on coding & scenario assessments evaluated via Groq AI (with rule-based concept fallback).
7. **Smart Weakness Detector** — Granular mistake logging, automatic resolution on re-assessment, and historical mistake preservation.
8. **Knowledge Retention Tracker** — Spaced-repetition tracking (`1, 3, 7, 14, 30` day intervals), +10% strength updates (capped at 100%), and `RetentionTracker.jsx` dashboard.
9. **AI Learning Companion** — Context-aware tutoring chat backed by Groq AI, FAISS curriculum retrieval, ChromaDB student memory, and SQLite progress.
10. **Career & Placement Assistance** — Role-specific readiness scoring, skill-gap analysis, AI placement roadmaps with AI-verified task completion, learning resource progress tracking, and interview preparation.

## Screenshots

### Authentication & Live Users
**Login Page & Real-Time Live Users Indicator**
![Login Page with Live Users](docs/screenshots/01-login-live-users.png)

### Student Setup & Learner Behaviour Hub
**Student Setup & Profile Management**
![Student Setup and Profile Management](docs/screenshots/11-student-setup-profile.png)

**Learner Behaviour Analysis Hub**
![Learner Behaviour Analysis Hub](docs/screenshots/02-behaviour-analysis-hub.jpg)

### Adaptive Routine, Missions & Assessments
**Adaptive Routine, Daily Missions & Consistency**
![Adaptive Routine and Daily Missions](docs/screenshots/03-routine-daily-missions.jpg)

**Practical Skill Assessment**
![Practical Skill Assessment](docs/screenshots/04-practical-skill-assessment.png)

**Smart Weakness Detector & Assessment History**
![Smart Weakness Detector and Assessment History](docs/screenshots/05-weakness-detector-history.png)

### Retention Tracker & AI Learning Companion
**Knowledge Retention Tracker**
![Knowledge Retention Tracker](docs/screenshots/06-knowledge-retention-tracker.png)

**AI Learning Companion**
![AI Learning Companion](docs/screenshots/07-ai-learning-companion.png)

### Career Guidance, Placement & AI-Verified Roadmap
**Career Guidance & Placement Dashboard**
![Career Guidance and Placement Dashboard](docs/screenshots/08-career-guidance-placement.jpg)

**Personalized Career Roadmap & AI-Verified Task Completion**
![Personalized Career Roadmap Task Verification](docs/screenshots/09-roadmap-task-verification.png)

**Dedicated Career Roadmap View**
![Dedicated Career Roadmap View](docs/screenshots/10-career-roadmap-view.png)

## MLOps & Production Architecture

1. **Base Model:**
   - **Embeddings / Curriculum Retrieval:** `sentence-transformers/all-MiniLM-L6-v2` (384-d Hugging Face Transformer, configured in `backend/ai/embeddings.py` & `backend/config.py`).
   - **Reasoning / Tutor LLM:** `llama-3.3-70b-versatile` via Groq Cloud API (`backend/ai/groq_client.py`).
2. **Fine-Tuning:**
   - Domain contrastive fine-tuning (`MultipleNegativesRankingLoss`) over CareerTwin query–curriculum pairs in `backend/ml/dataset.py` and `backend/ml/finetune_embeddings.py`.
   - Saves checkpoints to `backend/models/careertwin-minilm-finetuned/` and automatically switches `HuggingFaceEmbedder` to the fine-tuned model when available.
3. **Experiment Tracking (MLflow):**
   - `backend/ml/finetune_embeddings.py` logs hyperparameters, base vs. fine-tuned retrieval evaluation metrics (`top1_accuracy`, `top3_accuracy`, `mrr`, `mean_positive_cosine`), and evaluation artifacts to MLflow (`backend/mlruns.db`).
   - View experiments in MLflow UI (`mlflow ui --backend-store-uri sqlite:///mlruns.db --port 5001`) or query `GET /api/mlops/experiments`.
4. **API Development (FastAPI):**
   - `backend/fastapi_app.py` serves native FastAPI endpoints (`/health`, `/docs`, `/api/mlops/status`, `/api/mlops/experiments`, `/api/v2/embeddings/search`, `/api/v2/companion/chat`) and mounts the existing Flask REST API (`app.py`) via `WSGIMiddleware`.
5. **Cloud Deployment (Google Cloud Run):**
   - Knative / Cloud Run manifests (`deploy/cloudrun/backend-service.yaml`, `deploy/cloudrun/frontend-service.yaml`) and source buildpack deployment scripts (`deploy/cloudrun/deploy.sh`, `deploy/cloudrun/deploy.ps1`).
6. **CI/CD (GitHub Actions):**
   - `.github/workflows/ci-cd.yml` automates backend tests (`pytest`), frontend builds (`npm run build`), and optional Google Cloud Run deployments on `main`.
7. **Monitoring (Prometheus & Grafana):**
   - `backend/monitoring/metrics.py` exports HTTP request, latency histogram, AI inference, and active model gauges at `/metrics`.
   - Pre-configured Prometheus scrape config (`monitoring/prometheus/prometheus.yml`) and Grafana provisioning & dashboard (`monitoring/grafana/`).

## Local Setup & Start Commands

### 1. Backend (Flask API on Port 5000 / FastAPI Gateway on Port 8000)
```powershell
cd backend
.\venv\Scripts\Activate.ps1
# Or create a fresh venv: python -m venv venv && .\venv\Scripts\Activate.ps1 && pip install -r requirements.txt
copy .env.example .env   # Add your GROQ_API_KEY in backend/.env

# Option A: Flask + Socket.IO server (Port 5000)
python app.py

# Option B: FastAPI + Mounted Flask + Prometheus /metrics + Swagger /docs (Port 8000)
uvicorn fastapi_app:app --host 0.0.0.0 --port 8000 --reload
```
Run Fine-Tuning + MLflow Tracking:
```powershell
cd backend
.\venv\Scripts\python.exe -m ml.finetune_embeddings --epochs 4
```
Production WSGI (Gunicorn):
```bash
cd backend
gunicorn --bind 0.0.0.0:5000 wsgi:app
```

### 2. Frontend (React + Vite on Port 5173)
```powershell
cd frontend
npm install
copy .env.example .env
npm run dev
```

## Deployment Notes
- **Render Blueprint (`render.yaml`):** Connect `https://github.com/rupatanmai/CareerTwin` in Render Dashboard (**New + -> Blueprint**). Render will provision `careertwin-api` (`uvicorn fastapi_app:app --host 0.0.0.0 --port $PORT`) and `careertwin-web` (Static Site from `frontend/dist`). Set `GROQ_API_KEY`, `CORS_ORIGINS` (your `careertwin-web` URL), and `VITE_API_BASE_URL` (`https://<your-careertwin-api>.onrender.com/api`). *(Use a 2 GB+ Render plan if PyTorch + ChromaDB embeddings exceed the 512 MB Free tier limit.)*
- **Frontend (Vercel):** Deploy `frontend/` with `npm run build` (`dist/`), SPA routing in `vercel.json`, and `VITE_API_BASE_URL` pointing to `https://<your-backend>/api`.
- **Backend (Gunicorn / Uvicorn):** Deploy `backend/` with `uvicorn fastapi_app:app --host 0.0.0.0 --port $PORT` (or `gunicorn --bind 0.0.0.0:$PORT --workers 1 --threads 8 wsgi:app` for Socket.IO WebSockets), configure `GROQ_API_KEY` and `CORS_ORIGINS` securely in environment variables, and mount a **persistent disk/volume** for `backend/data/careertwin.db`, `backend/data/faiss_index/`, and `backend/data/chroma_db/`.
