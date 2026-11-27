$ErrorActionPreference = "Stop"

$RootDir = Split-Path -Parent $PSScriptRoot
$StartScript = Join-Path $PSScriptRoot "start_local.ps1"

Write-Host "[demo_up] Bringing up full FlagAtlas + Flagsmith + DemoShop stack..." -ForegroundColor Cyan
& $StartScript -Seed -WithFlagsmithUi
if ($LASTEXITCODE -ne 0) { throw "start_local.ps1 failed with exit code $LASTEXITCODE" }

function Wait-Url {
    param([string]$Name, [string]$Url, [int]$TimeoutSeconds = 30)
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while ((Get-Date) -lt $deadline) {
        try {
            $resp = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 2
            if ($resp.StatusCode -ge 200 -and $resp.StatusCode -lt 400) {
                Write-Host ("  [OK] {0,-22} {1}" -f $Name, $Url) -ForegroundColor Green
                return
            }
        } catch {
        }
        Start-Sleep -Milliseconds 500
    }
    throw "Service '$Name' did not become healthy at $Url within ${TimeoutSeconds}s"
}

Write-Host "`n[demo_up] Verifying health endpoints..." -ForegroundColor Cyan
Wait-Url "Flagsmith API" "http://127.0.0.1:8000/version/"
Wait-Url "Flagsmith UI" "http://127.0.0.1:8080/health"
Wait-Url "DemoShop" "http://127.0.0.1:8200/health"
Wait-Url "FlagAtlas Backend" "http://127.0.0.1:8100/health"
Wait-Url "FlagAtlas Dashboard" "http://127.0.0.1:5173/"

Write-Host "`n=== FlagAtlas Demo Stack Ready ===" -ForegroundColor Cyan
Write-Host "  Flagsmith Dashboard : http://127.0.0.1:8080  (Docker mode: http://127.0.0.1:8000)"
Write-Host "  Flagsmith API       : http://127.0.0.1:8000"
Write-Host "  DemoShop Storefront : http://127.0.0.1:8200"
Write-Host "  Scenario Lab        : http://127.0.0.1:8200/lab"
Write-Host "  FlagAtlas Dashboard : http://127.0.0.1:5173"
Write-Host "  FlagAtlas API Docs  : http://127.0.0.1:8100/docs"
Write-Host "`nNext step: Open http://127.0.0.1:5173, log in using credentials from .env, and follow Start Here -> Run Guided Tour (or docs/DEMO_FLOW.md)." -ForegroundColor Yellow
