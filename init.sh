#!/bin/bash
set -euo pipefail

echo "=== Bootstrapping dev environment ==="

# Backend dependencies
cd backend && uv sync && cd ..

# Frontend dependencies
cd frontend && npm ci && cd ..

# Environment
if [ -f ".env.example" ] && [ ! -f ".env" ]; then
  cp .env.example .env
  echo "Created .env from .env.example — add your API keys"
fi

# Local dev servers (no Docker; SQLite runs in-memory inside the backend process)
mkdir -p .run
(cd backend && nohup uv run uvicorn src.main:app --host 0.0.0.0 --port 8000 > ../.run/backend.log 2>&1 & echo $! > ../.run/backend.pid)
(cd frontend && nohup npx ng serve --port 4200 > ../.run/frontend.log 2>&1 & echo $! > ../.run/frontend.pid)

# Health checks
echo "Waiting for services..."
wait_for() {
  local url=$1 name=$2
  for i in 1 2 3 4 5 6 7 8 9 10; do
    if curl -sf "$url" > /dev/null; then echo "✓ $name is up ($url)"; return 0; fi
    sleep $((i * 2))
  done
  echo "✗ $name failed health check ($url) — see .run/ logs"; return 1
}
wait_for "http://localhost:8000/health" "backend"
wait_for "http://localhost:4200" "frontend"

echo "=== Environment ready ==="
