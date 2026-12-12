# Evaluator Report: Group A (E1-S1, E1-S5)

- Contract: `sprint-contracts/group-A.json` (status: final)
- Evaluated: 2026-12-12T15:04:57Z
- Mode: local. Frontend at http://localhost:4200 (HTTP 200 on first probe). There is no backend in group A, so there are no api_checks.
- **Overall verdict: PASS** (Gate 4 architecture: PASS, Gate 5 verification: PASS)

Every command below was run exactly as written in the contract, from the repo root. Exit codes were captured. For grep checks, a vacuous pass was ruled out: `jq` is present, and a separate loop counted 97/97 required files.

## Gate 4: Architecture

| Check | Result | Evidence |
|---|---|---|
| files_must_exist (97) | PASS | exit 0; a separate count found 97/97 present |
| A-A01 types layer imports no higher layer | PASS | exit 0, no matches |
| A-A02 src.-prefixed imports | PASS | exit 0 |
| A-A03 no float in backend/src/types | PASS | exit 0 |
| A-A04 string-only frontend money | PASS | exit 0 |
| A-A05 no console.log | PASS | exit 0 |
| A-A06 TS strict | PASS | exit 0 |
| A-A07 no explicit any + eslint rule | PASS | exit 0 |
| A-A08 mypy strict + CI jobs | PASS | exit 0 |
| S-A01 TS models match schema (79 schemas) | PASS | prints `S-A01 OK` |
| S-A02 10 API clients, 32 paths, editor-metadata | PASS | prints `S-A02 OK` |
| S-A03 backend enums match schema (10 enums) | PASS | prints `S-A03 OK` |

## Gate 5: Verification

### test_checks
| Check | Result | Evidence |
|---|---|---|
| T-A01 enums | PASS | 11 passed |
| T-A02 Money rounding/serialisation | PASS | 16 passed |
| T-A03 float rejection (-k float) | PASS | 2 passed, 14 deselected (more than 0 selected) |
| T-A04 state machine | PASS | 173 passed (169 parametrized 13x13 pairs + 4) |
| T-A05 errors | PASS | 7 passed |
| T-A06 coverage src/types | PASS | 210 passed, TOTAL 100% |
| T-A07 uv sync/ruff/format/mypy strict | PASS | "All checks passed!", "15 files already formatted", "Success: no issues found in 9 source files" |
| T-A08 app.component.spec | PASS | 2 tests passed |
| T-A09 tsc --noEmit | PASS | exit 0 |
| T-A10 versions + ng build | PASS | production build complete (initial total 320.27 kB) |
| T-A11 inrMoney pipe | PASS | 10 tests; spec contains all 4 required cases |
| T-A12 maskPan / maskAadhaar | PASS | 6 tests |
| T-A13 bearer token (core/http) | PASS | 3 files, 14 tests; spec uses `APP_INTERCEPTORS` (same array registered in app.config.ts), asserts `Bearer tok-1` and no header without a token |
| T-A14 401 -> /sign-in | PASS | auth.interceptor.spec.ts asserts `navigateByUrl('/sign-in')` |
| T-A15 full suite + coverage | PASS | 22 files / 95 tests passed; lines 99.35% |
| T-A16 eslint | PASS | "All files pass linting." |

### playwright_checks
Ran `cd e2e && npm ci && npx playwright install chromium && npx playwright test tests/stories/E1-S5.spec.ts`: exit 0, **10/10 passed** across the applicant-360px and staff-1280px projects.

| Check | Result | Evidence |
|---|---|---|
| P-A01 axe at 360 px | PASS | spec passed; separate full-ruleset probe: no serious/critical |
| P-A02 axe at 1280 px | PASS | same as P-A01 |
| P-A03 TrueLend toolbar, 1 main | PASS | spec passed; probe: toolbar "TrueLend", 1 main containing router-outlet |
| P-A04 no overflow at 360 px, title unclipped | PASS | probe: scrollWidth 360 == clientWidth 360; title bbox inside the viewport |

Separate probe (my own Playwright script, not the generator's spec): I ran axe-core with **no tag filter** (the generator's fixture limits axe to WCAG 2.x A/AA tags). Both viewports returned only `page-has-heading-one` (moderate, best-practice), which does not block. The `/` page logged no console errors and made no `/api/` requests. Screenshots at 360 and 1280 show the TrueLend toolbar in a neutral blue M3 theme with no clipping.

### design_checks
| Check | Result | Evidence |
|---|---|---|
| D-A01 theme wired, no hex in layout | PASS | exit 0; styles.scss `@use './theme/truelend-theme'`; the theme uses `mat.theme(...)` (azure/blue palettes) |
| D-A02 | SKIPPED | handled by the design critic, per the orchestrator |
| D-A03 shared components presentational | PASS | exit 0; error-alert has `role="alert"`; status-chip renders a `label()` text span next to an aria-hidden icon (text, not colour only) |

### Separate backend probe
- AC1 member names match E1-S1 AC1 exactly for all 5 enums.
- `Money(Decimal('10.005'))` gives 10.01, and `Money(Decimal('2.345'))` gives 2.35. The exponent is -2. A Pydantic dump gives `{"amount":"1500000.00"}`.
- `Money(10.5)` raises TypeError. Passing a float to a Pydantic Money field raises ValidationError.
- State machine over all 169 ordered pairs: 23 allowed, exactly matching the explicit list in the T-A04 note and data-models.md §1.2. The other 146 raise InvalidStateTransitionError, with 0 mismatches. Per the orchestrator ruling, the "25 pairs / 144 others" text is treated as an arithmetic slip. The repo test also asserts `sum(TRANSITIONS) == len(ALLOWED_PAIRS)`.
- Error codes: POLICY_VIOLATION (reason_codes ['R-INC-01']), NOT_FOUND, FORBIDDEN, VALIDATION_ERROR, INVALID_STATE. All are Exception subclasses.

## Per-feature verdicts
| Feature | Steps exercised by | Verdict |
|---|---|---|
| F001 enums exact members | T-A01 + separate probe | PASS |
| F002 Money HALF_UP + string JSON | T-A02 + probe | PASS |
| F003 Money rejects float | T-A03 + probe | PASS |
| F004 state transitions | T-A04 + 169-pair probe | PASS |
| F005 error codes | T-A05 + probe | PASS |
| F023 shell toolbar + single main | T-A08, P-A03 | PASS |
| F024 tsc strict, zero errors | T-A09 | PASS |
| F025 inrMoney | T-A11 | PASS |
| F026 mask pipes | T-A12 | PASS |
| F027 bearer token interceptor | T-A13 | PASS |
| F028 401 -> /sign-in | T-A14 | PASS |
| F029 axe 360/1280 | P-A01, P-A02 + full-ruleset probe | PASS |

features.json was updated for these 12 IDs: `passes=true`, `last_evaluated`, and `failure_reason/failure_layer=null`. No other fields were changed.

## Non-blocking observations
1. Full-ruleset axe reports `page-has-heading-one` (moderate) on the empty shell. This is expected until feature pages add an h1.
2. Navigating to an unknown route (e.g. `/some/unknown/route`) logs `NG04002: Cannot match any routes` and falls back to `/`. `app.routes.ts` has no wildcard/404 route yet. This is outside the group A contract, but later groups should add a `**` route.
3. The contract text for T-A04 says "25 pairs / 144 others", but the explicit list it gives has 23/146. The contract should be corrected in a future amendment.
