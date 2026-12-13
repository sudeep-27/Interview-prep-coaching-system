$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$ApiDir = Join-Path $Root "apps\api"
$WebDir = Join-Path $Root "apps\web"

Write-Host "=== Running Backend Pytest Suite ===" -ForegroundColor Cyan
Push-Location $ApiDir
try {
    uv run pytest -v
} finally {
    Pop-Location
}

Write-Host "=== Running Frontend Vitest Suite ===" -ForegroundColor Cyan
Push-Location $WebDir
try {
    npm test
} finally {
    Pop-Location
}
