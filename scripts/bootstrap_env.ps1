param(
  [string]$VenvDir = ".venv",
  [switch]$InstallTestDeps
)

$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $repoRoot

if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
  throw "Python is not available on PATH."
}

python -c "import sys; assert sys.version_info >= (3, 10), 'Python 3.10+ is required'"

if (-not (Test-Path $VenvDir)) {
  Write-Host "Creating virtual environment in $VenvDir..." -ForegroundColor Cyan
  python -m venv $VenvDir
}

$pythonExe = Join-Path $VenvDir "Scripts\\python.exe"
if (-not (Test-Path $pythonExe)) {
  throw "Virtual environment Python not found at $pythonExe"
}

Write-Host "Upgrading pip/setuptools/wheel..." -ForegroundColor Cyan
& $pythonExe -m pip install --upgrade pip setuptools wheel

Write-Host "Installing runtime dependencies..." -ForegroundColor Cyan
& $pythonExe -m pip install -r requirements.txt

if ($InstallTestDeps) {
  Write-Host "Installing test dependencies..." -ForegroundColor Cyan
  & $pythonExe -m pip install -r requirements.test.txt
}

Write-Host ""
Write-Host "Environment ready." -ForegroundColor Green
Write-Host "Activate with:" -ForegroundColor Green
Write-Host "  $VenvDir\\Scripts\\Activate.ps1" -ForegroundColor Green
