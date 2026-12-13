$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$ApiDir = Join-Path $Root "apps\api"

Push-Location $ApiDir
try {
    uv run python -m app.cli create-admin
} finally {
    Pop-Location
}
