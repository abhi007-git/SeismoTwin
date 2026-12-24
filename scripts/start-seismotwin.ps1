# SeismoTwin Windows PowerShell Startup Script
# - Runs from the project root (resolved from this script's location)
# - Verifies Node.js and Python (.venv preferred)
# - Discovers an existing FastAPI entry point across src/, backend/, api/, app/, or root
# - Avoids starting duplicate backend or frontend servers if already running
# - Records only the PIDs launched by this script in logs/seismotwin-pids.json
# - Never modifies existing .env files or creates fake backend/data files
param(
  [int]$BackendPort = 8000,
  [int]$FrontendPort = 3000,
  [string]$BackendUrl = $env:FASTAPI_BACKEND_URL,
  [string]$BackendModule = "",
  [switch]$SkipBackendStart
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $RepoRoot

$LogsDir = Join-Path $RepoRoot "logs"
$PidFile = Join-Path $LogsDir "seismotwin-pids.json"
if (-not (Test-Path $LogsDir)) {
  New-Item -ItemType Directory -Path $LogsDir -Force | Out-Null
}

function Test-PortOpen([int]$Port) {
  $conn = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
  return ($null -ne $conn)
}

function Test-BackendHealth([string]$BaseUrl) {
  foreach ($healthPath in @("/api/v1/health", "/health", "/openapi.json")) {
    try {
      $resp = Invoke-WebRequest -Uri "$BaseUrl$healthPath" -Method GET -TimeoutSec 2 -UseBasicParsing -ErrorAction Stop
      if ($resp.StatusCode -ge 200 -and $resp.StatusCode -lt 300) {
        return $healthPath
      }
    } catch {
      # Continue probing candidate health paths
    }
  }
  return $null
}

function Save-StartedPid([string]$Role, [System.Diagnostics.Process]$Proc, [int]$Port) {
  $entries = @()
  if (Test-Path $PidFile) {
    try {
      $raw = Get-Content $PidFile -Raw -ErrorAction Stop
      if ($raw.Trim()) {
        $parsed = $raw | ConvertFrom-Json
        $entries = @($parsed)
      }
    } catch {
      $entries = @()
    }
  }
  $entries = @($entries | Where-Object { $_.role -ne $Role })
  $entries += [pscustomobject]@{
    role      = $Role
    pid       = $Proc.Id
    name      = $Proc.ProcessName
    port      = $Port
    startedAt = (Get-Date).ToUniversalTime().ToString("o")
  }
  $entries | ConvertTo-Json -Depth 4 | Set-Content -Path $PidFile -Encoding UTF8
}

function Find-FastApiEntryPoint([string]$Root) {
  $SearchRoots = @("src", "backend", "api", "app") | ForEach-Object { Join-Path $Root $_ } | Where-Object { Test-Path $_ }
  $PyFiles = @()
  foreach ($dir in $SearchRoots) {
    $PyFiles += Get-ChildItem -Path $dir -Filter "*.py" -Recurse -File -ErrorAction SilentlyContinue |
      Where-Object { $_.FullName -notmatch "\\(\.venv|venv|__pycache__|\.git|tests|notebooks|node_modules)\\" }
  }
  $PyFiles += Get-ChildItem -Path $Root -Filter "*.py" -File -ErrorAction SilentlyContinue

  foreach ($file in $PyFiles) {
    $content = Get-Content $file.FullName -Raw -ErrorAction SilentlyContinue
    if (-not $content) { continue }
    $match = [regex]::Match($content, "(?m)^([A-Za-z_][A-Za-z0-9_]*)\s*(?::\s*FastAPI)?\s*=\s*FastAPI\s*\(")
    if ($match.Success) {
      $varName = $match.Groups[1].Value
      $rel = $file.FullName.Substring($Root.Length).TrimStart("\", "/")
      $mod = ($rel -replace "\.py$", "") -replace "[\\/]", "."
      if ($mod.EndsWith(".__init__")) {
        $mod = $mod.Substring(0, $mod.Length - ".__init__".Length)
      }
      return [pscustomobject]@{
        File   = $file.FullName
        Module = "${mod}:${varName}"
      }
    }
  }
  return $null
}

# 1. Verify Node.js
if (-not (Get-Command node -ErrorAction SilentlyContinue)) {
  Write-Error "Node.js was not found in PATH. Install Node.js 20+ before starting the frontend."
  exit 1
}

# 2. Verify Python (.venv preferred)
$VenvCandidates = @(
  (Join-Path $RepoRoot ".venv\Scripts\python.exe"),
  (Join-Path $RepoRoot "venv\Scripts\python.exe")
)
$PythonExe = $VenvCandidates | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $PythonExe) {
  $sysPy = Get-Command python -ErrorAction SilentlyContinue
  if ($sysPy) { $PythonExe = $sysPy.Source }
}
if (-not $PythonExe) {
  Write-Error "Python was not found in .venv\Scripts\python.exe or PATH."
  exit 1
}
Write-Host "Using Python: $PythonExe" -ForegroundColor Cyan

# 3. Inspect frontend/package.json
$FrontendDir = Join-Path $RepoRoot "frontend"
$FrontendPkgPath = Join-Path $FrontendDir "package.json"
if (-not (Test-Path $FrontendPkgPath)) {
  Write-Error "Missing frontend/package.json at $FrontendPkgPath"
  exit 1
}
$FrontendPkg = Get-Content $FrontendPkgPath -Raw | ConvertFrom-Json
$RootPkgPath = Join-Path $RepoRoot "package.json"
$RootServerPath = Join-Path $RepoRoot "server.ts"
$UseRootExpressProxy = (Test-Path $RootPkgPath) -and (Test-Path $RootServerPath)

# 4. Backend: reuse if healthy, otherwise discover & start
$TargetBackendUrl = if ($BackendUrl) { $BackendUrl.TrimEnd("/") } else { "http://127.0.0.1:$BackendPort" }
$HealthyPath = Test-BackendHealth $TargetBackendUrl

if ($HealthyPath) {
  Write-Host "Backend already running at $TargetBackendUrl$HealthyPath (skipping duplicate start)." -ForegroundColor Green
  $env:FASTAPI_BACKEND_URL = $TargetBackendUrl
} elseif (Test-PortOpen $BackendPort) {
  Write-Host "Port $BackendPort is already in use, but health check did not return 2xx at $TargetBackendUrl." -ForegroundColor Yellow
} elseif (-not $SkipBackendStart) {
  # Verify uvicorn is available in the selected Python environment
  & $PythonExe -c "import uvicorn" 2>$null
  if ($LASTEXITCODE -ne 0) {
    Write-Host "uvicorn is not installed in $PythonExe. Skipping backend auto-start." -ForegroundColor Yellow
    if (Test-Path (Join-Path $RepoRoot "requirements-dashboard.txt")) {
      Write-Host "Install backend dashboard dependencies with: `"$PythonExe`" -m pip install -r requirements-dashboard.txt" -ForegroundColor DarkGray
    }
  } else {
    $ResolvedModule = $BackendModule
    if (-not $ResolvedModule) {
      $Discovered = Find-FastApiEntryPoint $RepoRoot
      if ($Discovered) {
        Write-Host "Discovered FastAPI app: $($Discovered.Module) ($($Discovered.File))" -ForegroundColor Cyan
        $ResolvedModule = $Discovered.Module
      }
    }

    if ($ResolvedModule) {
      $BackendOutLog = Join-Path $LogsDir "backend.out.log"
      $BackendErrLog = Join-Path $LogsDir "backend.err.log"
      $BackendProc = Start-Process `
        -FilePath $PythonExe `
        -ArgumentList "-m", "uvicorn", $ResolvedModule, "--host", "127.0.0.1", "--port", "$BackendPort" `
        -WorkingDirectory $RepoRoot `
        -RedirectStandardOutput $BackendOutLog `
        -RedirectStandardError $BackendErrLog `
        -WindowStyle Minimized `
        -PassThru

      Save-StartedPid -Role "backend" -Proc $BackendProc -Port $BackendPort
      Write-Host "Started FastAPI backend (PID $($BackendProc.Id)). Waiting for health check..." -ForegroundColor Cyan

      for ($i = 0; $i -lt 30; $i++) {
        Start-Sleep -Milliseconds 500
        if ($BackendProc.HasExited) {
          Write-Host "FastAPI backend exited early (exit code $($BackendProc.ExitCode)). See $BackendErrLog" -ForegroundColor Red
          break
        }
        $HealthyPath = Test-BackendHealth $TargetBackendUrl
        if ($HealthyPath) { break }
      }

      if ($HealthyPath) {
        Write-Host "Backend healthy at $TargetBackendUrl$HealthyPath" -ForegroundColor Green
        $env:FASTAPI_BACKEND_URL = $TargetBackendUrl
      } else {
        Write-Host "Backend did not pass health check yet. Check logs: $BackendErrLog" -ForegroundColor Yellow
      }
    } else {
      Write-Host "No FastAPI(...) entry point found in src/, backend/, api/, app/, or root." -ForegroundColor Yellow
      Write-Host "Pass -BackendModule `"your.module:app`" if it uses a factory or custom pattern." -ForegroundColor DarkGray
    }
  }
}

# 5. Frontend: avoid duplicate start; configure local backend URL via process env only
if ($env:FASTAPI_BACKEND_URL) {
  $env:VITE_API_BASE_URL = if ($UseRootExpressProxy) { "" } else { $env:FASTAPI_BACKEND_URL }
} elseif (-not $UseRootExpressProxy) {
  $env:VITE_API_BASE_URL = $TargetBackendUrl
}

$FrontendUrl = "http://localhost:$FrontendPort"
if (Test-PortOpen $FrontendPort) {
  Write-Host "Frontend already listening on port $FrontendPort (skipping duplicate start)." -ForegroundColor Green
} else {
  $FrontendOutLog = Join-Path $LogsDir "frontend.out.log"
  $FrontendErrLog = Join-Path $LogsDir "frontend.err.log"
  $NpmCmd = if (Get-Command npm.cmd -ErrorAction SilentlyContinue) { "npm.cmd" } else { "npm" }

  if ($UseRootExpressProxy) {
    $env:PORT = "$FrontendPort"
    Write-Host "Starting Express + Vite proxy ($FrontendUrl)..." -ForegroundColor Cyan
    $FrontendProc = Start-Process `
      -FilePath $NpmCmd `
      -ArgumentList "run", "dev" `
      -WorkingDirectory $RepoRoot `
      -RedirectStandardOutput $FrontendOutLog `
      -RedirectStandardError $FrontendErrLog `
      -WindowStyle Minimized `
      -PassThru
  } else {
    $DevScript = if ($FrontendPkg.scripts.dev) { $FrontendPkg.scripts.dev } else { "vite" }
    Write-Host "Starting frontend dev script ($DevScript) on port $FrontendPort..." -ForegroundColor Cyan
    $FrontendProc = Start-Process `
      -FilePath $NpmCmd `
      -ArgumentList "run", "dev", "--", "--port", "$FrontendPort", "--host", "127.0.0.1" `
      -WorkingDirectory $FrontendDir `
      -RedirectStandardOutput $FrontendOutLog `
      -RedirectStandardError $FrontendErrLog `
      -WindowStyle Minimized `
      -PassThru
  }

  Save-StartedPid -Role "frontend" -Proc $FrontendProc -Port $FrontendPort
  for ($i = 0; $i -lt 20; $i++) {
    Start-Sleep -Milliseconds 400
    if ($FrontendProc.HasExited) {
      Write-Host "Frontend exited early (exit code $($FrontendProc.ExitCode)). See $FrontendErrLog" -ForegroundColor Red
      break
    }
    if (Test-PortOpen $FrontendPort) { break }
  }
}

Write-Host ""
Write-Host "=== SeismoTwin Local Status ===" -ForegroundColor Cyan
Write-Host "Frontend URL : $FrontendUrl" -ForegroundColor Green
if ($HealthyPath) {
  Write-Host "Backend URL  : $TargetBackendUrl (Health: $TargetBackendUrl$HealthyPath)" -ForegroundColor Green
  Write-Host "Swagger Docs : $TargetBackendUrl/docs" -ForegroundColor Green
} else {
  Write-Host "Backend URL  : NOT CONNECTED ($TargetBackendUrl)" -ForegroundColor Yellow
}
Write-Host "PID Ledger   : $PidFile" -ForegroundColor DarkGray
Write-Host "Logs Folder  : $LogsDir" -ForegroundColor DarkGray
Write-Host "To stop only started processes: .\scripts\stop-seismotwin.ps1" -ForegroundColor DarkGray
