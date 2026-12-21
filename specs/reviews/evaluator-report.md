# Evaluator Report: Group H at 96f708d (HEAD of main)

Date: 2026-12-20. Mode: local. VERDICT: **PASS** (38 of 38 features set passes=true).

## API checks
- [PASS] API-H01 (EP-24..27 live probe, fresh backend SEED_DEMO_DATA=true): 58 live bodies valid against components.schemas, 8 loan schedules checked, AMD-003 payment_status/overdue derived independently. Loan LN-000008.

## Test checks
- [PASS] T-H01: 54 passed.
- [PASS] T-H02: 27 passed in tests/integration (contract text says 25, see INFO).
- [PASS] T-H03: 2287 passed, coverage 100%, ruff and mypy (130 files) clean.
- [PASS] T-H04: frontend 613 tests / 81 files pass, lint clean, tsc clean.

## Playwright checks (backend restarted with seed=true before each spec, --workers=1)
- [PASS] P-H01 E4-S4: 5 passed, 5 skipped by design (staff at 360 px).
- [PASS] P-H02 E6-S3: 10 passed.
- [PASS] P-H03 E6-S4: 10 passed.
- [PASS] P-H04 E9-S1: 4 passed, 4 skipped by design.
- [PASS] P-H05 E10-S4: 6 passed, 6 skipped by design.
- [PASS] P-H06 E10-S5: 5 passed, 5 skipped by design.

## Design checks
- [PASS, carried over] D-H01..D-H06: existing design-critic scores in specs/reviews/eval-scores.json (>= 7). Not re-run this pass.

## Architecture checks
- Contract has no architecture_checks. N/A.

## Findings
- BLOCK: none.
- WARN: none.
- INFO: T-H02 expects "25 tests" but 27 exist (stale count, not a defect). Design checks not re-scored. Untracked specs/reviews/security-review.md pre-existed.

Cleanup: only my backend (:8000) and ng serve (:4200) were stopped; ports free. No eval-failures file. Source untouched; features.json updated for group H only.

---

# Evaluator Report: Group G re-evaluation at 1340f5f (supersedes the G rows below)

Date: 2026-12-20. Mode: local. Verdict for group G: **PASS** (all non-design checks, D-G01 via existing critic evidence).

Order on one backend (SEED_DEMO_DATA=false, log to .claude/state/process-backend.log): API-G01, API-G02, API-G04, S-G01, API-G03 all PASS. Backend gates T-G01..T-G05, T-G07, T-G09, T-G12 PASS; T-G08 2287 passed, 100% line+branch, no file < 80%. Frontend T-G06 PASS (613 tests), T-G10 PASS (statements 99.72, lines 99.87 vs 99.40; lint and tsc clean). T-G11 PASS (52 passed). A-G01..A-G08 PASS. D-G02 PASS. D-G01 PASS (critic 8/8/8/8).
P-G01 (E4-S2): 3 of 3 runs PASS (5 passed, 5 skipped by design), backend restarted with seed=true before each, --workers=1. The earlier flake did not recur.

## Amended checks (cf821b6): are they still meaningful?
- A-G07: yes. Still asserts the files are byte-identical a492b60..761134c, and caps later HEAD changes to exactly dependencies.py, app.py and tests/conftest.py (observed: only those three, matching 95db7a9/1fcb429); any other touched protected file would fail it. Not weakened to always pass.
- A-G06: partially. Still evaluates 91 group G files and fails on any >= 300 lines at 761134c, so it protects group G's own work. But it no longer sees later growth: at HEAD policy-editor.page.spec.ts is 320 lines and policy-editor.store.spec.ts 393 (grown by E4-S4 and group I), which breach the CLAUDE.md "files < 300" rule. The project quality gate and T-I04 exclude spec files, so this is a known, accepted gap rather than a group G defect. Recommend splitting those two specs.

Ports 8000 and 4200 free; only processes I started were stopped. No eval-failures file written (no failures). features.json and source untouched.

---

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

---

# Evaluator Report: Group H (re-evaluation 3, HEAD 1340f5f)

VERDICT: PASS. Design layer from existing critic evidence (all >= 7, no UI change besides repayment-form).

- [PASS] API-H01 run twice, backend restarted fresh with SEED_DEMO_DATA=true each time: 58 live bodies schema-valid, 8 loan schedules checked. AMD-003 payment_status (UNPAID, PARTIALLY_PAID, PAID) and overdue hold for every instalment against the business date, with the EOD outstanding_interest refresh and CLOSED schedule change in place.
- [PASS] T-H01 54 passed. T-H02 27 passed (contract text says 25, stale count). T-H03 2287 passed, 100% coverage, ruff clean, mypy clean (130 files). T-H04 613 frontend tests, lint, tsc clean.
- [PASS] P-H01..P-H06 with --workers=1 and a backend restart (seed=true) before each spec: E4-S4 5 passed (5 skipped by design), E6-S3 10, E6-S4 10, E9-S1 4 (4 skipped), E10-S4 6 (6 skipped), E10-S5 5 (5 skipped).
- [PASS] Architecture greps: no upward imports from repository/types/config, no service-to-api imports, no API-to-repository imports except app.py and dependencies.py (database/session wiring), no hard-coded product ifs, no `any` in frontend source.
- [PASS] D-H01..D-H06 from design-critic.md.

Ports 8000 and 4200 confirmed free; only processes I started were stopped. features.json and source not edited. No failures, so no new eval-failures file.
