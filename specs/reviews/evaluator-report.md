# Evaluator Report: Group H (evaluation 011)

Date: 2026-12-20
VERDICT: PASS for all executed checks (design checks D-H01..D-H06 PENDING, run separately by the design critic)

Contract: sprint-contracts/group-H.json, finalised (commit 98a88bc, API-H01 authored). HEAD 98a88bc. Mode: local.
Backend started with SEED_DEMO_DATA=true and restarted before API-H01 and before each Playwright spec; frontend via ng serve on :4200.

## API
- [PASS] API-H01 (E7-S4, EP-24..27): approve 200 and 403/401/404/409 with no state change on refusal, one loan per application, cross-applicant 404 on detail and schedule, 403 UNDERWRITER/POLICY_MANAGER, own-only applicant list, filters, 2-dp money strings, sum(principal) == approved_amount, schedule unchanged by disbursement, AMD-003 UNPAID/PARTIALLY_PAID/PAID and overdue (due today not overdue, due yesterday overdue) recomputed independently for every instalment of 8 loans, 58 live bodies valid against api-contracts.schema.json. Ran 3 times on fresh backends, all exit 0.

## Tests
- [PASS] T-H01: 53 passed
- [PASS] T-H02: 25 passed
- [PASS] T-H03: 2128 passed, coverage 100%, ruff clean, mypy clean (130 files)
- [PASS] T-H04: 419 frontend tests (60 files), lint clean, tsc clean

## Playwright
- [PASS] P-H01 E4-S4: 5 passed, 5 skipped by design
- [PASS] P-H02 E6-S3: 10 passed
- [PASS] P-H03 E6-S4: 10 passed
- [PASS] P-H04 E9-S1: 4 passed, 4 skipped by design
- [PASS] P-H05 E10-S4: 6 passed, 6 skipped by design
- [PASS] P-H06 E10-S5: 5 passed, 5 skipped by design

## Design
- [PENDING] D-H01..D-H06 (not run by this evaluator, per instruction)

## Architecture (contract has no architecture_checks block; run by the evaluator)
- [PASS] service never imports src.api; routers never import src.repository; no float in loan_service / loans schemas / loans router; no wall-clock reads outside clock_service; no product-code literal comparisons in backend/src.
- [PASS] Backend log: no 5xx, Traceback or ERROR.

## Notes
- features.json and source untouched. Group H features are not marked passing until design checks complete.
