# Iteration Log

Tracking all autonomous build iterations.
<!-- Append-only. Do not edit or delete entries. -->

<!-- ENTRY FORMAT — Append one block per group iteration:

## Group {ID} — {Group Name}
- **Date:** {ISO 8601}
- **Status:** PASS | FAIL (attempt {N} of 3) | BLOCKED
- **Stories:** [{story IDs}]
- **Mode:** full | lean | solo | turbo
- **Summary:** {1-2 sentence description of what happened}
- **Checks:** {N} API, {N} Playwright, {N} design passed
- **Coverage:** {N}% (baseline: {N}%)
- **Learned Rules Applied:** [{rule numbers}]

### Micro-DAG (if agent team was used)
- Phase 1 (Independent): [{teammate IDs}]
- Phase 2 (Depends on Phase 1): [{teammate IDs}]
- Phase 3 (Integrators): [{teammate IDs}] (shared files: [{paths}])

-->

## Group A — micro-DAG

Stories: E1-S1 (backend types + toolchain), E1-S5 (Angular shell, frontend + e2e).
Shared-file analysis: E1-S1 owns backend/ and .gitlab-ci.yml; E1-S5 owns frontend/ and e2e/. No file appears in both stories and neither story consumes the other's output (no Produces/Consumes edges).
  Phase 1: E1-S1 (produces: enums, Money, errors, state machine, Page, ports) || E1-S5 (produces: TS models and API clients generated from api-contracts.schema.json)
  Phase 2: none
  Phase 3: none (no shared files, no integrator needed)
Execution note: the sub-agent spawn tool was unavailable in this run, so the generator lead implemented both stories sequentially with the same TDD and ownership discipline.

## Group A — Foundation (types + Angular shell)
- **Date:** 2026-12-12T15:10:23Z
- **Status:** PASS
- **Stories:** [E1-S1, E1-S5]
- **Mode:** full
- **Summary:** Backend domain types/enums/Money/error model/state machine and Angular 21 shell (Material theme, pipes, interceptors, 10 API clients, models, shared components). Gate 6 failed on iteration 1 (4.23) and passed on iteration 2 (7.15) after contrast/focus/theme fixes.
- **Checks:** 0 API, 14 Playwright, 3 design passed; 16 test checks, 97 files, 8 layering, 3 schema checks passed
- **Coverage:** backend 100%, frontend 99.35% lines (baseline: 0%)
- **Learned Rules Applied:** []
- **Notes:** Contract T-A04 says 25/144 transition pairs; explicit list (data-models §1.2) is 23/146 — implementation follows the list. Design threshold: contract D-A02 says 7, calibration-profile says 6; final score 7.15 clears both.

## Group B — micro-DAG

Stories: E1-S2 (config), E3-S1 (policy types), E7-S1 (EMI calculator + loan figures).
Shared-file analysis: component-map ownership is disjoint per story. The only shared files are backend/pyproject.toml and backend/uv.lock (hypothesis added once, as a dev-group dependency, by the lead as integrator). No story consumes another story's output.
  Phase 1: E1-S2 (produces: Settings, correlation_id_var, masking, configure_logging) || E3-S1 (produces: PolicyDocument, validate_policy, REQUIRED_REASON_CODES) || E7-S1 (produces: emi, build_schedule, ScheduleLine, loan_figures)
  Phase 2: none
  Phase 3: lead integrates pyproject.toml/uv.lock (hypothesis dev-only)
Execution note: Settings is a plain Pydantic model reading os.environ (no pydantic-settings dependency). Sub-agent spawn not used; the lead implemented the three stories sequentially with TDD.

## Group B — Config, policy schema, EMI calculator
- **Date:** 2026-12-12T18:43:47Z
- **Status:** PASS (after self-heal attempt 2)
- **Stories:** [E1-S2, E3-S1, E7-S1]
- **Mode:** full
- **Summary:** Settings, single-line JSON logging with correlation IDs and default-deny PII redaction; typed policy document with BR-19 validation collecting all errors; Decimal EMI calculator and schedule builder (hypothesis 1000-example invariant, AST float ban). Gate 5 failed twice on F009 PII leaks (types bypassing redaction), fixed on attempt 2. Gate 6 N/A (no UI).
- **Checks:** 0 API, 0 Playwright, 0 design; 22 test checks, 23 files, 5 layering, 6 schema checks passed
- **Coverage:** backend 100% (309 tests), frontend 99.35% (baseline: 100%)
- **Learned Rules Applied:** []
- **New dependencies:** hypothesis (dev) + sortedcontainers (transitive)
- **Advisories (non-blocking, revisit):** dict key whose __str__ raises makes log call raise (masking.py str(key).lower()); non-JSON-encodable clean dict key (e.g. Decimal) drops the record; NaN/Infinity rendered as non-RFC JSON; hyphenated Aadhaar and lowercase PAN not redacted (outside AC pattern).

## Group B — Follow-up: PII masking and JSON log safety hardening
- **Date:** 2026-12-12T19:06:10Z
- **Status:** PASS
- **Stories:** [E1-S2]
- **Mode:** full (user-requested follow-up)
- **Summary:** Closed all four Group B logging advisories (Aadhaar separators, case-insensitive PAN, NaN/Infinity strict JSON, unencodable/unprintable keys) plus an int-subclass repr leak found by probe. TDD regression tests through the real configure_logging() handler with strict JSON parsing.
- **Checks:** all 22 group-B test checks re-run and passing; 3 PII probes (74 lines) clean
- **Coverage:** backend 100% (333 tests) (baseline: 100%)
- **Learned Rules Applied:** []
