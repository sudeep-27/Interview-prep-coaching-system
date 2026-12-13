$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$ApiDir = Join-Path $Root "apps\api"
$WebDir = Join-Path $Root "apps\web"

Write-Host "=== InterviewPrep Initial Setup ===" -ForegroundColor Cyan

if (-not (Test-Path (Join-Path $ApiDir ".env"))) {
    Copy-Item (Join-Path $ApiDir ".env.example") (Join-Path $ApiDir ".env")
    Write-Host "Created apps\api\.env from .env.example. Update DB_PASSWORD and secrets before migrating." -ForegroundColor Yellow
}

Push-Location $ApiDir
try {
    Write-Host "Installing backend Python dependencies with uv..."
    uv sync --extra dev
} finally {
    Pop-Location
}

Push-Location $WebDir
try {
    Write-Host "Installing frontend Node.js dependencies with npm..."
    npm install
} finally {
    Pop-Location
}

Write-Host "Setup complete. Next: configure MySQL and apps\api\.env, then run .\scripts\migrate.ps1" -ForegroundColor Green
