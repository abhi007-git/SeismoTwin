# SeismoTwin Windows PowerShell Startup Script
# Automatically detects an existing local FastAPI backend if present on disk,
# probes http://127.0.0.1:8000/api/v1/health, and launches the Express + Vite
# frontend host on port 3000 without modifying .env secrets.
param(
  [int]$Port = 3000,
  [int]$BackendPort = 8000,
  [string]$BackendUrl = $env:FASTAPI_BACKEND_URL,
  [string]$BackendModule = "",
  [switch]$SkipBackendStart
)

$ErrorActionPreference = "Stop"
$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $RepoRoot

if (-not (Get-Command node -ErrorAction SilentlyContinue)) {
  Write-Error "Node.js is not installed or not in PATH."
}

function Test-BackendHealth([string]$BaseUrl) {
  foreach ($healthPath in @("/api/v1/health", "/health")) {
    try {
      $resp = Invoke-WebRequest -Uri "$BaseUrl$healthPath" -Method GET -TimeoutSec 2 -UseBasicParsing -ErrorAction Stop
      if ($resp.StatusCode -ge 200 -and $resp.StatusCode -lt 300) {
        return $healthPath
      }
    } catch {
      # Try next path
    }
  }
  return $null
}

$TargetBackendUrl = if ($BackendUrl) { $BackendUrl.TrimEnd("/") } else { "http://127.0.0.1:$BackendPort" }
$HealthyPath = Test-BackendHealth $TargetBackendUrl

if ($HealthyPath) {
  Write-Host "Detected live FastAPI backend at $TargetBackendUrl$HealthyPath" -ForegroundColor Green
  $env:FASTAPI_BACKEND_URL = $TargetBackendUrl
} elseif (-not $SkipBackendStart) {
  # Auto-discover an existing FastAPI entry point inside the repo if present
  $Candidates = @(
    @{ Dir = "backend"; File = "main.py"; Module = "main:app" },
    @{ Dir = "backend/app"; File = "main.py"; Module = "app.main:app" },
    @{ Dir = "api"; File = "main.py"; Module = "main:app" },
    @{ Dir = "app"; File = "main.py"; Module = "app.main:app" },
    @{ Dir = "."; File = "main.py"; Module = "main:app" }
  )

  $Detected = $null
  if ($BackendModule) {
    $Detected = @{ Dir = "."; Module = $BackendModule }
  } else {
    foreach ($c in $Candidates) {
      $full = Join-Path $RepoRoot (Join-Path $c.Dir $c.File)
      if (Test-Path $full) {
        $content = Get-Content $full -Raw -ErrorAction SilentlyContinue
        if ($content -match "FastAPI\(") {
          $Detected = $c
          break
        }
      }
    }
  }

  if ($Detected) {
    $VenvPython = @(
      (Join-Path $RepoRoot ".venv\Scripts\python.exe"),
      (Join-Path $RepoRoot "backend\.venv\Scripts\python.exe"),
      (Join-Path $RepoRoot "venv\Scripts\python.exe")
    ) | Where-Object { Test-Path $_ } | Select-Object -First 1

    $PythonExe = if ($VenvPython) { $VenvPython } elseif (Get-Command python -ErrorAction SilentlyContinue) { "python" } else { $null }
    if ($PythonExe) {
      $WorkDir = if ($Detected.Dir -eq "backend/app") { Join-Path $RepoRoot "backend" } else { Join-Path $RepoRoot $Detected.Dir }
      Write-Host "Starting discovered FastAPI app ($($Detected.Module)) in $WorkDir ..." -ForegroundColor Cyan
      Start-Process -FilePath $PythonExe -ArgumentList "-m", "uvicorn", $Detected.Module, "--host", "127.0.0.1", "--port", "$BackendPort" -WorkingDirectory $WorkDir -WindowStyle Minimized | Out-Null

      for ($i = 0; $i -lt 15; $i++) {
        Start-Sleep -Milliseconds 600
        $HealthyPath = Test-BackendHealth $TargetBackendUrl
        if ($HealthyPath) { break }
      }

      if ($HealthyPath) {
        Write-Host "FastAPI backend healthy at $TargetBackendUrl$HealthyPath" -ForegroundColor Green
        $env:FASTAPI_BACKEND_URL = $TargetBackendUrl
      } else {
        Write-Host "FastAPI process launched, waiting timed out. Check backend logs or set FASTAPI_BACKEND_URL manually." -ForegroundColor Yellow
      }
    }
  } else {
    Write-Host "No FastAPI backend files found in $RepoRoot." -ForegroundColor Yellow
  }
}

if (-not $env:FASTAPI_BACKEND_URL) {
  Write-Host "FASTAPI_BACKEND_URL is unset. API routes will return HTTP 503 unconfigured until connected." -ForegroundColor Yellow
} else {
  Write-Host "Proxy target: FASTAPI_BACKEND_URL=$($env:FASTAPI_BACKEND_URL)" -ForegroundColor Cyan
}

$env:PORT = "$Port"
Write-Host "Starting SeismoTwin frontend + proxy on http://localhost:$Port ..." -ForegroundColor Green
npx tsx server.ts
