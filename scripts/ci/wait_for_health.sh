#!/bin/bash
# Poll a URL until it returns 2xx. Usage: wait_for_health.sh [url] [timeout_seconds] [name]
# Defaults: http://localhost:8000/health, 120 s. Exits non-zero on timeout.
set -u
URL="${1:-http://localhost:${BACKEND_PORT:-8000}/health}"
TIMEOUT="${2:-120}"
NAME="${3:-$URL}"
deadline=$((SECONDS + TIMEOUT))
while [ "$SECONDS" -lt "$deadline" ]; do
  if curl -sf -o /dev/null --max-time 2 "$URL"; then
    echo "✓ $NAME is up ($URL)"
    exit 0
  fi
  sleep 0.25
done
echo "✗ $NAME did not become healthy within ${TIMEOUT}s ($URL)" >&2
exit 1
