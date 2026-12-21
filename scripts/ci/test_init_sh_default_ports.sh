#!/bin/bash
# E11-S2 default-port check for init.sh (group I T-I06): run from the repo root with 8000/4200 free.
# Verifies: health 200 on :8000, frontend 200 on :4200, backend bound to 127.0.0.1 only,
# a second run exits 1 with the port-in-use message, SIGTERM frees both ports.
set -uo pipefail
set -m

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"
OUT="$(mktemp -d)"
FAILED=0
INIT=""
fail() { echo "FAIL: $*"; FAILED=1; }
pass() { echo "PASS: $*"; }
listening() { lsof -nP -iTCP:"$1" -sTCP:LISTEN >/dev/null 2>&1; }
cleanup() { [ -n "$INIT" ] && kill -TERM "$INIT" 2>/dev/null; sleep 1; rm -rf "$OUT"; }
trap cleanup EXIT

if listening 8000 || listening 4200; then echo "ports 8000/4200 must be free before running"; exit 2; fi

./init.sh >"$OUT/run.log" 2>&1 &
INIT=$!
ready=0
for _ in $(seq 1 240); do
  grep -q "Environment ready" "$OUT/run.log" && { ready=1; break; }
  kill -0 "$INIT" 2>/dev/null || break
  sleep 0.5
done
[ "$ready" -eq 1 ] || { fail "stack never became ready: $(tail -20 "$OUT/run.log")"; exit 1; }

[ "$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8000/health)" = "200" ] && pass "backend /health 200" || fail "backend /health not 200"
[ "$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:4200/)" = "200" ] && pass "frontend 200" || fail "frontend not 200"

if lsof -nP -iTCP:8000 -sTCP:LISTEN | grep -q '127.0.0.1:8000' && ! lsof -nP -iTCP:8000 -sTCP:LISTEN | grep -Eq '\*:8000|0\.0\.0\.0:8000'; then
  pass "backend bound to 127.0.0.1 only"
else
  fail "backend not bound to loopback only"
fi

./init.sh >"$OUT/second.log" 2>&1
code=$?
if [ "$code" -eq 1 ] && grep -q "port 8000 is already in use" "$OUT/second.log"; then
  pass "second run exits 1 with the port-in-use message"
else
  fail "second run: exit=$code output: $(cat "$OUT/second.log")"
fi

kill -TERM "$INIT"
freed=0
for _ in $(seq 1 50); do
  if ! listening 8000 && ! listening 4200 && ! kill -0 "$INIT" 2>/dev/null; then freed=1; break; fi
  sleep 0.1
done
[ "$freed" -eq 1 ] && pass "SIGTERM freed 8000 and 4200 within 5 s" || fail "ports still bound after SIGTERM"
wait "$INIT" 2>/dev/null; INIT=""
exit "$FAILED"
