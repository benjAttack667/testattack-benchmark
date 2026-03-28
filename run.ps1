param(
  [switch]$NoReset
)

$ErrorActionPreference = "Stop"

# Ensure we run from repo root
$repoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $repoRoot

Write-Host "== TestAttack Benchmark (Docker) ==" -ForegroundColor Cyan

function Assert-DockerAvailable {
  $deadline = (Get-Date).AddSeconds(75)
  while ((Get-Date) -lt $deadline) {
    try {
      docker version | Out-Null
      if ($LASTEXITCODE -eq 0) { break }
    } catch {
      # ignore transient startup errors while Docker Desktop/WSL2 initializes
    }
    Start-Sleep -Seconds 2
  }

  try {
    docker version | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "docker version returned exit code $LASTEXITCODE" }
  } catch {
    Write-Host "Docker does not seem to be running or reachable (yet)." -ForegroundColor Red
    Write-Host "- Start Docker Desktop" -ForegroundColor Yellow
    Write-Host "- Wait ~30-60s for the Linux engine (WSL2) to be ready" -ForegroundColor Yellow
    Write-Host "- Then re-run: ./run.ps1" -ForegroundColor Yellow
    Write-Host "" 
    Write-Host "If it still fails, try in a terminal:" -ForegroundColor Yellow
    Write-Host "  docker info" -ForegroundColor Yellow
    throw "Docker is not available: $($_.Exception.Message)"
  }

  try {
    docker compose version | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "docker compose returned exit code $LASTEXITCODE" }
  } catch {
    Write-Host "docker compose is not available." -ForegroundColor Red
    Write-Host "Update Docker Desktop or install the Docker Compose plugin." -ForegroundColor Yellow
    throw "docker compose is not available: $($_.Exception.Message)"
  }
}

function Assert-LastExitCode([string]$Step) {
  if ($LASTEXITCODE -ne 0) {
    throw "$Step failed (exit code $LASTEXITCODE)."
  }
}

function Get-DockerContainersPublishingPort([int]$Port) {
  try {
    $out = docker ps --filter "publish=$Port" --format "{{.Names}}\t{{.Image}}\t{{.Ports}}" 2>$null
    if ($LASTEXITCODE -ne 0) { return @() }
    return @($out | Where-Object { $_ -and $_.Trim().Length -gt 0 })
  } catch {
    return @()
  }
}

function Get-ComposeContainerNames {
  try {
    $out = docker compose ps --format "{{.Name}}" 2>$null
    if ($LASTEXITCODE -ne 0) { return @() }
    return @($out | Where-Object { $_ -and $_.Trim().Length -gt 0 })
  } catch {
    return @()
  }
}

Assert-DockerAvailable

if (-not $NoReset) {
  Write-Host "Resetting containers (clean run)..." -ForegroundColor Yellow
  docker compose down --remove-orphans | Out-Null
  Assert-LastExitCode "docker compose down"
}

foreach ($port in @(9200, 5601)) {
  Write-Host "Checking if port $port is already in use..." -ForegroundColor Yellow
  $inUse = $false
  try {
    $inUse = (Test-NetConnection -ComputerName "127.0.0.1" -Port $port -WarningAction SilentlyContinue).TcpTestSucceeded
  } catch {
    $inUse = $false
  }

  if ($inUse) {
    $dockerPortUsers = Get-DockerContainersPublishingPort $port
    if ($dockerPortUsers.Count -gt 0) {
      $ourContainers = Get-ComposeContainerNames
      $foreign = @()
      foreach ($line in $dockerPortUsers) {
        $name = ($line -split "\t")[0]
        if (-not ($ourContainers -contains $name)) {
          $foreign += $line
        }
      }

      if ($foreign.Count -gt 0) {
        Write-Host "Port $port is already allocated by another Docker stack:" -ForegroundColor Red
        $foreign | ForEach-Object { Write-Host "  $_" -ForegroundColor Red }
        Write-Host "Stop the other stack first (common case: elk/ compose)." -ForegroundColor Yellow
        Write-Host "Examples:" -ForegroundColor Yellow
        Write-Host "  cd .\elk; docker compose down" -ForegroundColor Yellow
        Write-Host "  docker stop <container_name>" -ForegroundColor Yellow
        throw "Cannot start because port $port is already in use."
      }

      if (-not $NoReset) {
        Write-Host "Port $port is already used by this project stack; continuing." -ForegroundColor DarkGray
      } else {
        Write-Host "Port $port is already used by this project stack (NoReset)." -ForegroundColor DarkGray
      }
    } else {
      throw "Port $port is already in use by another process. Stop it before running this script."
    }
  }
}

Write-Host "Starting ELK (elasticsearch/kibana/logstash)..." -ForegroundColor Yellow
docker compose up -d --build elasticsearch kibana logstash | Out-Null
Assert-LastExitCode "docker compose up (elasticsearch/kibana/logstash)"

Write-Host "Configuring Kibana (importing data views)..." -ForegroundColor Yellow
docker compose up --no-build kibana_setup | Out-Null
if ($LASTEXITCODE -ne 0) {
  Write-Host "Kibana setup failed. Recent logs:" -ForegroundColor Red
  try { docker compose logs kibana_setup --no-color | Out-Host } catch { }
  try { docker compose logs kibana --tail 200 --no-color | Out-Host } catch { }
  Write-Host "If Kibana/ES are unstable, increase Docker Desktop memory (often ~4-6 GB)." -ForegroundColor Yellow
  throw "docker compose up (kibana_setup) failed (exit code $LASTEXITCODE)."
}

Write-Host "Waiting for Elasticsearch container health..." -ForegroundColor Yellow
$esContainerId = (docker compose ps -q elasticsearch).Trim()
Assert-LastExitCode "docker compose ps -q elasticsearch"

if (-not $esContainerId) {
  throw "Could not find the Elasticsearch container for this compose project."
}

$deadline = (Get-Date).AddMinutes(3)
while ((Get-Date) -lt $deadline) {
  $health = ""
  try {
    $health = (docker inspect -f "{{.State.Health.Status}}" $esContainerId 2>$null).Trim()
  } catch {
    $health = ""
  }

  if ($health -eq "healthy") {
    break
  }

  $state = ""
  try {
    $state = (docker inspect -f "{{.State.Status}}" $esContainerId 2>$null).Trim()
  } catch {
    $state = ""
  }
  if ($state -eq "exited" -or $state -eq "dead") {
    throw "Elasticsearch container exited while starting. Check: docker compose logs elasticsearch"
  }

  Start-Sleep -Seconds 2
}

$finalHealth = (docker inspect -f "{{.State.Health.Status}}" $esContainerId 2>$null).Trim()
if ($finalHealth -ne "healthy") {
  throw "Elasticsearch did not become healthy within 3 minutes. Check: docker compose logs elasticsearch"
}

Write-Host "Elasticsearch is ready. Running benchmark..." -ForegroundColor Yellow

docker compose run --rm benchmark
Assert-LastExitCode "docker compose run benchmark"

if (-not (Test-Path -Path (Join-Path $repoRoot "results\scored_results.csv"))) {
  Write-Host "Note: results\\scored_results.csv was not generated (run may have stopped before scoring)." -ForegroundColor Yellow
  Write-Host "You can compute scores from existing raw outputs with:" -ForegroundColor Yellow
  Write-Host "  docker compose run --rm benchmark python annotation/score_results.py" -ForegroundColor Yellow
}

Write-Host "" 
Write-Host "Done." -ForegroundColor Green
Write-Host "Kibana UI:  http://localhost:5601" -ForegroundColor Green
Write-Host "ES API:     http://localhost:9200" -ForegroundColor Green
Write-Host "" 
Write-Host "To stop everything:" -ForegroundColor Cyan
Write-Host "  docker compose down" -ForegroundColor Cyan
Write-Host "" 
Write-Host "Tip: to rerun without resetting containers, use:" -ForegroundColor DarkGray
Write-Host "  .\run.ps1 -NoReset" -ForegroundColor DarkGray
