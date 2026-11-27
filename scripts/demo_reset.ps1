$ErrorActionPreference = "Stop"
$RootDir = Split-Path -Parent $PSScriptRoot
$VenvPython = Join-Path $RootDir ".venv\Scripts\python.exe"
if (-not (Test-Path $VenvPython)) { $VenvPython = "python" }
& $VenvPython -B (Join-Path $PSScriptRoot "reset_demo.py")
exit $LASTEXITCODE
