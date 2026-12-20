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

## Group F — micro-DAG
Stories: E2-S5, E3-S4, E4-S1, E5-S4, E6-S1, E8-S3, E10-S1
  No same-group Produces/Consumes edges; component map has no same-group file overlap.
  Phase 1 batch 1 (parallel teammates): E2-S5 (frontend sign-in, guards, role nav) || E5-S4 (intake) || E6-S1 (documents/underwriting) || E8-S3 (repayments; additive Allocation in types/lending.py) || E10-S1 (admin list/override)
  Phase 1 batch 2 (parallel teammates): E3-S4 (catalogue router + service) || E4-S1 (policies router; additive KNOWN_DOCUMENT_TYPES in types/policy_validation.py, sole editor)
  Phase 3: lead integration - full suite, ruff, mypy, frontend test/lint/tsc, coverage ratchet
  Ownership decisions: routers define their own service providers locally (src/api/dependencies.py untouched); no edits to existing tests/factories/*.py or tests/conftest.py — story helpers live in the story's own test files or new tests/factories/<story-area>.py.
Execution note: agent team spawned (one teammate per story); plans pre-approved by lead in spawn prompts.
  Batch-2 note: E3-S4 and E4-S1 spawned at coordinator request while batch 1 was still running (7 concurrent; exceeds the 5-per-phase cap).

## Group F — Sign-in UI + role guards, catalogue, policy editor API, intake, documents/underwriting, repayments, admin
- **Date:** 2026-12-13T23:59:00Z
- **Status:** PARTIAL — 34/35 checks pass; D-F01 (design gate) FAIL → E2-S5 (F050-F053) not passing, escalated to user
- **Stories:** [E2-S5, E3-S4, E4-S1, E5-S4, E6-S1, E8-S3, E10-S1]
- **Mode:** full
- **Summary:** Angular "Sign in as..." screen, auth/role guards, role nav and toolbar; GET /catalogue; policy read/validate/publish/editor-metadata (AMD-001) with Decimal-string wire-format errors; intake service; documents (stub store), verification, re-upload via stored resume_state; repayment allocation and bucket recalculation; admin list + override. Live e2e exposed SIGSEGV from concurrent use of the shared in-memory sqlite connection; first fix (threading.Lock) deadlocked the threadpool (reviewer BLOCK); final fix SerialisedRequestsMiddleware (per-loop asyncio.Lock) with regression tests. E1-S5 e2e updated for the E2-S5 sign-in flow.
- **Checks:** 3 API, 2 Playwright, 2 design (D-F01 FAIL), 17 test, 10 layering, 1 schema, 30 files; evaluator strengthened T-F11/T-F13/T-F14/T-F16/A-F07/API-F01..F03 and added T-F17, P-F02
- **Coverage:** backend 100% line+branch (1382 tests) (baseline: 100%); frontend 99.38% statements / 100% lines (baseline 99.35%)
- **Design gate:** critic iterations 5.7 / 6.67 / 6.17 / 6.50 vs project-manifest threshold 7 (iter 4: DQ 6, O 6, C 7, F 8). calibration-profile.json (threshold 6, different weights) scores iter 4 at 7.08 — the two configs conflict; neither edited; escalated. One unscored fix after iter 4 (D-F05 nav order at <=479px).
- **Learned Rules Applied:** [1, 2, 3]
- **New dependencies:** none
- **Process deviation:** 7 concurrent teammates in batch 2 (coordinator request) exceeded the 5-per-phase cap.
- **Advisories (code-review WARNs, not fixed):** SUBMITTED history row written via repository; resume_state set outside ApplicationStateService; editor-metadata merge in router + N+1; publish returns only wire errors when present; duplicated Document selects; N+1 in list_applications; AdminService has no role check (router-enforced only); test_underwriting_service.py 350 lines; raw pan/aadhaar reachable via model_dump(); venv is Python 3.13 vs manifest 3.12.

## Group F — follow-up (user decisions): code-review WARN fixes + E2-S5 design language
- **Date:** 2026-12-14T01:20:00Z
- **Status:** PASS: all 37 group F features passing; D-F01 met
- **Commits:** 6346a41 (PII SecretStr), 0b7408d (AdminService ADMIN check), c47674f (batched reads, no N+1), 41df5a3 (resume_state/history via ApplicationStateService), 1a2c4e8 (test-file split, moves only), 83a0c38 (E2-S5 design language)
- **A1 PII:** PAN/Aadhaar are SecretStr on SubmitApplicationCommand and ApplicantProfileSeed, with hide_input_in_errors. The test renders every serialisation path and scans the output (learned rule 1). errors(include_input=True) is excluded on purpose: it returns the caller's own input, and nothing in src/ renders it.
- **A2:** shared src/service/authorization.require_role; AdminService checks the role before any lookup or write.
- **A3:** list_applications batches decisions, credit scores and documents. The batch decision read lives in a new read-only SummaryReadRepository because E5-S1 AC2 pins DecisionRepository to add and list_for_application. editor-metadata merge moved to PolicyService.editor_document_types (1 query). Statement-count tests: 1 vs 15 applications, 0 vs 6 versions.
- **A4:** ApplicationStateService owns resume_state (set on entering DOCS_PENDING, cleared on any other move), resume() and record_submitted(). A test pins that no other service writes resume_state or history. I dropped a stricter "must return to resume_state" guard because baseline group D test test_history_accumulates_one_row_per_transition contradicts it (data-models line 57 says "return to resume_state"). That is an open spec question. Split test_underwriting_service, test_admin_service and test_document_service below 300 lines (moves only; tests and asserts preserved).
- **Not split (baseline, pre-group-F, over 300 lines):** test_policy_service (456), test_delinquency_service (432), tests/api/test_auth (415), test_portfolio_service (380), test_disbursement_service (362).
- **B design:** "Ledger" tokens in the theme plus utilities in styles.scss; Roboto 700 added. Critic iteration 5: DQ 7 / O 7 / C 7 / F 8 = 7.17, with every criterion >= 7, so PASS with no margin. Open WARNs: D-F07 tab focus ring clipped by overflow-x; D-F08 empty 1280 brand panel and short headline measure; D-F09 lifecycle wrap at 320; D-F10 role chip wrap at 360; D-F11 Operations hue close to copper accent; D-F06 147px toolbar below 480px.
- **Coverage:** backend 100% line+branch (1450 tests); frontend 99.40% statements (209 tests); e2e 52/52, axe clean
- **Environment:** heavy machine load (load average up to 30) caused one 17-minute stalled e2e run and some 30s axe timeouts. Three clean reruns passed 52/52.
- **Security note (not fixed, per instruction):** init.sh:20 binds the backend to 0.0.0.0, matching the deployment.md dev row.

## Group G — micro-DAG
Stories: E4-S2, E5-S5, E6-S2, E7-S3, E8-S4, E10-S3
  No same-group Produces/Consumes edges; component map has no same-group file overlap. Routers are auto-discovered (app.py untouched). Read models come from src/types/views (Group D); API-only response wrappers live in each story's own src/api/schemas/<area>.py.
  E8-S4 is the sole editor of src/api/routers/business_date.py (additive POST /business-date/advance).
  Phase 1 batch 1 (5 parallel teammates, backend): E5-S5 (applications router) || E6-S2 (documents + underwriting routers) || E7-S3 (loan_service.approve) || E8-S4 (disbursements, repayments, operations routers + business-date advance) || E10-S3 (admin router)
  Phase 1 batch 2 (1 teammate, UI): E4-S2 (policy editor forms) -> design critic (threshold 7 on every criterion)
  Phase 3: lead integration - full suite, ruff, mypy, frontend test/lint/tsc, coverage ratchet; commit + push per batch
  Ownership decisions (carried from group F): routers define service providers locally (src/api/dependencies.py untouched); no edits to existing tests/factories/*.py, tests/conftest.py or tests/api/conftest.py; new helpers go in the story's own test files or new tests/factories/<area>.py.
  Open spec questions touched: DOCS_PENDING resume_state rule (E6-S2 reject-from-DOCS_PENDING and re-upload restore delegate to existing E6-S1 service behaviour, no new guard); payment_status derivation (not needed by any group G AC).
  Resume (session 9): contract reconciled with the interrupted evaluator's probe drafts (prelude/api_g0N/t_g07/s_g01/validator; float-free numbers, fullmatch patterns, redacted safe() bodies, byte-offset log segment), finalised by evaluator (R1-R8; 28 checks + 21 files) and pushed as a6f1874. Batch 1 spawned: E5-S5, E6-S2, E7-S3, E8-S4, E10-S3 (5 teammates). E4-S2 waits for batch 2.

## Group I — micro-DAG
Stories: E4-S3, E7-S5, E9-S2, E9-S3, E11-S2, E11-S3
  No same-group Produces/Consumes edges. Shared surfaces: frontend app routes (each feature owns its *.routes.ts, already wired), e2e fixtures (additive only), .github/workflows/ci.yml (E11-S3 sole editor).
  Phase 1 batch 1 (4 parallel UI teammates, shared dev servers :8000 SEED_DEMO_DATA=true / :4200 started by lead): E4-S3 || E7-S5 || E9-S2 || E9-S3
  Phase 1 batch 2 (2 parallel teammates, dev servers stopped by lead so ports are free): E11-S2 (init.sh, env-overridable ports) || E11-S3 (architecture/PII/perf tests, quality_gate.py, ci.yml)
  Phase 3: lead integration - full suite, ruff, mypy, frontend test/lint/tsc, coverage ratchet; checkpoint commits (no push); sprint contract proposed; no features.json updates.
  Carried nits from group H, fixed only where group I touches the same files: staff pages overflow at 360 px; table caption size.
  Open spec question: DOCS_PENDING resume_state rule remains undecided; no guard added (report if a story needs it).
