$ErrorActionPreference = "Continue"

$RootDir = Split-Path -Parent $PSScriptRoot
$RuntimeDir = Join-Path $RootDir ".runtime"
$PgData = Join-Path $RuntimeDir "pgdata"
$PidsFile = Join-Path $RuntimeDir "pids.json"
$PgBin = Join-Path $RootDir "flagsmith\.local\pg-extract\pgsql\bin"

if (Test-Path $PidsFile) {
    try {
        $pidsObj = Get-Content $PidsFile -Raw | ConvertFrom-Json
        foreach ($prop in $pidsObj.PSObject.Properties) {
            $procId = $prop.Value
            if ($procId -and ($procId -is [int] -or $procId -is [long])) {
                $existing = Get-Process -Id $procId -ErrorAction SilentlyContinue
                if ($existing) {
                    Write-Host "[stop_local] Stopping $($prop.Name) (PID $procId) ..."
                    & taskkill /PID $procId /T /F *> $null
                }
            }
        }
    } catch {
        Write-Warning "Failed parsing pids.json: $_"
    }
    Remove-Item $PidsFile -Force -ErrorAction SilentlyContinue
}

# Stop any stray processes listening on FlagAtlas ports from our workspace
foreach ($port in @(5173, 8100, 8200, 8080, 8000)) {
    $conns = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
    foreach ($c in $conns) {
        if ($c.OwningProcess -gt 4) {
            $proc = Get-CimInstance Win32_Process -Filter "ProcessId = $($c.OwningProcess)" -ErrorAction SilentlyContinue
            if ($proc -and $proc.CommandLine -and ($proc.CommandLine -like "*FlagAtlas*")) {
                Write-Host "[stop_local] Stopping listener on port $port (PID $($c.OwningProcess)) ..."
                & taskkill /PID $c.OwningProcess /T /F *> $null
            }
        }
    }
}

$postmasterPid = Join-Path $PgData "postmaster.pid"
if (Test-Path $postmasterPid) {
    Write-Host "[stop_local] Stopping PostgreSQL in $PgData ..."
    & (Join-Path $PgBin "pg_ctl.exe") -D $PgData stop -m fast | Out-Null
}

Start-Sleep -Milliseconds 500
$remaining = Get-NetTCPConnection -LocalPort 5432,8000,8080,8100,8200,5173 -State Listen -ErrorAction SilentlyContinue
if ($remaining) {
    Write-Warning "Some ports are still listening:"
    $remaining | Select-Object LocalAddress, LocalPort, OwningProcess | Format-Table -AutoSize
} else {
    Write-Host "[stop_local] All FlagAtlas & Flagsmith local services stopped cleanly."
}
