$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) { throw 'Install uv first, then rerun this script. See README.md.' }
if (-not (Get-Command npm.cmd -ErrorAction SilentlyContinue)) { throw 'Install a supported Node.js runtime first. See README.md.' }
Push-Location (Join-Path $projectRoot 'backend')
try {
    & uv sync --frozen
    if ($LASTEXITCODE -ne 0) { throw 'Backend dependency installation failed.' }
    if (-not (Test-Path -LiteralPath '.env')) {
        Copy-Item -LiteralPath '.env.example' -Destination '.env'
    }
} finally { Pop-Location }
Push-Location (Join-Path $projectRoot 'frontend')
try {
    & npm.cmd ci
    if ($LASTEXITCODE -ne 0) { throw 'Frontend dependency installation failed.' }
} finally { Pop-Location }
Write-Host 'Setup complete. Configure backend/.env for real chat, or leave blank for configuration and compilation.'
Write-Host 'Run: powershell -NoProfile -File .\scripts\Start.ps1'
