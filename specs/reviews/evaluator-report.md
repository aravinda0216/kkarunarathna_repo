# Evaluator Report: Group G

Date: 2026-12-14T13:38:40Z
VERDICT: FAIL

Contract: sprint-contracts/group-G.json (status final). Mode: full. verification.mode: local.

## Infrastructure

- [FAIL] Health check: localhost:8000/health and localhost:4200 both refused connections after 5 retries (curl exit 7). No uvicorn or ng serve process was running and nothing was listening on either port. As the evaluator rules require, the evaluator did not start the app.

## API Checks

- [NOT RUN] API-G01 (E5-S5): app not reachable
- [NOT RUN] API-G02 (E6-S2): app not reachable
- [NOT RUN] API-G03 (E8-S4): app not reachable
- [NOT RUN] API-G04 (E10-S3): app not reachable
- [NOT RUN] S-G01 live schema validation: app not reachable

## Playwright Checks

- [FAIL] P-G01 (E4-S2): spec file e2e/tests/stories/E4-S2.spec.ts does not exist. This check cannot pass even with the app running.
- [NOT RUN] T-G11 regression (E1-S5, E2-S5 e2e): app not reachable

## Design Checks

- [NOT RUN] D-G01 design critic: frontend not reachable
- [PASS] D-G02: no hex colour literals in policy-editor

## Architecture Checks

- [FAIL] files_must_exist: 20 of 21 files are present. Missing: e2e/tests/stories/E4-S2.spec.ts
- [PASS] A-G01, A-G02, A-G03, A-G04, A-G05, A-G07, A-G08
- [FAIL] A-G06: backend/tests/api/test_auth.py is 435 lines (limit <300). The file was 415 lines at a492b60, and 0fb765d added 20 lines, so it is in the group G diff set.

## Test Checks (run offline)

- [PASS] T-G01 test_applications.py: 18 passed
- [PASS] T-G02 documents/underwriting: 57 passed
- [PASS] T-G03 loan_service + ac07: 35 passed
- [PASS] T-G04 disbursements/repayments/business-date/eod/ac08: 92 passed
- [PASS] T-G05 admin + ac10: 25 passed
- [PASS] T-G06 frontend specs for validators, panel and store: 272 passed, 37 files
- [PASS] T-G07 in-process approve, disburse, repay, EOD and portfolio: "T-G07 PASS LN-000001"
- [PASS] T-G08 backend suite: 2019 passed, 100% line and branch coverage, no file below 80%
- [PASS] T-G09 ruff check, ruff format --check, mypy src/
- [FAIL] T-G10 frontend gate: tests and coverage pass (99.68 statements, 100 lines) and tsc is clean, but npm run lint reports 1 error: frontend/src/app/features/policy-editor/policy-validators.ts:153:5 '_form' is defined but never used (@typescript-eslint/no-unused-vars)
- [PASS] T-G12 log/mask/pii selection: 3 passed

## Features Updated

- F079-F083 (E4-S2): FAIL (infrastructure; also E4-S2.spec.ts missing, T-G10 lint, A-G06)
- F115-F119, F128-F133, F153-F156, F180-F185, F206-F210: FAIL (infrastructure: live checks not run; also A-G06)

Structured failures: specs/reviews/eval-failures-009.json
