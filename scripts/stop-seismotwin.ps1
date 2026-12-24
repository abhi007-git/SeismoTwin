# SeismoTwin Windows PowerShell Stop Script
# Stops Node/Express on port 3000, and optionally stops FastAPI on port 8000 with -IncludeBackend.
param(
  [int]$Port = 3000,
  [int]$BackendPort = 8000,
  [switch]$IncludeBackend
)

function Stop-Port([int]$TargetPort, [string]$Label) {
  $connections = Get-NetTCPConnection -LocalPort $TargetPort -State Listen -ErrorAction SilentlyContinue
  if (-not $connections) {
    Write-Host "No $Label process is listening on port $TargetPort." -ForegroundColor Yellow
    return
  }

  $pids = $connections | Select-Object -ExpandProperty OwningProcess -Unique
  foreach ($procId in $pids) {
    Write-Host "Stopping $Label PID $procId on port $TargetPort..." -ForegroundColor Cyan
    Stop-Process -Id $procId -Force -ErrorAction SilentlyContinue
  }
  Write-Host "Stopped $Label on port $TargetPort." -ForegroundColor Green
}

Stop-Port -TargetPort $Port -Label "SeismoTwin frontend/proxy"
if ($IncludeBackend) {
  Stop-Port -TargetPort $BackendPort -Label "FastAPI backend"
}
