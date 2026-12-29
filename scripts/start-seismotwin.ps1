# SeismoTwin Windows PowerShell Startup Script
# - Works from the project root including paths with spaces and parentheses
# - Verifies Python (.venv preferred), Node.js, and installed node_modules
# - Prefers existing src/api/dashboard_api.py (if present), else discovers FastAPI(...)
# - Launches the Express + Vite proxy (server.ts) directly via tsx on Windows
#   (avoids bash-only "PORT=3000 tsx server.ts" failure inside cmd.exe)
# - Avoids starting duplicate backend or frontend servers
# - Tracks ONLY PIDs launched by this script in logs/seismotwin-pids.json
# - Never modifies .env files or deletes datasets, models, or research outputs
param(
  [int]$BackendPort = 8000,
  [int]$FrontendPort = 3000,
  [string]$BackendUrl = $env:FASTAPI_BACKEND_URL,
  [string]$BackendModule = "",
  [switch]$SkipBackendStart
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot "..")).Path
Set-Location -LiteralPath $RepoRoot

$LogsDir = Join-Path $RepoRoot "logs"
$PidFile = Join-Path $LogsDir "seismotwin-pids.json"
if (-not (Test-Path -LiteralPath $LogsDir)) {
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
      # Try next candidate health path
    }
  }
  return $null
}

function Save-StartedPid([string]$Role, [System.Diagnostics.Process]$Proc, [int]$Port) {
  $entries = @()
  if (Test-Path -LiteralPath $PidFile) {
    try {
      $raw = Get-Content -LiteralPath $PidFile -Raw -ErrorAction Stop
      if ($raw -and $raw.Trim()) {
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
  $entries | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $PidFile -Encoding UTF8
}

function Find-FastApiEntryPoint([string]$Root) {
  # Check known SeismoTwin entry point first (only if it actually exists)
  $PrimaryCandidate = Join-Path $Root "src\api\dashboard_api.py"
  if (Test-Path -LiteralPath $PrimaryCandidate) {
    $primaryContent = Get-Content -LiteralPath $PrimaryCandidate -Raw -ErrorAction SilentlyContinue
    if ($primaryContent -match "(?m)^app\s*(?::\s*FastAPI)?\s*=\s*FastAPI\s*\(") {
      return [pscustomobject]@{
        File   = $PrimaryCandidate
        Module = "src.api.dashboard_api:app"
      }
    }
  }

  $SearchRoots = @("src", "backend", "api", "app") |
    ForEach-Object { Join-Path $Root $_ } |
    Where-Object { Test-Path -LiteralPath $_ }

  $PyFiles = @()
  foreach ($dir in $SearchRoots) {
    $PyFiles += Get-ChildItem -LiteralPath $dir -Filter "*.py" -Recurse -File -ErrorAction SilentlyContinue |
      Where-Object { $_.FullName -notmatch "\\(\.venv|venv|__pycache__|\.git|tests|notebooks|node_modules)\\" }
  }
  $PyFiles += Get-ChildItem -LiteralPath $Root -Filter "*.py" -File -ErrorAction SilentlyContinue

  foreach ($file in $PyFiles) {
    $content = Get-Content -LiteralPath $file.FullName -Raw -ErrorAction SilentlyContinue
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

Write-Host "Project Root : $RepoRoot" -ForegroundColor Cyan

# 1. Verify required project files
$FrontendDir = Join-Path $RepoRoot "frontend"
$FrontendPkgPath = Join-Path $FrontendDir "package.json"
$RootPkgPath = Join-Path $RepoRoot "package.json"
$RootServerPath = Join-Path $RepoRoot "server.ts"

if (-not (Test-Path -LiteralPath $FrontendPkgPath)) {
  Write-Error "Missing required file: $FrontendPkgPath"
  exit 1
}

# 2. Verify Node.js
if (-not (Get-Command node -ErrorAction SilentlyContinue)) {
  Write-Error "Node.js was not found in PATH. Install Node.js 20+ before starting SeismoTwin."
  exit 1
}

# 3. Verify JavaScript dependencies exist
$UseRootExpressProxy = (Test-Path -LiteralPath $RootPkgPath) -and (Test-Path -LiteralPath $RootServerPath)
$RootNodeModules = Join-Path $RepoRoot "node_modules"
$FrontendNodeModules = Join-Path $FrontendDir "node_modules"
if ($UseRootExpressProxy -and -not (Test-Path -LiteralPath $RootNodeModules)) {
  Write-Error "Missing root node_modules. Run 'npm install' (or 'bun install') inside `"$RepoRoot`" first."
  exit 1
}
if (-not (Test-Path -LiteralPath $FrontendNodeModules) -and -not (Test-Path -LiteralPath $RootNodeModules)) {
  Write-Error "Missing frontend dependencies. Run 'npm install' inside `"$FrontendDir`" first."
  exit 1
}

# 4. Verify Python (.venv preferred)
$VenvCandidates = @(
  (Join-Path $RepoRoot ".venv\Scripts\python.exe"),
  (Join-Path $RepoRoot "venv\Scripts\python.exe")
)
$PythonExe = $VenvCandidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
if (-not $PythonExe) {
  Write-Host "Warning: .venv\Scripts\python.exe not found; checking system PATH for python..." -ForegroundColor Yellow
  $sysPy = Get-Command python -ErrorAction SilentlyContinue
  if ($sysPy) { $PythonExe = $sysPy.Source }
}
if (-not $PythonExe) {
  Write-Error "Python was not found in .venv\Scripts\python.exe or PATH."
  exit 1
}
Write-Host "Using Python : $PythonExe" -ForegroundColor Cyan

# 5. Backend: reuse if healthy, otherwise discover & start real FastAPI app
$TargetBackendUrl = if ($BackendUrl) { $BackendUrl.TrimEnd("/") } else { "http://127.0.0.1:$BackendPort" }
$HealthyPath = Test-BackendHealth $TargetBackendUrl

if ($HealthyPath) {
  Write-Host "Backend already healthy at $TargetBackendUrl$HealthyPath (skipping duplicate start)." -ForegroundColor Green
  $env:FASTAPI_BACKEND_URL = $TargetBackendUrl
} elseif (Test-PortOpen $BackendPort) {
  Write-Host "Warning: Port $BackendPort is already in use, but health check did not return 2xx at $TargetBackendUrl." -ForegroundColor Yellow
} elseif (-not $SkipBackendStart) {
  & $PythonExe -c "import uvicorn" 2>$null
  if ($LASTEXITCODE -ne 0) {
    Write-Host "Warning: 'uvicorn' is not installed in $PythonExe." -ForegroundColor Yellow
    if (Test-Path -LiteralPath (Join-Path $RepoRoot "requirements-dashboard.txt")) {
      Write-Host "Install dependencies with: `"$PythonExe`" -m pip install -r requirements-dashboard.txt" -ForegroundColor DarkGray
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
        -ArgumentList @("-m", "uvicorn", $ResolvedModule, "--host", "127.0.0.1", "--port", "$BackendPort") `
        -WorkingDirectory $RepoRoot `
        -RedirectStandardOutput $BackendOutLog `
        -RedirectStandardError $BackendErrLog `
        -WindowStyle Minimized `
        -PassThru

      Save-StartedPid -Role "backend" -Proc $BackendProc -Port $BackendPort
      Write-Host "Started FastAPI backend (PID $($BackendProc.Id)). Waiting for health check..." -ForegroundColor Cyan

      # Always point the Express proxy at the backend port we just launched,
      # even if cold-start data loading is still finishing.
      $env:FASTAPI_BACKEND_URL = $TargetBackendUrl

      for ($i = 0; $i -lt 180; $i++) {
        Start-Sleep -Milliseconds 500
        if ($BackendProc.HasExited) {
          Write-Host "ERROR: FastAPI backend exited early (code $($BackendProc.ExitCode)). Inspect $BackendErrLog" -ForegroundColor Red
          if (Test-Path -LiteralPath $BackendErrLog) {
            Get-Content -LiteralPath $BackendErrLog -Tail 20 | ForEach-Object { Write-Host "  $_" -ForegroundColor DarkRed }
          }
          break
        }
        $HealthyPath = Test-BackendHealth $TargetBackendUrl
        if ($HealthyPath) { break }
      }

      if ($HealthyPath) {
        Write-Host "Backend healthy at $TargetBackendUrl$HealthyPath" -ForegroundColor Green
      } elseif (-not $BackendProc.HasExited) {
        Write-Host "Warning: Backend process is running and warming up (not healthy after 90s yet). Inspect $BackendErrLog" -ForegroundColor Yellow
      }
    } else {
      Write-Host "Warning: No FastAPI(...) entry point found in src/, backend/, api/, app/, or root." -ForegroundColor Yellow
      Write-Host "Start with explicit module if needed: .\scripts\start-seismotwin.ps1 -BackendModule `"src.api.dashboard_api:app`"" -ForegroundColor DarkGray
    }
  }
}

# 6. Frontend: Express + Vite proxy (server.ts) launched cleanly via tsx (Windows-safe)
if ($UseRootExpressProxy) {
  $env:VITE_API_BASE_URL = ""
  if ($FrontendPort -ne 3000) {
    Write-Host "Note: server.ts binds port 3000 in development mode unless NODE_ENV=production." -ForegroundColor Yellow
    $FrontendPort = 3000
  }
} elseif (-not $env:VITE_API_BASE_URL) {
  $env:VITE_API_BASE_URL = $TargetBackendUrl
}

$FrontendUrl = "http://localhost:$FrontendPort"
if (Test-PortOpen $FrontendPort) {
  Write-Host "Frontend already listening on port $FrontendPort (skipping duplicate start)." -ForegroundColor Green
} else {
  $FrontendOutLog = Join-Path $LogsDir "frontend.out.log"
  $FrontendErrLog = Join-Path $LogsDir "frontend.err.log"
  $env:PORT = "$FrontendPort"

  if ($UseRootExpressProxy) {
    $LocalTsxCmd = Join-Path $RepoRoot "node_modules\.bin\tsx.cmd"
    if (Test-Path -LiteralPath $LocalTsxCmd) {
      $LaunchExe = $LocalTsxCmd
      $LaunchArgs = @("server.ts")
    } else {
      $NpxCmd = if (Get-Command npx.cmd -ErrorAction SilentlyContinue) { "npx.cmd" } else { "npx" }
      $LaunchExe = $NpxCmd
      $LaunchArgs = @("tsx", "server.ts")
    }
    Write-Host "Starting Express + Vite proxy ($FrontendUrl) via $LaunchExe ..." -ForegroundColor Cyan
    $FrontendProc = Start-Process `
      -FilePath $LaunchExe `
      -ArgumentList $LaunchArgs `
      -WorkingDirectory $RepoRoot `
      -RedirectStandardOutput $FrontendOutLog `
      -RedirectStandardError $FrontendErrLog `
      -WindowStyle Minimized `
      -PassThru
  } else {
    $NpmCmd = if (Get-Command npm.cmd -ErrorAction SilentlyContinue) { "npm.cmd" } else { "npm" }
    Write-Host "Starting standalone Vite dev server on port $FrontendPort..." -ForegroundColor Cyan
    $FrontendProc = Start-Process `
      -FilePath $NpmCmd `
      -ArgumentList @("run", "dev", "--", "--port", "$FrontendPort", "--host", "127.0.0.1") `
      -WorkingDirectory $FrontendDir `
      -RedirectStandardOutput $FrontendOutLog `
      -RedirectStandardError $FrontendErrLog `
      -WindowStyle Minimized `
      -PassThru
  }

  Save-StartedPid -Role "frontend" -Proc $FrontendProc -Port $FrontendPort
  for ($i = 0; $i -lt 30; $i++) {
    Start-Sleep -Milliseconds 400
    if ($FrontendProc.HasExited) {
      Write-Host "ERROR: Frontend exited early (code $($FrontendProc.ExitCode)). Inspect $FrontendErrLog" -ForegroundColor Red
      if (Test-Path -LiteralPath $FrontendErrLog) {
        Get-Content -LiteralPath $FrontendErrLog -Tail 20 | ForEach-Object { Write-Host "  $_" -ForegroundColor DarkRed }
      }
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
  Write-Host "               Frontend proxy will honestly return HTTP 503 until FastAPI is running." -ForegroundColor DarkGray
}
Write-Host "PID Ledger   : $PidFile" -ForegroundColor DarkGray
Write-Host "Logs Folder  : $LogsDir" -ForegroundColor DarkGray
Write-Host "Stop command : .\scripts\stop-seismotwin.ps1" -ForegroundColor DarkGray
