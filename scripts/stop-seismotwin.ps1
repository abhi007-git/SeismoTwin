# SeismoTwin Windows PowerShell Stop Script
# Stops ONLY the processes recorded by scripts/start-seismotwin.ps1 in logs/seismotwin-pids.json.
# Safe with paths containing spaces and parentheses; never kills unrelated processes or deletes data.
param(
  [ValidateSet("all", "frontend", "backend")]
  [string]$Target = "all"
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot "..")).Path
$PidFile = Join-Path $RepoRoot "logs\seismotwin-pids.json"

if (-not (Test-Path -LiteralPath $PidFile)) {
  Write-Host "No PID ledger found at $PidFile. Nothing launched by start-seismotwin.ps1 is tracked." -ForegroundColor Yellow
  exit 0
}

$raw = Get-Content -LiteralPath $PidFile -Raw -ErrorAction SilentlyContinue
if (-not $raw -or -not $raw.Trim()) {
  Remove-Item -LiteralPath $PidFile -Force -ErrorAction SilentlyContinue
  Write-Host "PID ledger was empty. Cleaned up." -ForegroundColor Yellow
  exit 0
}

$entries = @($raw | ConvertFrom-Json)
$remaining = @()

foreach ($entry in $entries) {
  if ($Target -ne "all" -and $entry.role -ne $Target) {
    $remaining += $entry
    continue
  }

  $proc = Get-Process -Id $entry.pid -ErrorAction SilentlyContinue
  if (-not $proc) {
    Write-Host "$($entry.role) PID $($entry.pid) is already stopped." -ForegroundColor DarkGray
    continue
  }

  # Safety check: verify process name matches before stopping
  if ($entry.name -and $proc.ProcessName -ne $entry.name) {
    Write-Host "Skipping PID $($entry.pid): process name changed ($($entry.name) -> $($proc.ProcessName))." -ForegroundColor Yellow
    continue
  }

  Write-Host "Stopping $($entry.role) process tree (PID $($entry.pid), $($entry.name))..." -ForegroundColor Cyan
  & taskkill.exe /PID $entry.pid /T /F 2>$null | Out-Null
  if ($LASTEXITCODE -ne 0) {
    Stop-Process -Id $entry.pid -Force -ErrorAction SilentlyContinue
  }
  Write-Host "Stopped $($entry.role) (PID $($entry.pid))." -ForegroundColor Green
}

if ($remaining.Count -gt 0) {
  $remaining | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $PidFile -Encoding UTF8
} else {
  Remove-Item -LiteralPath $PidFile -Force -ErrorAction SilentlyContinue
}
