$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$WebDir = Join-Path $Root "apps\web"

Push-Location $WebDir
try {
    npm run dev
} finally {
    Pop-Location
}
