#!/usr/bin/env bash
# Install, build and start Manuscript Prism on http://127.0.0.1:8000
set -euo pipefail
cd "$(dirname "$0")"
[ -d .venv ] || python3 -m venv .venv
. .venv/bin/activate
pip install -q -r backend/requirements.txt
[ -f frontend/out/index.html ] && [ -z "${REBUILD:-}" ] || (cd frontend && npm ci && npm run build)
cd backend
exec uvicorn prism.api:app --host "${HOST:-127.0.0.1}" --port "${PORT:-8000}"
