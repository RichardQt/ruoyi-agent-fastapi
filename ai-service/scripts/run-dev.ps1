# Start the AgentScope sidecar in the foreground.
$ErrorActionPreference = 'Stop'

$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) {
    throw 'Sidecar venv not found. Run scripts/setup.ps1 first.'
}

$env:PYTHONIOENCODING = 'utf-8'
Set-Location $root
& $python main.py
