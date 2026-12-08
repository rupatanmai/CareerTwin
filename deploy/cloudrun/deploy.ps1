param(
    [Parameter(Mandatory = $true)][string]$ProjectId,
    [string]$Region = "us-central1",
    [string]$ArtifactRepo = "careertwin"
)

$ErrorActionPreference = "Stop"
$Registry = "$Region-docker.pkg.dev/$ProjectId/$ArtifactRepo"

gcloud services enable run.googleapis.com artifactregistry.googleapis.com cloudbuild.googleapis.com --project $ProjectId
gcloud artifacts repositories create $ArtifactRepo --repository-format=docker --location=$Region --project $ProjectId 2>$null

gcloud builds submit ./backend --tag "$Registry/careertwin-api:latest" --project $ProjectId
gcloud run deploy careertwin-api `
    --image "$Registry/careertwin-api:latest" `
    --region $Region `
    --platform managed `
    --allow-unauthenticated `
    --port 8080 `
    --memory 2Gi `
    --cpu 2 `
    --project $ProjectId

$BackendUrl = gcloud run services describe careertwin-api --region $Region --project $ProjectId --format="value(status.url)"
gcloud builds submit ./frontend --tag "$Registry/careertwin-web:latest" --project $ProjectId
gcloud run deploy careertwin-web `
    --image "$Registry/careertwin-web:latest" `
    --region $Region `
    --platform managed `
    --allow-unauthenticated `
    --port 8080 `
    --set-env-vars "VITE_API_BASE_URL=$BackendUrl" `
    --project $ProjectId
