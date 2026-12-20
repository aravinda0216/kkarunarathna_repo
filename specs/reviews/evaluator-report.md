# Evaluator Report: Group I (evaluation 012)

Date: 2026-12-20
VERDICT: PASS for all executed checks (design checks D-I01..04 PENDING, run separately by the design critic)

Contract: sprint-contracts/group-I.json finalised (commit 0e75fa2; added T-I04..T-I06, removed the xfail debt note). HEAD at evaluation: be58601 plus the contract commit. Mode: local. Backend with SEED_DEMO_DATA=true restarted before each Playwright spec; frontend via ng serve on :4200.

## Tests
- [PASS] T-I01: backend 2235 passed (0 xfail), coverage 100%, ruff clean, mypy clean (130 files)
- [PASS] T-I02: frontend 577 passed, lint clean, tsc clean
- [PASS] T-I03: scripts/ci/test_init_sh.sh all PASS on spare ports 18000/14200 (port-in-use messages, SIGINT/SIGTERM shutdown)
- [PASS] T-I04: architecture + security + performance + integration: 155 passed, zero xfail/xpass. Layering, float-money, schema parity, PII logs, append-only, p95 all pass on the real tree. NFR-13 test_real_tree_has_no_oversized_file_or_function PASSED (no longer xfail).
- [PASS] T-I05: scripts/ci/quality_gate.py run against the real tree with fresh backend coverage.xml and frontend coverage-summary.json (written to the scratchpad): "quality gate passed", exit 0
- [PASS] T-I06: ./init.sh on default ports 8000/4200: backend /health 200, frontend 200; second ./init.sh refused with "port 8000 is already in use" and non-zero exit; SIGTERM freed both ports

## Playwright (P-I01, run per spec on a fresh backend)
- [PASS] E4-S3: 4 passed, 4 skipped by design
- [PASS] E7-S5: 9 passed, 9 skipped by design
- [PASS] E9-S2: 5 passed, 5 skipped by design
- [PASS] E9-S3: 10 passed
Total 28 passed, 18 skipped.

## Design
- [PENDING] D-I01..04

## Architecture
- [PASS] covered by T-I04 (layering, float-money, schema parity, append-only, PII)

No failures; no eval-failures file written. features.json not modified. Processes started by the evaluator were stopped; ports 8000/4200 confirmed free.
