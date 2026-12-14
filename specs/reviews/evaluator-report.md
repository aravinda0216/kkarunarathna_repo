# Evaluator Report: Group G (evaluation 010)

Date: 2026-12-14T14:35:30Z
VERDICT: FAIL (1 of 28 checks failed: D-G01 design, craft 6 < 7)

Contract: sprint-contracts/group-G.json (status final). Mode: full. verification.mode: local.
Code under test: HEAD ac7ccc9 (includes fix 104b422).

## Infrastructure

- [PASS] Health check: backend :8000/health 200 and frontend :4200 200 on the first attempt.
- [PASS] Backend precondition: uvicorn (pid 81278) started 14:31:51Z, after HEAD was committed at 14:31:45Z. Env SEED_DEMO_DATA=false; stdout and stderr go to .claude/state/process-backend.log. Before the probes it had served only /health, so the contract's run order on a fresh backend was honoured.

## API Checks (live, in contract order)

- [PASS] API-G01 (E5-S5): "API-G01 PASS APP-000001 AUTO_APPROVED APP-000002 19 POST access lines scanned"
- [PASS] API-G02 (E6-S2): "API-G02 PASS APP-000003 APP-000005 APP-000004"
- [PASS] API-G04 (E10-S3): "API-G04 PASS APP-000006 4 admin operations"
- [PASS] S-G01 schema validation: "OK S-G01 38 live bodies valid; 18 group G operations in /openapi.json"
- [PASS] API-G03 (E8-S4): "API-G03 PASS 2027-12-19 0 loans processed"
- [PASS] Backend log after the probes: 306 lines, no 5xx, no ERROR or traceback, no PAN- or Aadhaar-shaped value.

## Playwright Checks

- [PASS] P-G01 (E4-S2, e2e/tests/stories/E4-S2.spec.ts): 5 passed at 1280 (F079-F083, including keyboard-only and axe). 5 skipped by design: the spec skips viewports narrower than 1280, as P-G01 specifies.
  - Advisory: the spec mixes CSS locators (`mat-expansion-panel`, `.code`, `mat-chip-row .doc-label`) with role and label locators. This is not a contract failure.
- [PASS] T-G11 regression (E1-S5, E2-S5): 52 passed.

## Design Checks

- [FAIL] D-G01 (design critic, /policy collapsed, expanded and error state at 360 and 1280): DQ 7, Originality 8, Craft 6, Functionality 8. That is 7.33 weighted with manifest weights and 7.46 with calibration-profile weights, but the contract requires every criterion to be >= 7.
  - Craft: at 1280 the form grid is uneven. Measured field heights: plain fields 56px, years/months fields 92px, the % p.a. field 76px. The "% p.a." suffix also wraps onto two lines. The cause is the matTextSuffix `.affix` in product-panel.component.html:44. At 360 the heights are consistent.
  - Design quality: success states (No errors pills, publish-bar icon and rule, approve band) render #343dff. The source is `--tl-success: var(--mat-sys-tertiary)` with the tertiary set to mat.$blue-palette (frontend/src/theme/_truelend-theme.scss:67/37). Mockup E4-S2.html:28 specifies success #1d6a39 / #dff1e5.
  - Minor: the header status pill touches the expand chevron.
  - Scored by the evaluator following .claude/agents/design-critic.md, because no sub-agent tool was available in this session. Screenshots: specs/reviews/design/group-G/.
- [PASS] D-G02: no hex colour literals in policy-editor.

## Architecture Checks

- [PASS] files_must_exist: 21 of 21 present (E4-S2.spec.ts now exists).
- [PASS] A-G01 through A-G08. A-G06 now passes: test_auth.py is under 300 lines.

## Test Checks

- [PASS] T-G01: 18 passed
- [PASS] T-G02: 57 passed
- [PASS] T-G03: 35 passed
- [PASS] T-G04: 92 passed
- [PASS] T-G05: 25 passed
- [PASS] T-G06: 37 files, 272 tests passed
- [PASS] T-G07: "T-G07 PASS LN-000001"
- [PASS] T-G08: 2019 passed, 100.00% line and branch coverage, no file below 80%
- [PASS] T-G09: ruff check, ruff format --check and mypy all clean
- [PASS] T-G10: 272 passed, All files 99.68 statements / 100 lines, lint clean, tsc clean
- [PASS] T-G12: 3 log/mask/pii tests passed

## Features Updated

- F115-F119, F128-F133, F153-F156, F180-F185, F206-F210 (26): PASS
- F079-F083 (E4-S2, 5): FAIL (design: D-G01 craft 6 < 7)

Totals: 165 / 240 passing. Structured failure: specs/reviews/eval-failures-010.json. Score entry: specs/reviews/eval-scores.json (group G, E4-S2, iteration 1).
