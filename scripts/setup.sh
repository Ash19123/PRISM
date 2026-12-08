#!/usr/bin/env bash
# Linux/macOS setup: virtualenv, backend dependencies and (if Node is present) the UI.
# Needs Python 3.12+ (Harbor 0.25.0), git and a running Docker daemon.
set -euo pipefail
cd "$(dirname "$0")/.."

PY="${PYTHON:-python3}"
"$PY" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 12) else "Python 3.12+ is required")'
git --version
docker version --format 'Docker {{.Server.Version}}'

[ -d .venv ] || "$PY" -m venv .venv
.venv/bin/python -m pip install --quiet -r backend/requirements.txt
.venv/bin/harbor --version

if command -v npm >/dev/null 2>&1; then
    (cd frontend && npm ci --no-fund --no-audit && npm run build)
else
    echo "npm not found: skipping the UI build (the pipeline itself does not need it)"
fi
echo "Setup complete. Run the factory with: .venv/bin/python scripts/run_pipeline.py --seed 7"
