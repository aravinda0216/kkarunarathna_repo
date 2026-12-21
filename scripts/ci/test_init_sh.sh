#!/bin/bash
# E11-S2 smoke test for init.sh: port-in-use failure (AC1) and SIGINT/SIGTERM teardown (AC3).
# Uses spare ports so it never collides with a running dev stack.
set -uo pipefail
set -m  # background jobs must not ignore SIGINT, as a terminal Ctrl+C would deliver it

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
export BACKEND_PORT="${TEST_BACKEND_PORT:-18000}"
export FRONTEND_PORT="${TEST_FRONTEND_PORT:-14200}"
OUT="$(mktemp -d)"
FAILED=0
HOLDER=""
INIT=""

fail() { echo "FAIL: $*"; FAILED=1; }
pass() { echo "PASS: $*"; }
listening() { lsof -nP -iTCP:"$1" -sTCP:LISTEN >/dev/null 2>&1; }

cleanup() {
  [ -n "$HOLDER" ] && kill "$HOLDER" 2>/dev/null
  [ -n "$INIT" ] && kill -KILL "$INIT" 2>/dev/null
  rm -rf "$OUT"
}
trap cleanup EXIT

# --- AC1: a port already in use -> non-zero exit and a message naming the port ---
for which in BACKEND FRONTEND; do
  port_var="${which}_PORT"; port="${!port_var}"
  python3 -c "import socket,time; s=socket.socket(); s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1); s.bind(('127.0.0.1', $port)); s.listen(); time.sleep(60)" &
  HOLDER=$!
  sleep 0.5
  "$ROOT/init.sh" >"$OUT/busy.log" 2>&1
  code=$?
  if [ "$code" -ne 0 ] && grep -q "port $port" "$OUT/busy.log"; then
    pass "$which port $port in use -> exit $code with message naming the port"
  else
    fail "$which port in use: exit=$code, output: $(cat "$OUT/busy.log")"
  fi
  kill "$HOLDER" 2>/dev/null; wait "$HOLDER" 2>/dev/null; HOLDER=""
done

# --- AC3: signal terminates the whole tree, both ports freed within 5 s ---
for sig in INT TERM; do
  "$ROOT/init.sh" >"$OUT/run-$sig.log" 2>&1 &
  INIT=$!
  ready=0
  for _ in $(seq 1 240); do
    if grep -q "Environment ready" "$OUT/run-$sig.log"; then ready=1; break; fi
    kill -0 "$INIT" 2>/dev/null || break
    sleep 0.5
  done
  if [ "$ready" -ne 1 ]; then fail "SIG$sig: stack never became ready: $(tail -20 "$OUT/run-$sig.log")"; INIT=""; continue; fi
  listening "$BACKEND_PORT" && listening "$FRONTEND_PORT" || fail "SIG$sig: ports not bound while running"
  kill -0 "$INIT" 2>/dev/null && pass "SIG$sig: init.sh stays in the foreground" || fail "SIG$sig: init.sh exited on its own"
  kill -"$sig" "$INIT"
  freed=0
  for _ in $(seq 1 50); do
    if ! listening "$BACKEND_PORT" && ! listening "$FRONTEND_PORT" && ! kill -0 "$INIT" 2>/dev/null; then freed=1; break; fi
    sleep 0.1
  done
  if [ "$freed" -eq 1 ]; then pass "SIG$sig: init.sh and both ports freed within 5 s"; else fail "SIG$sig: ports or init.sh still alive after 5 s"; fi
  wait "$INIT" 2>/dev/null; INIT=""
done

exit "$FAILED"
