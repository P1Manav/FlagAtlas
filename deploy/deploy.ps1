<#
.SYNOPSIS
    FlagAtlas - Automated Google Cloud Deployment Script (PowerShell)
.DESCRIPTION
    Deploys FlagAtlas (Cloud Run frontend & backend) with VPC Connector,
    self-hosted Flagsmith VM, and Ollama VM on Google Cloud in asia-south1.
.PARAMETER ProjectId
    GCP Project ID. Defaults to current active gcloud project.
.PARAMETER Region
    GCP Region. Defaults to asia-south1.
.PARAMETER Zone
    GCP Zone. Defaults to asia-south1-a.
.PARAMETER Model
    Ollama model to pull (default: qwen2.5:7b).
.PARAMETER SkipVMs
    Deploy only Cloud Run containers without spinning up VMs.
.PARAMETER Force
    Skip interactive confirmation.
#>

[CmdletBinding()]
param(
    [string]$ProjectId = "",
    [string]$Region = "asia-south1",
    [string]$Zone = "asia-south1-a",
    [string]$Model = "qwen2.5:7b",
    [switch]$WithGPU,
    [switch]$SkipVMs,
    [switch]$Force
)

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RootDir = Split-Path -Parent $ScriptDir

if (-not $ProjectId) {
    $ProjectId = (gcloud config get-value project 2>$null).Trim()
}

if (-not $ProjectId) {
    Write-Error "GCP Project ID is not set. Run 'gcloud config set project <ID>' or pass -ProjectId <ID>."
}

Write-Host "====================================================================" -ForegroundColor Cyan
Write-Host "   FlagAtlas Control Plane - Google Cloud Automated Deployment      " -ForegroundColor Cyan
Write-Host "====================================================================" -ForegroundColor Cyan
Write-Host "Project ID:  $ProjectId" -ForegroundColor Green
Write-Host "Region/Zone: $Region ($Zone)" -ForegroundColor Green
Write-Host "Ollama Model: $Model" -ForegroundColor Green
Write-Host "GPU Enabled: $WithGPU" -ForegroundColor Yellow
Write-Host ""

Write-Host "Transparent Estimated Spend Breakdown (asia-south1 / Mumbai):" -ForegroundColor White
Write-Host "----------------------------------------------------------------"
Write-Host "  Cloud Run (Frontend & Backend):   ~$0.00 on-demand (~INR 200/mo)"
Write-Host "  Flagsmith VM (e2-medium, 30GB):   ~$0.034/hr (~INR 75/day)"
if ($WithGPU) {
    Write-Host "  Ollama VM (g2-std-4 + L4 GPU):    ~$0.70/hr (~INR 59/hr)"
} else {
    Write-Host "  Ollama VM (e2-std-8, 60GB):       ~$0.30/hr (~INR 25/hr with 2h auto-stop)"
}
Write-Host "  VPC Access Connector:             ~$0.020/hr (~INR 40/day)"
Write-Host "  Total Estimated 14-day Demo:      ~INR 2,500 - 3,500 (credits: ~INR 29,000)"
Write-Host "----------------------------------------------------------------"
Write-Host "NOTE: 2-hour idle auto-shutdown monitor included on Ollama VM." -ForegroundColor Yellow
Write-Host ""

if (-not $Force) {
    $confirm = Read-Host "Proceed with deployment in project '$ProjectId'? (y/N)"
    if ($confirm -notmatch '^[Yy]$') {
        Write-Host "Deployment aborted."
        exit 0
    }
}

$VpcName = "flagatlas-vpc"
$SubnetName = "flagatlas-subnet-mumbai"
$ConnectorName = "flagatlas-vpc-connector"
$ArRepo = "flagatlas-docker"
$FlagsmithVm = "flagatlas-flagsmith-vm"
$OllamaVm = "flagatlas-ollama-vm"
$FlagsmithIp = "10.10.0.10"
$OllamaIp = "10.10.0.20"

# 1. Enable APIs
Write-Host "`n[1/7] Enabling Required Google Cloud APIs..." -ForegroundColor Cyan
gcloud services enable run.googleapis.com compute.googleapis.com vpcaccess.googleapis.com artifactregistry.googleapis.com cloudbuild.googleapis.com --project=$ProjectId

# 2. VPC Network & Connector
Write-Host "`n[2/7] Configuring VPC Network and Security Perimeter..." -ForegroundColor Cyan
$vpcExists = (gcloud compute networks list --project=$ProjectId --filter="name=$VpcName" --format="value(name)" 2>$null)
if (-not $vpcExists) {
    gcloud compute networks create $VpcName --subnet-mode=custom --project=$ProjectId
}

$subnetExists = (gcloud compute networks subnets list --network=$VpcName --region=$Region --project=$ProjectId --filter="name=$SubnetName" --format="value(name)" 2>$null)
if (-not $subnetExists) {
    gcloud compute networks subnets create $SubnetName --network=$VpcName --region=$Region --range="10.10.0.0/24" --project=$ProjectId
}

$fwInternal = (gcloud compute firewall-rules list --project=$ProjectId --filter="name=flagatlas-allow-internal" --format="value(name)" 2>$null)
if (-not $fwInternal) {
    gcloud compute firewall-rules create "flagatlas-allow-internal" --network=$VpcName --allow="tcp:8000,tcp:11434,tcp:80,tcp:443,icmp" --source-ranges="10.10.0.0/16" --project=$ProjectId
}

$fwSsh = (gcloud compute firewall-rules list --project=$ProjectId --filter="name=flagatlas-allow-ssh" --format="value(name)" 2>$null)
if (-not $fwSsh) {
    gcloud compute firewall-rules create "flagatlas-allow-ssh" --network=$VpcName --allow="tcp:22" --source-ranges="35.235.240.0/20" --project=$ProjectId
}

$connExists = (gcloud compute networks vpc-access connectors list --region=$Region --project=$ProjectId --filter="name=$ConnectorName" --format="value(name)" 2>$null)
if (-not $connExists) {
    Write-Host "Creating Serverless VPC Access connector: $ConnectorName (may take 2-3 mins)..."
    gcloud compute networks vpc-access connectors create $ConnectorName --region=$Region --network=$VpcName --range="10.10.1.0/28" --min-instances=2 --max-instances=3 --machine-type=e2-micro --project=$ProjectId
}

# 3. VMs
if (-not $SkipVMs) {
    Write-Host "`n[3/7] Provisioning Compute Engine VMs for Flagsmith and Ollama..." -ForegroundColor Cyan
    $flagsmithScript = Join-Path $ScriptDir "scripts\flagsmith-startup.sh"
    $ollamaScript = Join-Path $ScriptDir "scripts\ollama-startup.sh"

    $fsExists = (gcloud compute instances list --project=$ProjectId --filter="name=$FlagsmithVm" --format="value(name)" 2>$null)
    if (-not $fsExists) {
        gcloud compute instances create $FlagsmithVm --zone=$Zone --machine-type=e2-medium --subnet=$SubnetName --private-network-ip=$FlagsmithIp --no-address --image-family=ubuntu-2204-lts --image-project=ubuntu-os-cloud --boot-disk-size=30GB --boot-disk-type=pd-balanced --tags=flagsmith-server --metadata-from-file="startup-script=$flagsmithScript" --project=$ProjectId
    } else {
        gcloud compute instances start $FlagsmithVm --zone=$Zone --project=$ProjectId 2>$null | Out-Null
    }

    $olExists = (gcloud compute instances list --project=$ProjectId --filter="name=$OllamaVm" --format="value(name)" 2>$null)
    if (-not $olExists) {
        $olMachine = if ($WithGPU) { "n1-standard-4" } else { "e2-standard-8" }
        $extraArgs = @()
        if ($WithGPU) {
            $extraArgs = @("--accelerator=type=nvidia-tesla-t4,count=1", "--maintenance-policy=TERMINATE")
        }
        gcloud compute instances create $OllamaVm --zone=$Zone --machine-type=$olMachine --subnet=$SubnetName --private-network-ip=$OllamaIp --no-address --image-family=ubuntu-2204-lts --image-project=ubuntu-os-cloud --boot-disk-size=60GB --boot-disk-type=pd-balanced --tags=ollama-server --metadata-from-file="startup-script=$ollamaScript" @extraArgs --project=$ProjectId
    } else {
        gcloud compute instances start $OllamaVm --zone=$Zone --project=$ProjectId 2>$null | Out-Null
    }
}

# 4. Artifact Registry
Write-Host "`n[4/7] Setting up Artifact Registry Repository..." -ForegroundColor Cyan
$repoExists = (gcloud artifacts repositories list --location=$Region --project=$ProjectId --filter="name=$ArRepo" --format="value(name)" 2>$null)
if (-not $repoExists) {
    gcloud artifacts repositories create $ArRepo --repository-format=docker --location=$Region --description="FlagAtlas Container Images" --project=$ProjectId
}

$ImageBackend = "${Region}-docker.pkg.dev/${ProjectId}/${ArRepo}/flagatlas-backend:latest"
$ImageFrontend = "${Region}-docker.pkg.dev/${ProjectId}/${ArRepo}/flagatlas-frontend:latest"

# 5. Build Containers
Write-Host "`n[5/7] Building and Submitting Container Images..." -ForegroundColor Cyan
gcloud builds submit $RootDir --tag=$ImageBackend --project=$ProjectId
gcloud builds submit (Join-Path $RootDir "frontend") --tag=$ImageFrontend --project=$ProjectId

# 6. Deploy Backend to Cloud Run
Write-Host "`n[6/7] Deploying Backend to Cloud Run..." -ForegroundColor Cyan
$bytes = New-Object byte[] 32
(New-Object System.Security.Cryptography.RNGCryptoServiceProvider).GetBytes($bytes)
$jwtSecret = [System.BitConverter]::ToString($bytes).Replace("-", "").ToLower()

gcloud run deploy flagatlas-backend `
    --image=$ImageBackend `
    --region=$Region `
    --platform=managed `
    --vpc-connector=$ConnectorName `
    --vpc-egress=private-ranges-only `
    --cpu=1 `
    --memory=1Gi `
    --min-instances=0 `
    --max-instances=2 `
    --allow-unauthenticated `
    --set-env-vars="FLAGATLAS_ENV=production,PORT=8080,FLAGSMITH_URL=http://${FlagsmithIp}:8000,OLLAMA_BASE_URL=http://${OllamaIp}:11434,OLLAMA_MODEL=${Model},FLAGATLAS_SANDBOX_ALLOWLIST=127.0.0.1,localhost,${FlagsmithIp},FLAGATLAS_ALLOWED_HOSTS=${FlagsmithIp},${OllamaIp},FLAGATLAS_JWT_SECRET=${jwtSecret}" `
    --project=$ProjectId

$BackendUrl = (gcloud run services describe flagatlas-backend --region=$Region --project=$ProjectId --format="value(status.url)").Trim()

# 7. Deploy Frontend to Cloud Run
Write-Host "`n[7/7] Deploying Frontend to Cloud Run..." -ForegroundColor Cyan
gcloud run deploy flagatlas-frontend `
    --image=$ImageFrontend `
    --region=$Region `
    --platform=managed `
    --cpu=1 `
    --memory=512Mi `
    --min-instances=0 `
    --max-instances=2 `
    --allow-unauthenticated `
    --set-env-vars="PORT=8080,BACKEND_URL=$BackendUrl" `
    --project=$ProjectId

$FrontendUrl = (gcloud run services describe flagatlas-frontend --region=$Region --project=$ProjectId --format="value(status.url)").Trim()

Write-Host ""
Write-Host "====================================================================" -ForegroundColor Green
Write-Host "   DEPLOYMENT COMPLETE - FLAGATLAS IS LIVE                          " -ForegroundColor Green
Write-Host "====================================================================" -ForegroundColor Green
Write-Host "Frontend Web UI (Public):  $FrontendUrl" -ForegroundColor Cyan
Write-Host "Backend API Docs:          $BackendUrl/docs" -ForegroundColor Cyan
Write-Host "Backend Health:            $BackendUrl/health" -ForegroundColor Cyan
Write-Host ""
Write-Host "To Teardown all resources and prevent billing:" -ForegroundColor Yellow
Write-Host "  Run: .\deploy\teardown.ps1 -ProjectId $ProjectId" -ForegroundColor Yellow
Write-Host "====================================================================" -ForegroundColor Green
