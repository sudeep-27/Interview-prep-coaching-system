param(
    [string]$DbUser = "interview_prep_app",
    [string]$DbName = "interview_prep_db"
)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$BackupDir = Join-Path $Root "backups"
New-Item -ItemType Directory -Force -Path $BackupDir | Out-Null
$Timestamp = Get-Date -Format "yyyyMMdd-HHmmss"
$OutFile = Join-Path $BackupDir "$DbName-$Timestamp.sql"
$MysqlDump = "C:\Program Files\MySQL\MySQL Server 8.0\bin\mysqldump.exe"

& $MysqlDump -h 127.0.0.1 -u $DbUser -p --single-transaction --routines --triggers $DbName | Out-File -FilePath $OutFile -Encoding utf8
Write-Host "Backup written to $OutFile" -ForegroundColor Green
