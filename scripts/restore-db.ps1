param(
    [Parameter(Mandatory=$true)][string]$SqlFile,
    [string]$DbUser = "interview_prep_app",
    [string]$DbName = "interview_prep_db"
)
$ErrorActionPreference = "Stop"
$MysqlBin = "C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe"
Get-Content $SqlFile -Raw | & $MysqlBin -h 127.0.0.1 -u $DbUser -p $DbName
Write-Host "Database restored from $SqlFile" -ForegroundColor Green
