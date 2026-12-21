# Evaluator Report: Re-evaluation of groups G, H, I at cdcb8c4

Date: 2026-12-20. Mode: local. Order G, H, I; backend restarted before every probe/spec run (seed false for G probes, true for Playwright); Playwright with --workers=1; frontend ng serve and backend stopped afterwards, ports 8000/4200 free. Design checks D-G/H/I use existing critic results; the diff since 4b9687f touches no UI beyond repayment-form revalidation, proxy.conf.json (127.0.0.1) and an e2e fixture, so no design regression is plausible.

## Verdicts
- Group G: FAIL as written (3 stale checks); no product defect found. API-G01..G04, S-G01, T-G01..T-G09, T-G11, T-G12, A-G01..05, A-G08, D-G02, P-G01 PASS. T-G08: 2287 backend tests, 100% coverage, ruff/mypy clean.
- Group H: PASS. API-H01, T-H01..T-H04 (2287 backend, 578 frontend), P-H01..P-H06 PASS.
- Group I: PASS. T-I01..T-I06, P-I01 PASS (28 passed, 18 skipped by design).

## Findings (stale probe vs product)
1. A-G06 (files < 300 lines vs merge-base a492b60): reports policy-editor.page.spec.ts 320 and policy-editor.store.spec.ts 393. Stale: the spec files grew in later groups; scripts/ci/quality_gate.py and T-I04 (real-tree oversize test) pass. Product OK.
2. A-G07 (git diff --quiet a492b60 on dependencies.py, app.py, tests/conftest.py): changed by 95db7a9 (get_settings, require_demo_auth, app.state.settings) and 1fcb429 (autouse seed-off fixture). Stale: intended changes.
3. T-G10 (frontend coverage >= 99.40%): 98.21% statements, 98.5% lines (578 tests pass, lint and tsc clean). Stale threshold: the ratchet was not carried through groups H/I. Not attributable to the three fix commits (frontend diff is repayment-form plus one test) but I did not measure 4b9687f. Still above the 80% floor.
4. P-G01 F083 (staff-1280): failed 1 of 4 runs (chip count 3 not 4 after keyboard ArrowDown+Enter, spec line 215), passed 3 reruns. Flaky race; PASS with note.
5. T-I05 command as written (cd backend, no args) fails on paths; passes with `python3 scripts/ci/quality_gate.py --backend-cov <xml> --frontend-cov frontend/coverage/coverage-summary.json` (the CI form).
6. P-I01 ran the four specs on one backend restart (contract says restart between runs); all passed.
7. Contract G says P-G01 runs against SEED_DEMO_DATA=false; ran with true per the evaluation brief. Passed.
No probe or spec failed because of the intended changes (seed default, expiry, hidden decision comment, CLOSED schedule, loopback bind, 413).

## Proposed contract amendments (not applied)
- A-G06: baseline the diff on the group G final commit, or exclude *.spec.ts as quality_gate.py does.
- A-G07: baseline on the group G final commit, or replace with a test-based guard.
- T-G10: lower to the current floor or reference the ratchet in .claude/state/coverage-baseline.txt; decide whether to restore 99.4% by testing the workbench and shared components.
- T-I05: use the CI form with explicit coverage paths; T-I06 is prose, make it a script.
- P-G01: harden the keyboard autocomplete step (wait for the option panel before Enter).

Structured failures: specs/reviews/eval-failures-012.json. features.json and source not edited.

---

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
