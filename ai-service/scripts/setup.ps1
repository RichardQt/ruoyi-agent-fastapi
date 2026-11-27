# Setup the AgentScope sidecar virtualenv and local .env file.
$ErrorActionPreference = 'Stop'

$root = Split-Path -Parent $PSScriptRoot
$repoRoot = Split-Path -Parent $root
$backendPython = Join-Path $repoRoot 'ruoyi-fastapi-backend\.venv\Scripts\python.exe'
$venvPath = Join-Path $root '.venv'
$venvPython = Join-Path $venvPath 'Scripts\python.exe'

if (-not (Test-Path $venvPython)) {
    if (Test-Path $backendPython) {
        & $backendPython -m venv $venvPath
    } else {
        py -3.11 -m venv $venvPath
    }
}

& $venvPython -m pip install -U pip
& $venvPython -m pip install -r (Join-Path $root 'requirements.txt')

$envPath = Join-Path $root '.env'
if (-not (Test-Path $envPath)) {
    Copy-Item (Join-Path $root '.env.example') $envPath
    Write-Host '.env created from .env.example; set AI_SERVICE_INTERNAL_TOKEN and the database password.'
}

Write-Host "Sidecar environment ready: $venvPython"
