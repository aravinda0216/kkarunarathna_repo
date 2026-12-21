#!/bin/bash
# Local dev/demo orchestration (E11-S2). Runs in the foreground; Ctrl+C / SIGTERM stops everything.
# Ports can be overridden with BACKEND_PORT / FRONTEND_PORT (the frontend proxy targets :8000);
# the backend binds BACKEND_HOST (default 127.0.0.1).
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"
BACKEND_PORT="${BACKEND_PORT:-8000}"
FRONTEND_PORT="${FRONTEND_PORT:-4200}"
# Loopback only by default: the backend has a passwordless demo sign-in (APP_ENV=dev). Set
# BACKEND_HOST=0.0.0.0 deliberately to expose it on the network.
BACKEND_HOST="${BACKEND_HOST:-127.0.0.1}"

port_in_use() { lsof -nP -iTCP:"$1" -sTCP:LISTEN >/dev/null 2>&1; }

for spec in "backend:$BACKEND_PORT" "frontend:$FRONTEND_PORT"; do
  if port_in_use "${spec#*:}"; then
    echo "✗ Cannot start the ${spec%%:*}: port ${spec#*:} is already in use. Stop the process using it or set $(echo "${spec%%:*}" | tr a-z A-Z)_PORT." >&2
    exit 1
  fi
done

echo "=== Bootstrapping dev environment ==="
if [ ! -d backend/.venv ]; then (cd backend && uv sync); fi
if [ ! -d frontend/node_modules ]; then (cd frontend && npm ci); fi

if [ -f ".env.example" ] && [ ! -f ".env" ]; then
  cp .env.example .env
  echo "Created .env from .env.example — add your API keys"
fi

# Job control gives every background job its own process group, so the whole tree
# (uv -> uvicorn, npx -> node) can be signalled at once.
set -m
mkdir -p .run
PIDS=()

stop_children() {
  trap '' INT TERM
  local pid
  for pid in ${PIDS[@]+"${PIDS[@]}"}; do kill -TERM -- "-$pid" 2>/dev/null || true; done
  for _ in $(seq 1 30); do
    local alive=0
    for pid in ${PIDS[@]+"${PIDS[@]}"}; do kill -0 -- "-$pid" 2>/dev/null && alive=1; done
    [ "$alive" -eq 0 ] && return 0
    sleep 0.1
  done
  for pid in ${PIDS[@]+"${PIDS[@]}"}; do kill -KILL -- "-$pid" 2>/dev/null || true; done
}
on_signal() { echo; echo "Stopping backend and frontend..."; stop_children; exit 0; }
trap on_signal INT TERM
trap stop_children EXIT

# Single worker, no --reload, so an editor save never wipes the in-memory demo data.
# Demo seeding and the stub sign-in are opted into explicitly here (both default off/dev-only).
(cd backend && exec env APP_ENV=dev AUTH_MODE=demo SEED_DEMO_DATA=true \
  uv run uvicorn src.main:app --host "$BACKEND_HOST" --port "$BACKEND_PORT") > .run/backend.log 2>&1 &
PIDS+=($!)
echo "${PIDS[0]}" > .run/backend.pid
(cd frontend && exec npx ng serve --port "$FRONTEND_PORT") > .run/frontend.log 2>&1 &
PIDS+=($!)
echo "${PIDS[1]}" > .run/frontend.pid

echo "Waiting for services..."
scripts/ci/wait_for_health.sh "http://127.0.0.1:$BACKEND_PORT/health" 120 backend \
  || { echo "See .run/backend.log" >&2; exit 1; }
scripts/ci/wait_for_health.sh "http://127.0.0.1:$FRONTEND_PORT" 240 frontend \
  || { echo "See .run/frontend.log" >&2; exit 1; }

echo "=== Environment ready (backend :$BACKEND_PORT, frontend :$FRONTEND_PORT) — Ctrl+C to stop ==="

# Stay in the foreground; exit non-zero if either child dies unexpectedly.
# (bash 3.2 on macOS has no `wait -n`, so poll; signals are handled between sleeps.)
while kill -0 "${PIDS[0]}" 2>/dev/null && kill -0 "${PIDS[1]}" 2>/dev/null; do sleep 1; done
echo "✗ A child process exited unexpectedly — see .run/*.log" >&2
exit 1
