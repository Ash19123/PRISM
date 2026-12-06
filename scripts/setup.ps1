# Creates the venv, installs backend deps, builds the frontend.
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)
if (-not (Test-Path .venv)) { python -m venv .venv }
.\.venv\Scripts\python -m pip install -r backend/requirements.txt
Push-Location frontend; npm install; npm run build; Pop-Location
docker version --format '{{.Server.Version}}'
.\.venv\Scripts\harbor --version
