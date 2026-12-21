---
name: spec-to-test-generator
description: Turn a spec's AC-NN / Given-When-Then acceptance criteria into tagged pytest and Playwright tests that follow TrueLend's naming and marker conventions. Use when adding or changing an acceptance criterion.
---

# Spec to Test Generator

Every acceptance criterion has at least one backend test and, when it has a screen, one
Playwright test. Each test names its AC ID literally so `grep -rn "AC-04"` finds it.

## 1. Read the criterion

Sources, in priority order: `specs/*_spec.md` (`## Acceptance Criteria`), then
`specs/stories/E*-S*.md`, then `specs/brd/brd.md`. Copy the AC ID (`AC-NN`) and split the
text into Given / When / Then. If the spec and the code disagree, fix the spec first.

## 2. Backend acceptance test (pytest)

- File: `backend/tests/acceptance/test_acNN_<slug>.py` (one file per AC, two-digit number).
- Module docstring starts with the ID and its trace:
  `"""AC-NN (E5-S4 AC2, BR-06): <one-line criterion>."""`
- Tag every test with the `ac` marker. Acceptance modules set it once for the whole file:
  `pytestmark = pytest.mark.ac("AC-NN")` (a single extra test elsewhere may use
  `@pytest.mark.ac("AC-NN")`). The marker is registered in `backend/pyproject.toml` and
  `--strict-markers` is on; `tests/architecture/test_ac_tagging.py` checks docstring and marker.
- Name tests for the behaviour: `test_<given>_<then>`; one Then per test.
- Arrange with factories in `backend/tests/factories/` and seed data from
  `backend/seed/`. Derive limits from the seed product; never hand-type thresholds.
- Money: `Decimal("…")` only. Dates: the business clock (`ClockService`), never `date.today()`.
- Synthetic identities only (no real PAN/Aadhaar).

```python
"""AC-05 (E5-S4 AC1): income below the product minimum stores nothing."""

import pytest


@pytest.mark.ac("AC-05")
def test_income_below_minimum_is_rejected_with_r_inc_01_and_nothing_is_stored(session) -> None:
    # Given the seeded PERSONAL product and an applicant one cent below its minimum income
    # When the application is submitted
    # Then PolicyViolationError(["R-INC-01"]) is raised and no application row exists
    ...
```

## 3. Playwright test

- File: `e2e/tests/stories/<story>.spec.ts` (story ID, e.g. `E9-S3.spec.ts`); visual tests
  under `e2e/tests/visual/`.
- Put the AC tag at the end of the title: `test('F192: posting the EMI shows … @AC-09', …)`.
  Tags must name an AC from `specs/app_spec.md` (`test_ac_tagging.py` checks this). AC-03 and
  AC-07 have no UI behaviour of their own and are covered by backend tests only.
- Use the sign-in helpers in `e2e/fixtures/auth.fixture.ts`; prefer role-based locators.
- Projects: `applicant-360px` and `staff-1280px` run every spec; cross-role journeys go in
  `E11-S4.spec.ts` (project `journeys`).
- Add `expectNoSeriousA11yViolations(page)` (`e2e/fixtures/axe.ts`) to each new screen.

## 4. Red → green → refactor

1. Commit the failing test alone: `test: AC-NN <behaviour> (red)`.
2. Implement until green: `feat: AC-NN <behaviour> (green)`.
3. Clean up with tests green: `refactor: …`.

## 5. Check

- `cd backend && uv run pytest -q -m ac tests/acceptance`
- `cd e2e && npx playwright test --grep @AC-NN`
- `bash scripts/presubmit-check.sh` → "Every AC-01..AC-10 has a tagged test" passes
