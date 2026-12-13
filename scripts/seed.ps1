param(
    [switch]$IncludeDevAccounts
)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$ApiDir = Join-Path $Root "apps\api"
$SeedScript = Join-Path $Root "database\seed\seed_db.py"

Push-Location $ApiDir
try {
    if ($IncludeDevAccounts) {
        uv run python $SeedScript --include-dev-accounts
    } else {
        uv run python $SeedScript
    }
} finally {
    Pop-Location
}
