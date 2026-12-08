#!/usr/bin/env bash
# Deploy CareerTwin Backend (FastAPI + Flask) and Frontend (React) to Google Cloud Run via Cloud Buildpacks.
set -euo pipefail

PROJECT_ID="${GCP_PROJECT_ID:?Set GCP_PROJECT_ID before running deploy.sh}"
REGION="${GCP_REGION:-us-central1}"

echo "Enabling required GCP services..."
gcloud services enable run.googleapis.com cloudbuild.googleapis.com --project="${PROJECT_ID}"

echo "Deploying careertwin-api to Cloud Run..."
gcloud run deploy careertwin-api \
  --source ./backend \
  --region "${REGION}" \
  --platform managed \
  --allow-unauthenticated \
  --port 8080 \
  --memory 2Gi \
  --cpu 2 \
  --set-env-vars "USE_FINETUNED_EMBEDDINGS=True,HF_EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2,GROQ_MODEL=llama-3.3-70b-versatile" \
  --project="${PROJECT_ID}"

BACKEND_URL="$(gcloud run services describe careertwin-api --region "${REGION}" --project="${PROJECT_ID}" --format='value(status.url)')"
echo "Backend deployed at: ${BACKEND_URL}"

echo "Deploying careertwin-web to Cloud Run..."
gcloud run deploy careertwin-web \
  --source ./frontend \
  --region "${REGION}" \
  --platform managed \
  --allow-unauthenticated \
  --port 8080 \
  --set-env-vars "VITE_API_BASE_URL=${BACKEND_URL}" \
  --project="${PROJECT_ID}"

echo "Cloud Run deployment complete."
