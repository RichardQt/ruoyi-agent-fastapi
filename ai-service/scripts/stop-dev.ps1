# Stop the AgentScope sidecar started by start-services.ps1.
$ErrorActionPreference = 'SilentlyContinue'

$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$pidFile = Join-Path $root '.run\ai-service.pid'
if (Test-Path $pidFile) {
    $processId = Get-Content $pidFile
    Stop-Process -Id $processId -Force
    Remove-Item $pidFile -Force
}

$connection = Get-NetTCPConnection -LocalPort 9100 -State Listen -ErrorAction SilentlyContinue
if ($connection) {
    Stop-Process -Id $connection.OwningProcess -Force
}
