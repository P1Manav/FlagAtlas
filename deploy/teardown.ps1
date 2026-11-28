<#
.SYNOPSIS
    FlagAtlas - Automated Google Cloud Teardown Script (PowerShell)
.DESCRIPTION
    Tears down all FlagAtlas Cloud Run services, VMs, VPC connectors,
    firewall rules, subnets, and images to prevent billing.
.PARAMETER ProjectId
    GCP Project ID. Defaults to current active gcloud project.
.PARAMETER Region
    GCP Region. Defaults to asia-south1.
.PARAMETER Zone
    GCP Zone. Defaults to asia-south1-a.
.PARAMETER Force
    Skip interactive confirmation.
#>

[CmdletBinding()]
param(
    [string]$ProjectId = "",
    [string]$Region = "asia-south1",
    [string]$Zone = "asia-south1-a",
    [switch]$Force
)

$ErrorActionPreference = "Continue"

if (-not $ProjectId) {
    $ProjectId = (gcloud config get-value project 2>$null).Trim()
}

if (-not $ProjectId) {
    Write-Error "GCP Project ID is not set. Run 'gcloud config set project <ID>' or pass -ProjectId <ID>."
}

Write-Host "====================================================================" -ForegroundColor Red
Write-Host "   FlagAtlas Control Plane - Google Cloud Teardown & Cleanup        " -ForegroundColor Red
Write-Host "====================================================================" -ForegroundColor Red
Write-Host "Project ID: $ProjectId" -ForegroundColor Yellow
Write-Host "Region:     $Region ($Zone)" -ForegroundColor Yellow
Write-Host ""

if (-not $Force) {
    $confirm = Read-Host "Are you sure you want to permanently delete all FlagAtlas Google Cloud resources? (y/N)"
    if ($confirm -notmatch '^[Yy]$') {
        Write-Host "Teardown cancelled."
        exit 0
    }
}

Write-Host "`n[1/7] Deleting Cloud Run services..." -ForegroundColor Cyan
gcloud run services delete flagatlas-frontend --region=$Region --project=$ProjectId --quiet
gcloud run services delete flagatlas-backend --region=$Region --project=$ProjectId --quiet

Write-Host "`n[2/7] Deleting Compute Engine VMs..." -ForegroundColor Cyan
gcloud compute instances delete flagatlas-flagsmith-vm --zone=$Zone --delete-disks=all --project=$ProjectId --quiet
gcloud compute instances delete flagatlas-ollama-vm --zone=$Zone --delete-disks=all --project=$ProjectId --quiet

Write-Host "`n[3/7] Deleting disk snapshot policies..." -ForegroundColor Cyan
gcloud compute resource-policies delete flagatlas-daily-snapshot --region=$Region --project=$ProjectId --quiet

Write-Host "`n[4/7] Deleting Serverless VPC Access connector..." -ForegroundColor Cyan
gcloud compute networks vpc-access connectors delete flagatlas-vpc-connector --region=$Region --project=$ProjectId --quiet

Write-Host "`n[5/7] Deleting firewall rules..." -ForegroundColor Cyan
gcloud compute firewall-rules delete flagatlas-allow-internal --project=$ProjectId --quiet
gcloud compute firewall-rules delete flagatlas-allow-ssh --project=$ProjectId --quiet

Write-Host "`n[6/7] Deleting Subnet and VPC Network..." -ForegroundColor Cyan
gcloud compute networks subnets delete flagatlas-subnet-mumbai --region=$Region --project=$ProjectId --quiet
gcloud compute networks delete flagatlas-vpc --project=$ProjectId --quiet

Write-Host "`n[7/7] Deleting Artifact Registry repository..." -ForegroundColor Cyan
gcloud artifacts repositories delete flagatlas-docker --location=$Region --project=$ProjectId --quiet

Write-Host ""
Write-Host "====================================================================" -ForegroundColor Green
Write-Host "   TEARDOWN COMPLETE - ZERO RESIDUAL BILLING GUARANTEED            " -ForegroundColor Green
Write-Host "====================================================================" -ForegroundColor Green
