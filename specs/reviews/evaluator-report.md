# Evaluator Report — Group D

- **Contract:** sprint-contracts/group-D.json (final)
- **Branch / HEAD:** feat/truelend-v1 @ 8127f18 (AMD-002), evaluated working tree
- **Mode:** local; backend at http://localhost:8000 (orchestrator-managed); API-D09 used its own :8011 server and released it
- **Evaluated:** 2026-12-12T23:38:58Z
- **Verdict:** PASS (33/33 features)

## Gate 4: architecture and schema

| Check | Result |
|---|---|
| files_must_exist (77) | 77/77 present |
| A-D01..A-D16 | all exit 0 |
| S-D01 (18 tables ORM/spec/DB parity, drift 0) | exit 0 |
| S-D02 (6 append-only models, mixin + triggers) | exit 0 |
| S-D03 (10 view models vs api-contracts) | exit 0 |

## Gate 5: API and test checks

| Check | Result |
|---|---|
| API-D01..API-D08 | all exit 0 (OK lines printed) |
| API-D09 (own server :8011, SIGTERM exit 0, 52 strict-JSON lines, no PII) | exit 0 |
| T-D01..T-D30, T-D32..T-D42 | all exit 0 |
| T-D31 | contract command exit 1 at line 123 (`COUNT(*) == 10`); **PASS under orchestrator ruling** (see below) |

Highlights: T-D37 463 passed (pre-existing suite); T-D38 701 passed, coverage 100.00%, every file >= 80%; T-D39 uv lock clean; T-D34 engine disposed exactly at lifespan exit.

### T-D31 contract discrepancy

The probe inserts exactly 9 `instalment_payments` rows: 7 `pay()` calls on the main loan (instalments 1, 2, 3, 3, 4, 5, 6) and 2 on the other loan (instalments 1, 2). The DB is a fresh in-memory SQLite per process. The final assertion `== 10` is an arithmetic slip in the contract. In a temp copy with only that literal changed to 9, the probe printed `OK F151: unpaid_instalments(loan_id) -> [2, 4, 6] ...` and every other assertion passed: unpaid set [2, 4, 6], other loan [3, 4, 5, 6], due-date order, schedule rows untouched. The contract should be amended to 9.

## Independent probes

1. **Regex statement guard (database.py `_MUTATION`): ADVISORY, not a defect.**
   - Blocked on empty tables: plain, lowercase, mixed case with newlines/tabs, `UPDATE OR IGNORE`, quoted `"t"`/`` `t` ``/`[t]`, and `DELETE FROM`.
   - Bypassed on empty tables (rowcount 0, no-op): leading `--` or `/* */` comment, `UPDATE/**/audit_log`, `WITH ... UPDATE|DELETE`, `main.audit_log`, `"main"."audit_log"`, and `REPLACE INTO`.
   - With rows present, the triggers block every one of those bypasses (`IntegrityError append-only`), and the row is unchanged.
   - No false positives:
     - AuditService INSERT with a summary and changes containing "UPDATE audit_log SET ... delete from decisions" succeeded.
     - SELECTs are allowed, including string literals containing UPDATE.
     - UPDATE on business_date and users is allowed.
     - `PolicyVersionRepository.supersede_active_and_add` works (v1 ACTIVE->SUPERSEDED, v2 ACTIVE).
   - Suggested hardening: strip leading comments and match `WITH` prefixes and optional `schema.` qualifiers.
2. **Rule 1 on the live server: PASS.**
   - Test inputs: PAN/Aadhaar (all separators and lowercase) in query strings, path segments, custom headers, User-Agent, JSON bodies, malformed JSON bodies, and X-Correlation-ID.
   - No response body or header echoed PII. The only exception is a caller-supplied correlation ID, which is echoed by design.
   - .claude/state/process-backend.log (54 lines): every line is strict JSON apart from 2 uvicorn banners.
   - 0 raw PAN/Aadhaar matches. Access log paths are route templates or `<unmatched>`, with no query strings. A PAN-shaped correlation ID is logged masked (`XXXXX1234X`).
3. **Correlation ID: PASS.**
   - Valid IDs are echoed (1..128 of `[A-Za-z0-9-_.]`, per middleware; the story requires echo).
   - A UUID4 is generated when the header is missing.
   - Invalid values (300 chars, braces) are replaced with a new UUID4.
   - The header is present on 200/404/405. 422 and 500 are covered by API-D09.
   - Advisory: log masking also masks digit-heavy correlation IDs (for example `11111111-2222-4333-...` is logged as `XXXX XXXX 2222-...`). Roughly 1% of random UUID4s would not match between header and log. This errs toward safety, so it is not a leak.
4. **ORM append-only: PASS.** On AuditLogEntry, attribute update + flush raises AppendOnlyViolationError, and `session.delete` + flush does too. Advisory: Core `update(Model)` / `delete(Model)` statements are stopped by the guard or trigger as `DatabaseError` instead of AppendOnlyViolationError.
5. **Wall clock: PASS.** A-D07 and T-D19 pass, and a wider grep found no other wall-clock reads. middleware uses `time.perf_counter` (monotonic, for duration only). The logging formatter uses `record.created`.
6. **Engine dispose: PASS.** T-D34 confirms dispose at lifespan exit only, and that PRAGMAs are re-applied after reconnect. app.py calls `database.engine.dispose()` in the lifespan `finally`.

## Features

All PASS: F016 F017 F018 F019 F020 F021 F022 F030 F031 F032 F033 F034 F035 F036 F037 F038 F039 F040 F041 F042 F043 F059 F060 F061 F062 F093 F094 F095 F096 F149 F150 F151 F152.
