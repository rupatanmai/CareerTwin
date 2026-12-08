param(
    [Parameter(Mandatory = $true)][string]$ProjectId,
    [string]$Region = "us-central1"
)

$ErrorActionPreference = "Stop"

gcloud services enable run.googleapis.com cloudbuild.googleapis.com --project $ProjectId

gcloud run deploy careertwin-api `
    --source ./backend `
    --region $Region `
    --platform managed `
    --allow-unauthenticated `
    --port 8080 `
    --memory 2Gi `
    --cpu 2 `
    --project $ProjectId

$BackendUrl = gcloud run services describe careertwin-api --region $Region --project $ProjectId --format="value(status.url)"
gcloud run deploy careertwin-web `
    --source ./frontend `
    --region $Region `
    --platform managed `
    --allow-unauthenticated `
    --port 8080 `
    --set-env-vars "VITE_API_BASE_URL=$BackendUrl" `
    --project $ProjectId
