$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$ApiDir = Join-Path $Root "apps\api"

Push-Location $ApiDir
try {
    uv run alembic upgrade head
} finally {
    Pop-Location
}
