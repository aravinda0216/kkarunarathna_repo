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

## Group C — micro-DAG

Stories: E1-S3 (repository/migrations/bootstrap), E5-S3 (rules engine + types/underwriting.py).
Shared-file analysis: component-map ownership is disjoint; the only shared files are backend/pyproject.toml and backend/uv.lock, integrated once by E1-S3 (sqlalchemy>=2.0 and alembic as runtime deps; mako/markupsafe transitive). No Produces/Consumes between the stories.
  Phase 1: E1-S3 (produces: database.engine/SessionLocal/get_session/init_database, Base, MoneyColumn, IdSequenceRepository, bootstrap.startup, s10_migrations.run) || E5-S3 (produces: check_income, hard_rules, decide, checklist, DecisionResult)
  Phase 2: none
  Phase 3: E1-S3 integrates pyproject.toml/uv.lock
Execution note: sub-agent spawning unavailable; the lead implemented both stories sequentially with TDD (E5-S3 first, then E1-S3).
New dependencies: sqlalchemy 2.1.10 (runtime), alembic 1.20.1 (runtime), mako 1.4.3 + markupsafe 3.0.4 (transitive).

## Group C — Migrations at startup + rules engine
- **Date:** 2026-12-12T20:18:47Z
- **Status:** PASS (after self-heal attempt 1)
- **Stories:** [E1-S3, E5-S3]
- **Mode:** full
- **Summary:** Append-only Alembic migrations 0001-0004 (19 tables, 23 indexes, append-only triggers, one-active policy index, enum CHECKs, sha256 manifest) on the shared StaticPool in-memory engine via bootstrap.startup(); rules engine (income check, hard rules, decision bands, checklists) matching all 20 seed rows (7/6/7). Gate 5 failed on REPLACE bypass of append-only triggers, fixed with recursive_triggers pragma. Gate 6 N/A (no UI).
- **Checks:** 0 API, 0 Playwright, 0 design; 22 test, 14 layering, 3 schema, 31 files passed
- **Coverage:** backend 100% line+branch (444 tests) (baseline: 100%)
- **Learned Rules Applied:** [1]
- **New dependencies:** sqlalchemy>=2.0 (2.1.10), alembic (1.20.1); transitive mako, markupsafe
- **Advisories:** test-only ResourceWarnings (4 tests create engines without dispose()); group D FastAPI shutdown should call engine.dispose(); recursive_triggers applied only on connect (re-apply on checkout or ban PRAGMA in src/); startup does not verify the migration manifest (matches system-design 7.3).

## Group D — micro-DAG
Stories: E1-S4, E2-S1, E2-S2, E2-S3, E3-S2, E5-S1, E7-S2
  Phase 1a: E2-S3 (clock; produces ClockService/BusinessDateView) || E1-S4 (API shell; produces create_app, error envelope, correlation id)
  Phase 1b: E2-S1 (identity; consumes clock for timestamps; produces Actor, UserRepository, SessionTokenRepository)
  Phase 2: E2-S2 (audit; consumes clock+identity) || E3-S2 (policy versions; consumes clock) || E5-S1 (applications; consumes enums/state machine) || E7-S2 (loans; consumes emi_calculator ScheduleLine)
  Phase 3: integration - startup steps s20/s30/s40, migrations manifest (policy/README.md), pyproject.toml/uv.lock
Execution note: sub-agent spawning unavailable; the lead implemented all seven stories sequentially with TDD.
New dependencies: fastapi 0.168.0 and uvicorn 0.56.0 (runtime); httpx 0.29.0 (dev); transitive starlette 1.10.0, h11, anyio, etc.
Amendments: AMD-002 (E7-S2 AC3 wording aligned to the component-wise settled rule).

## Group D — FastAPI shell + identity, audit, clock, policy, application and loan persistence
- **Date:** 2026-12-12T23:39:54Z
- **Status:** PASS (first evaluation)
- **Stories:** [E1-S4, E2-S1, E2-S2, E2-S3, E3-S2, E5-S1, E7-S2]
- **Mode:** full
- **Summary:** FastAPI app (lifespan startup/dispose, /health, error envelope via exception handlers incl. 404/405/422/500, X-Correlation-ID middleware, uvicorn loggers routed through redacting JSON handler); clock service (sole wall-clock reader); seeded users/profiles/session tokens; append-only audit log; append-only policy versions seeded v1; application/decision/document/score repositories and application state service; loan/schedule/disbursement/repayment repositories with component-wise unpaid_instalments. AppendOnlyMixin at ORM layer plus a statement-level guard. AMD-002 ratified (component-wise settlement) and committed as 8127f18. Gate 6 N/A (no UI).
- **Checks:** 9 API, 0 Playwright, 0 design; 42 test, 16 layering, 3 schema, 77 files passed
- **Coverage:** backend 100% line+branch (701 tests) (baseline: 100%)
- **Learned Rules Applied:** [1]
- **New dependencies:** fastapi 0.168.0, uvicorn 0.56.0 (runtime); httpx 0.29.0 (dev); transitive starlette 1.10.0, h11, anyio
- **Contract discrepancy:** T-D31 asserts 10 instalment_payments rows but the probe inserts 9; orchestrator ruled 9 (second contract arithmetic slip after T-A04).
- **Advisories:** regex statement guard bypassable on EMPTY tables by leading comments, WITH-prefixed DML, schema-qualified names, REPLACE INTO (triggers block all once rows exist); correlation IDs with 12-digit runs are masked in logs (~1% of UUIDs won't match header vs log); Core update()/delete() on append-only models raise DatabaseError not AppendOnlyViolationError.
- **Open spec questions (escalated to user):** payment_status (UNPAID/PARTIALLY_PAID/PAID) has no derivation rule — must be pinned before E7-S4/E9-S3; root features.json and specs/features.json have diverged (root is the tracker; specs copy looks stale).

## Group E — micro-DAG
Stories: E2-S4, E3-S3, E5-S2, E8-S1, E8-S2, E10-S2
  Phase 1 (parallel in the contract; sequential here): E2-S4 (error-envelope prelude ForbiddenError.required_roles / ValidationError.errors committed first; then session_token_repository.revoke, identity_service, dependencies.current_actor/require_roles, auth + business_date routers) || E5-S2 (BureauFlags/ScoreResult, bureau_stub, scoring_bands, scoring_service) || E8-S1 (operations_views contracts first; then loan_query_service, delinquency_service; sole editor of tests/factories/loans.py) || E8-S2 (rail stub, disbursement_service; uses no loans-factory edits)
  Phase 2: E3-S3 (policy_service, consumes ValidationError.errors) || E10-S2 (portfolio_service, consumes operations_views and loan_figures; additive audit date filters + AuditLogCounter)
  Phase 3: integration - app.py mounts router routes flat (FastAPI 0.168 include_router hides paths from app.routes, which S-E04 inspects), full suite, coverage ratchet, mutation probes, live checks
Execution note: sub-agent spawning unavailable; the lead implemented all six stories sequentially with TDD.
New dependencies: none (runtime deps stay pydantic, sqlalchemy, alembic, fastapi, uvicorn).
Amendments: AMD-003 proposed (data-models 5.2 heading punctuation; T-E19..T-E22 cannot parse the document as committed).

## Group E — Auth, policy service, bureau/score stubs, DPD/EOD, disbursement, portfolio
- **Date:** 2026-12-13T15:06:58Z
- **Status:** PASS (after self-heal attempt 1)
- **Stories:** [E2-S4, E3-S3, E5-S2, E8-S1, E8-S2, E10-S2]
- **Mode:** full
- **Summary:** Stub sign-in/me/sign-out with role enforcement (401>403>422, details.required_roles/errors); policy service (active/publish/history); deterministic bureau stub + ScoringService returning ScoreResult; DPD buckets and idempotent EOD job; single full-release disbursement with rail stub; portfolio metrics and audit queries. Independent probe found app.dependency_overrides silently ignored (flat route mounting); fixed by per-app route binding. Gate 6 N/A (no UI).
- **Checks:** 7 API, 0 Playwright, 0 design; 46 test, 28 layering, 4 schema, 104 files passed; mutation kill 100% on all targets
- **Coverage:** backend 100% line+branch (1031 tests) (baseline: 100%)
- **Learned Rules Applied:** [1]; extracted Rules 2 and 3 after this group
- **New dependencies:** none
- **Contract discrepancy:** T-E19..T-E22 split on "**Bureau flag penalties**" but spec has "**Bureau flag penalties:**" — orchestrator ruled corrected-literal runs; generator's AMD-003 (spec edit) rejected and removed.
- **Advisories:** private import fastapi._body_limit (pinned by uv.lock; recommend capping fastapi <0.169 in pyproject); A-E20/A-E22 greps should use --include='*.py'; 405 uses VALIDATION_ERROR code; bearer parsing lenient on whitespace; repeat EOD writes another audit row; EodResult.last_eod_run_at naive; disbursement calls rail before state transition; two concurrent app lifespans collide on shared in-memory DB.
