# Evaluator Report: Group J (evaluation 014)

Date: 2026-12-20
VERDICT: PASS (no design layer: UI-only e2e group, no mockups)

Contract: sprint-contracts/group-J.json finalised (commit 4b9687f). HEAD under test: e2f65ce plus the contract commit. Mode: local. Backend with SEED_DEMO_DATA=true restarted before every Playwright run; frontend via ng serve on :4200. features.json not edited (per instruction).

## Review of the work (commit e2f65ce, e2e only, no production change)
- F235 solid on the inline income message and on the receipt policy version (v{before+1}, derived from the active policy). Weak: it only asserts the Decision region is visible, not the decision outcome.
- F236 asserts the Approved chip, the disbursement snackbar, the 'Payment received' status and the Current bucket. ACTIVE is asserted only through the API at the end, not on the UI after disbursement. The allocation breakdown is not asserted, only the 'Payment received' status.
- F237 is strong: the override is made through the UI, then the DECISION_OVERRIDDEN audit row (reason code, actor) and the Overridden row in the underwriter queue are asserted.
- F238 asserts the portfolio NPA count equals before + the NPA moves reported by the EOD response, and the new loan is among them. This is not the literal "+1" in the feature, because seeded loans may also cross 90 DPD. The deviation is documented in the contract. It is not tautological because the count is read from the UI table.
- F239: scanScreen runs axe (wcag2a/aa/21a/21aa, serious/critical) and a horizontal-overflow check on about 15 screens. Applicant contexts are at 360px and staff contexts at 1280px, set in openAs.
- Config: the journeys project uses testMatch, and the two screen projects use testIgnore for it. npm test names only the screen projects, so nothing displaces the screen specs. Verified by the per-group runs below.

## Tests
- [PASS] T-J01 backend: pytest rc=0, coverage 100%, ruff clean, mypy clean (130 files)
- [PASS] T-J02 frontend: ng test, lint and tsc all rc=0

## Playwright
- [PASS] P-J02 e2e tsc --noEmit clean
- [PASS] P-J01 journeys, run 1 (fresh backend): 4 passed
- [PASS] P-J01 journeys, run 2 (fresh backend): 4 passed
- [PASS] P-J03 regression A (E1-S5): 14 passed
- [PASS] regression F (E2-S5): 38 passed
- [PASS] regression G (E4-S2): 5 passed, 5 skipped by design
- [PASS] regression I (E4-S3, E7-S5, E9-S2, E9-S3): 28 passed, 18 skipped by design
- [PASS, with note] regression H (E4-S4, E6-S3, E6-S4, E9-S1, E10-S4, E10-S5): with --workers=1, 40 passed and 20 skipped. At the default 6 workers, 1 test failed (E10-S4 F213, row count 33 vs 31) and 1 did not run, in the first run. A repeat at 6 workers got 37 passed, 1 did not run, rc=1. This is the cross-spec shared-state flake the generator already noted (the specs create applications and policies concurrently). It is not caused by group J: the config change only adds a project and a testIgnore, and the failure is in group H specs that pass serially.

## Notes
- The journeys change global state (policy version, business date). Run them last, on a fresh backend.
- Recommendation: run the screen specs with --workers=1, or per spec, in the evaluator and CI to avoid the flake. Follow-up debt: make E10-S4/E4-S3-style specs tolerant of concurrent data.
- Ports 8000 and 4200 confirmed free. I stopped only the processes I started.
