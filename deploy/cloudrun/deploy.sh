#!/usr/bin/env bash
# Deploy CareerTwin Backend (FastAPI + Flask) and Frontend (React) to Google Cloud Run.
set -euo pipefail

PROJECT_ID="${GCP_PROJECT_ID:?Set GCP_PROJECT_ID before running deploy.sh}"
REGION="${GCP_REGION:-us-central1}"
AR_REPO="${GCP_ARTIFACT_REPO:-careertwin}"
REGISTRY="${REGION}-docker.pkg.dev/${PROJECT_ID}/${AR_REPO}"

echo "Enabling required GCP services..."
gcloud services enable run.googleapis.com artifactregistry.googleapis.com cloudbuild.googleapis.com --project="${PROJECT_ID}"

gcloud artifacts repositories create "${AR_REPO}" \
  --repository-format=docker \
  --location="${REGION}" \
  --project="${PROJECT_ID}" || true

echo "Building & pushing backend image..."
gcloud builds submit ./backend \
  --tag "${REGISTRY}/careertwin-api:latest" \
  --project="${PROJECT_ID}"

echo "Deploying careertwin-api to Cloud Run..."
gcloud run deploy careertwin-api \
  --image "${REGISTRY}/careertwin-api:latest" \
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

echo "Building & pushing frontend image..."
gcloud builds submit ./frontend \
  --tag "${REGISTRY}/careertwin-web:latest" \
  --project="${PROJECT_ID}"

echo "Deploying careertwin-web to Cloud Run..."
gcloud run deploy careertwin-web \
  --image "${REGISTRY}/careertwin-web:latest" \
  --region "${REGION}" \
  --platform managed \
  --allow-unauthenticated \
  --port 8080 \
  --set-env-vars "VITE_API_BASE_URL=${BACKEND_URL}" \
  --project="${PROJECT_ID}"

echo "Cloud Run deployment complete."
