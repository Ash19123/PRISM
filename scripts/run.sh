#!/usr/bin/env bash
# Serves the built UI and the API on one port: http://localhost:8000
set -euo pipefail
cd "$(dirname "$0")/.."
exec .venv/bin/python -m uvicorn app.main:app --app-dir backend --port "${PORT:-8000}"
