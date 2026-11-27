param(
    [switch]$Seed,
    [switch]$SkipFlagAtlas,
    [switch]$WithFlagsmithUi
)

$ErrorActionPreference = "Stop"

$RootDir = Split-Path -Parent $PSScriptRoot
$RuntimeDir = Join-Path $RootDir ".runtime"
$PgData = Join-Path $RuntimeDir "pgdata"
$PrometheusDir = Join-Path $RuntimeDir "prometheus"
$PidsFile = Join-Path $RuntimeDir "pids.json"
$EnvFile = Join-Path $RootDir ".env"
$PgBin = Join-Path $RootDir "flagsmith\.local\pg-extract\pgsql\bin"
$FlagsmithApiDir = Join-Path $RootDir "flagsmith\api"
$FlagsmithPython = Join-Path $FlagsmithApiDir ".venv\Scripts\python.exe"
$VenvPython = Join-Path $RootDir ".venv\Scripts\python.exe"

function Import-DotEnv {
    param([string]$Path)
    if (-not (Test-Path $Path)) { return }
    Get-Content $Path | ForEach-Object {
        $line = $_.Trim()
        if (-not $line -or $line.StartsWith("#")) { return }
        $idx = $line.IndexOf("=")
        if ($idx -gt 0) {
            $k = $line.Substring(0, $idx).Trim()
            $v = $line.Substring($idx + 1).Trim()
            if (($v.StartsWith('"') -and $v.EndsWith('"')) -or ($v.StartsWith("'") -and $v.EndsWith("'"))) {
                $v = $v.Substring(1, $v.Length - 2)
            }
            [Environment]::SetEnvironmentVariable($k, $v, "Process")
        }
    }
}

function Wait-HttpOk {
    param(
        [string]$Url,
        [int]$TimeoutSeconds = 45
    )
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while ((Get-Date) -lt $deadline) {
        try {
            $resp = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 2
            if ($resp.StatusCode -ge 200 -and $resp.StatusCode -lt 300) {
                return $true
            }
        } catch {
        }
        Start-Sleep -Milliseconds 500
    }
    return $false
}

function Test-HttpOk {
    param([string]$Url)
    try {
        $resp = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 2
        return ($resp.StatusCode -ge 200 -and $resp.StatusCode -lt 300)
    } catch {
        return $false
    }
}

function Start-DetachedService {
    param(
        [string]$BatPath,
        [string]$Content,
        [string]$WorkingDir
    )
    Set-Content -Path $BatPath -Value $Content -Encoding Ascii
    $res = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{
        CommandLine = "cmd.exe /c `"$BatPath`""
        CurrentDirectory = $WorkingDir
    }
    if ($res.ReturnValue -ne 0) {
        throw "Failed to start detached service via $($BatPath): ReturnValue $($res.ReturnValue)"
    }
    return $res.ProcessId
}

New-Item -ItemType Directory -Force -Path $RuntimeDir | Out-Null
New-Item -ItemType Directory -Force -Path $PgData | Out-Null
New-Item -ItemType Directory -Force -Path $PrometheusDir | Out-Null

Import-DotEnv -Path $EnvFile

# Enforce read-only Flagsmith isolation
$env:PYTHONDONTWRITEBYTECODE = "1"
$env:PROMETHEUS_MULTIPROC_DIR = $PrometheusDir

# Configure Flagsmith Django settings via process env (never modify flagsmith/)
if (-not $env:FLAGSMITH_DATABASE_URL) {
    $env:FLAGSMITH_DATABASE_URL = "postgresql://postgres@127.0.0.1:5432/flagsmith"
}
$env:DATABASE_URL = $env:FLAGSMITH_DATABASE_URL
$env:USE_POSTGRES_FOR_ANALYTICS = "true"
$env:ENVIRONMENT = "local"
if (-not $env:FLAGSMITH_DJANGO_SECRET_KEY) {
    $env:FLAGSMITH_DJANGO_SECRET_KEY = "flagatlas-local-demo-django-secret-not-for-prod"
}
$env:DJANGO_SECRET_KEY = $env:FLAGSMITH_DJANGO_SECRET_KEY
$env:WAREHOUSE_CREDENTIALS_SECRET = $env:FLAGSMITH_DJANGO_SECRET_KEY
$env:DJANGO_ALLOWED_HOSTS = "*"
$env:DJANGO_CSRF_TRUSTED_ORIGINS = "http://localhost:8000,http://127.0.0.1:8000,http://localhost:8080,http://127.0.0.1:8080,http://localhost:5173,http://127.0.0.1:5173"
$env:FLAGSMITH_DOMAIN = "127.0.0.1:8000"
$env:ENABLE_TELEMETRY = "false"
$env:PREVENT_SIGNUP = "false"
$env:ALLOW_REGISTRATION_WITHOUT_INVITE = "True"
$env:ENABLE_ADMIN_ACCESS_USER_PASS = "True"
$env:SSRF_ALLOWED_HOSTS = "localhost,127.0.0.1"
$env:TASK_RUN_METHOD = "SEPARATE_THREAD"

# 1. Initialize & start PostgreSQL in .runtime/pgdata
$PgLog = Join-Path $RuntimeDir "pg.log"
if (-not (Test-Path (Join-Path $PgData "PG_VERSION"))) {
    Write-Host "[start_local] Initializing PostgreSQL cluster in $PgData ..."
    & (Join-Path $PgBin "initdb.exe") -D $PgData -U postgres -A trust -E UTF8 --locale=C *> (Join-Path $RuntimeDir "initdb.log")
    if ($LASTEXITCODE -ne 0) { throw "initdb.exe failed with exit code $LASTEXITCODE" }
}

$PgConf = Join-Path $PgData "postgresql.conf"
if (Test-Path $PgConf) {
    $confText = Get-Content $PgConf -Raw
    if ($confText -notmatch "FlagAtlas local runtime") {
        Add-Content -Path $PgConf -Value "`n# FlagAtlas local runtime`nlisten_addresses = '127.0.0.1'`nport = 5432`nmax_locks_per_transaction = 256`n"
    }
}

& (Join-Path $PgBin "pg_ctl.exe") -D $PgData status *> $null
if ($LASTEXITCODE -eq 0) {
    Write-Host "[start_local] PostgreSQL already running."
} else {
    $pmPidFile = Join-Path $PgData "postmaster.pid"
    if (Test-Path $pmPidFile) {
        $pmPid = (Get-Content $pmPidFile -First 1).Trim()
        if ($pmPid -and -not (Get-Process -Id ([int]$pmPid) -ErrorAction SilentlyContinue)) {
            Remove-Item $pmPidFile -Force -ErrorAction SilentlyContinue
        }
    }
    Write-Host "[start_local] Starting PostgreSQL on 127.0.0.1:5432 ..."
    $pgBat = Join-Path $RuntimeDir "run_postgres.bat"
    $pgCtl = Join-Path $PgBin "pg_ctl.exe"
    $pgBatContent = "@echo off`r`n`"$pgCtl`" -D `"$PgData`" -l `"$PgLog`" start"
    Start-DetachedService -BatPath $pgBat -Content $pgBatContent -WorkingDir $RuntimeDir | Out-Null
}

$ready = $false
for ($i = 0; $i -lt 30; $i++) {
    & (Join-Path $PgBin "pg_isready.exe") -h 127.0.0.1 -p 5432 -U postgres *> $null
    if ($LASTEXITCODE -eq 0) { $ready = $true; break }
    Start-Sleep -Milliseconds 500
}
if (-not $ready) { throw "PostgreSQL did not become ready in time." }

$dbExists = ((& (Join-Path $PgBin "psql.exe") -h 127.0.0.1 -p 5432 -U postgres -tAc "SELECT 1 FROM pg_database WHERE datname='flagsmith'") | Out-String).Trim()
if ($dbExists -ne "1") {
    Write-Host "[start_local] Creating 'flagsmith' database ..."
    & (Join-Path $PgBin "createdb.exe") -h 127.0.0.1 -p 5432 -U postgres flagsmith
    if ($LASTEXITCODE -ne 0) { throw "createdb.exe failed with exit code $LASTEXITCODE" }
}

# 2. Run Flagsmith migrations (read-only -B)
Write-Host "[start_local] Running Flagsmith Django migrations (read-only mode) ..."
Push-Location $FlagsmithApiDir
try {
    & $FlagsmithPython -B manage.py migrate --noinput
    if ($LASTEXITCODE -ne 0) { throw "Flagsmith migrate failed with exit code $LASTEXITCODE" }
} finally {
    Pop-Location
}

$pids = @{}
if (Test-Path $PidsFile) {
    try {
        $existing = Get-Content $PidsFile -Raw | ConvertFrom-Json
        $existing.PSObject.Properties | ForEach-Object { $pids[$_.Name] = $_.Value }
    } catch {
        $pids = @{}
    }
}

# 3. Start Flagsmith API on 127.0.0.1:8000
if (Test-HttpOk -Url "http://127.0.0.1:8000/version/") {
    Write-Host "[start_local] Flagsmith API already healthy on 127.0.0.1:8000."
} else {
    Write-Host "[start_local] Starting Flagsmith API on 127.0.0.1:8000 ..."
    $fsBat = Join-Path $RuntimeDir "run_flagsmith.bat"
    $fsBatContent = @"
@echo off
set PYTHONDONTWRITEBYTECODE=1
set PROMETHEUS_MULTIPROC_DIR=$PrometheusDir
set DATABASE_URL=$($env:DATABASE_URL)
set FLAGSMITH_DATABASE_URL=$($env:FLAGSMITH_DATABASE_URL)
set USE_POSTGRES_FOR_ANALYTICS=true
set ENVIRONMENT=local
set DJANGO_SECRET_KEY=$($env:DJANGO_SECRET_KEY)
set WAREHOUSE_CREDENTIALS_SECRET=$($env:WAREHOUSE_CREDENTIALS_SECRET)
set DJANGO_ALLOWED_HOSTS=*
set DJANGO_CSRF_TRUSTED_ORIGINS=$($env:DJANGO_CSRF_TRUSTED_ORIGINS)
set FLAGSMITH_DOMAIN=127.0.0.1:8000
set ENABLE_TELEMETRY=false
set PREVENT_SIGNUP=false
set ALLOW_REGISTRATION_WITHOUT_INVITE=True
set ENABLE_ADMIN_ACCESS_USER_PASS=True
set SSRF_ALLOWED_HOSTS=localhost,127.0.0.1
set TASK_RUN_METHOD=SEPARATE_THREAD
cd /d "$FlagsmithApiDir"
"$FlagsmithPython" -B manage.py runserver 127.0.0.1:8000 --noreload > "$RuntimeDir\flagsmith-api.log" 2> "$RuntimeDir\flagsmith-api.err.log"
"@
    $pids["flagsmith_api"] = Start-DetachedService -BatPath $fsBat -Content $fsBatContent -WorkingDir $FlagsmithApiDir
    if (-not (Wait-HttpOk -Url "http://127.0.0.1:8000/version/" -TimeoutSeconds 45)) {
        throw "Flagsmith API failed to become healthy on http://127.0.0.1:8000/version/"
    }
    Write-Host "[start_local] Flagsmith API ready (PID $($pids['flagsmith_api']))."
}

# 3b. Optional Flagsmith Dashboard UI (:8080) served from .runtime/flagsmith-fe/ (read-only isolation)
$FlagsmithFeSrc = Join-Path $RootDir "flagsmith\frontend"
$FlagsmithFeCopy = Join-Path $RuntimeDir "flagsmith-fe"
if ($WithFlagsmithUi) {
    if (Test-HttpOk -Url "http://127.0.0.1:8080/health") {
        Write-Host "[start_local] Flagsmith UI already healthy on 127.0.0.1:8080."
    } else {
        if (-not (Test-Path (Join-Path $FlagsmithFeCopy "package.json"))) {
            Write-Host "[start_local] Copying flagsmith/frontend to $FlagsmithFeCopy (strictly isolated from read-only flagsmith/) ..."
            & robocopy "$FlagsmithFeSrc" "$FlagsmithFeCopy" /E /NFL /NDL /NJH /NJS /NC /NS /NP | Out-Null
            if ($LASTEXITCODE -ge 8) { throw "robocopy flagsmith/frontend failed with exit code $LASTEXITCODE" }
            $global:LASTEXITCODE = 0
        }
        $BuiltIndex = Join-Path $FlagsmithFeCopy "public\static\index.handlebars"
        if (-not (Test-Path $BuiltIndex)) {
            Write-Host "[start_local] Building Flagsmith UI bundle inside $FlagsmithFeCopy (Node $(node -v)) ..."
            Push-Location $FlagsmithFeCopy
            try {
                if (-not (Test-Path (Join-Path $FlagsmithFeCopy "node_modules"))) {
                    & npm.cmd install --no-audit --no-fund
                    if ($LASTEXITCODE -ne 0) { throw "npm install in flagsmith-fe failed" }
                }
                $env:ENV = "local"
                & npm.cmd run env
                if ($LASTEXITCODE -ne 0) { throw "npm run env in flagsmith-fe failed" }
                & npm.cmd run bundle
                if ($LASTEXITCODE -ne 0) { throw "npm run bundle in flagsmith-fe failed" }
            } finally {
                Pop-Location
            }
        }
        Write-Host "[start_local] Starting Flagsmith UI on 127.0.0.1:8080 (proxying /api/v1 -> 127.0.0.1:8000) ..."
        $fsUiBat = Join-Path $RuntimeDir "run_flagsmith_ui.bat"
        $fsUiBatContent = @"
@echo off
set NODE_ENV=production
set PORT=8080
set ENV=local
set FLAGSMITH_PROXY_API_URL=http://127.0.0.1:8000
set FLAGSMITH_API_URL=/api/v1/
set USE_SECURE_COOKIES=false
set DISABLE_ANALYTICS_FEATURES=true
set ENABLE_FLAG_EVALUATION_ANALYTICS=false
set PREVENT_SIGNUP=false
cd /d "$FlagsmithFeCopy"
node ./api/index > "$RuntimeDir\flagsmith-ui.log" 2> "$RuntimeDir\flagsmith-ui.err.log"
"@
        $pids["flagsmith_ui"] = Start-DetachedService -BatPath $fsUiBat -Content $fsUiBatContent -WorkingDir $FlagsmithFeCopy
        if (-not (Wait-HttpOk -Url "http://127.0.0.1:8080/health" -TimeoutSeconds 30)) {
            throw "Flagsmith UI failed to become healthy on http://127.0.0.1:8080/health"
        }
        Write-Host "[start_local] Flagsmith UI ready at http://127.0.0.1:8080 (PID $($pids['flagsmith_ui']))."
    }
}

# 4. Optional idempotent seeding
$SeedScript = Join-Path $RootDir "scripts\seed.py"
if ($Seed -and (Test-Path $SeedScript)) {
    Write-Host "[start_local] Running seed.py ..."
    & $VenvPython -B $SeedScript
    if ($LASTEXITCODE -ne 0) { throw "seed.py failed with exit code $LASTEXITCODE" }
    Import-DotEnv -Path $EnvFile
}

# 5. Start demo-shop on 127.0.0.1:8200
$DemoShopDir = Join-Path $RootDir "demo-shop"
$DemoShopApp = Join-Path $DemoShopDir "app.py"
if (Test-Path $DemoShopApp) {
    if (Test-HttpOk -Url "http://127.0.0.1:8200/health") {
        Write-Host "[start_local] demo-shop already healthy on 127.0.0.1:8200."
    } else {
        Write-Host "[start_local] Starting demo-shop on 127.0.0.1:8200 ..."
        $dsBat = Join-Path $RuntimeDir "run_demoshop.bat"
        $dsBatContent = @"
@echo off
set PYTHONDONTWRITEBYTECODE=1
set FLAGSMITH_API_URL=http://127.0.0.1:8000/api/v1/
set FLAGATLAS_API_URL=http://127.0.0.1:8100
set DEMO_SHOP_CLIENT_KEY=$($env:DEMO_SHOP_CLIENT_KEY)
set DEMO_SHOP_SERVER_KEY=$($env:DEMO_SHOP_SERVER_KEY)
cd /d "$DemoShopDir"
"$VenvPython" -B -m uvicorn app:app --host 127.0.0.1 --port 8200 > "$RuntimeDir\demo-shop.log" 2> "$RuntimeDir\demo-shop.err.log"
"@
        $pids["demo_shop"] = Start-DetachedService -BatPath $dsBat -Content $dsBatContent -WorkingDir $DemoShopDir
        if (-not (Wait-HttpOk -Url "http://127.0.0.1:8200/health" -TimeoutSeconds 30)) {
            throw "demo-shop failed to become healthy on http://127.0.0.1:8200/health"
        }
        Write-Host "[start_local] demo-shop ready (PID $($pids['demo_shop']))."
    }
}

# 6. Start FlagAtlas backend (127.0.0.1:8100) & frontend (127.0.0.1:5173) if present
if (-not $SkipFlagAtlas) {
    $BackendDir = Join-Path $RootDir "backend"
    $BackendMain = Join-Path $BackendDir "app\main.py"
    if (Test-Path $BackendMain) {
        if (-not (Test-HttpOk -Url "http://127.0.0.1:8100/health")) {
            Write-Host "[start_local] Starting FlagAtlas backend on 127.0.0.1:8100 ..."
            $beBat = Join-Path $RuntimeDir "run_backend.bat"
            $beBatContent = @"
@echo off
set PYTHONDONTWRITEBYTECODE=1
set PYTHONPATH=$BackendDir;$RootDir
cd /d "$BackendDir"
"$VenvPython" -B -m uvicorn app.main:app --host 127.0.0.1 --port 8100 > "$RuntimeDir\flagatlas-backend.log" 2> "$RuntimeDir\flagatlas-backend.err.log"
"@
            $pids["backend"] = Start-DetachedService -BatPath $beBat -Content $beBatContent -WorkingDir $BackendDir
            if (-not (Wait-HttpOk -Url "http://127.0.0.1:8100/health" -TimeoutSeconds 30)) {
                throw "FlagAtlas backend failed to become healthy on http://127.0.0.1:8100/health"
            }
        }
    }

    $FrontendDir = Join-Path $RootDir "frontend"
    $FrontendPkg = Join-Path $FrontendDir "package.json"
    if (Test-Path $FrontendPkg) {
        if (-not (Test-HttpOk -Url "http://127.0.0.1:5173/")) {
            Write-Host "[start_local] Starting FlagAtlas frontend on 127.0.0.1:5173 ..."
            $feBat = Join-Path $RuntimeDir "run_frontend.bat"
            $feBatContent = @"
@echo off
cd /d "$FrontendDir"
call npm.cmd run dev -- --host 127.0.0.1 --port 5173 > "$RuntimeDir\flagatlas-frontend.log" 2> "$RuntimeDir\flagatlas-frontend.err.log"
"@
            $pids["frontend"] = Start-DetachedService -BatPath $feBat -Content $feBatContent -WorkingDir $FrontendDir
        }
    }
}

$pids | ConvertTo-Json | Set-Content -Path $PidsFile -Encoding UTF8
Write-Host "[start_local] Done. PIDs written to $PidsFile"
