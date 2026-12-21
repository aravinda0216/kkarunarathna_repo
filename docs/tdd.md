# Test-Driven Development in TrueLend

## Approach

Every behaviour starts as a failing test (`CLAUDE.md`: "TDD mandatory"):

1. **Red:** write the test for one acceptance criterion or business rule and watch it fail
   for the right reason.
2. **Green:** write the least code that makes it pass.
3. **Refactor:** clean up with the whole suite green (functions < 50 lines, files < 300 lines,
   no duplication).

Tests run in layers (see [backend/tests/CLAUDE.md](../backend/tests/CLAUDE.md)): unit tests per
module, API tests per router, acceptance tests per AC, architecture tests for structural
rules, and Playwright E2E per story. Backend coverage was 100 % line and branch at each recorded
group gate (iteration log), with a CI floor of 80 % on both sides (`scripts/ci/quality_gate.py`).

## How acceptance-criterion tags work

- Each AC from [specs/app_spec.md](../specs/app_spec.md) has one acceptance test file,
  `backend/tests/acceptance/test_acNN_<slug>.py`, whose docstring starts with its ID and
  story trace, e.g. `"""AC-04 / SM-04 (E5-S4 AC2): …"""`.
- Every acceptance module sets `pytestmark = pytest.mark.ac("AC-NN")` (registered marker,
  `--strict-markers`), and the Playwright tests that show an AC in the UI end their title with
  `@AC-NN`, so `pytest -m ac` and `playwright test --grep @AC-04` select them. Red/green:
  `3d67105` added `backend/tests/architecture/test_ac_tagging.py` (3 failed), the next commit
  tagged the tests.
- Story-level checks are tracked as features F001–F240 in [`features.json`](../features.json);
  each sprint contract (`sprint-contracts/group-*.json`) lists the tests that prove its features.

## What git history does and does not show

This codebase was built by the Harness `/auto` loop, which committed **one commit per story
group** (e.g. `89f02ab feat: implement group C`). TDD happened inside each group session: the
iteration log records "the lead implemented both stories sequentially with TDD"
([.claude/state/iteration-log.md](../.claude/state/iteration-log.md), groups B–E). Because a
group's tests and code were committed together, **separate red and green commits are not
visible in history for the v1 build.** The worked example below says exactly what is and is
not on record, and adds a red demonstration reproduced today.

From the gap-closure plan onwards, new behaviour is committed as separate
`test: … (red)` → `feat: … (green)` → `refactor: …` commits.

## Worked example: the AC-04 reason-code matrix

**Criterion (AC-04, BR-06, BR-07):** given a scored application, underwriting returns
AUTO_APPROVE, AUTO_REJECT or MANUAL_REVIEW with reason codes from the pinned policy version.

### The tests (red)

The decision matrix is pinned by `backend/tests/unit/service/test_rules_engine.py` (since
`9c20397` at `backend/tests/unit/domain/test_eligibility_and_underwriting_rules.py`), added in
`89f02ab` (2026-12-12, group C, story E5-S3). The score-band boundaries for the seed PERSONAL
product (approve ≥ 750, reject < 600):

```python
@pytest.mark.parametrize(
    ("score", "outcome", "codes"),
    [
        (750, DecisionOutcome.AUTO_APPROVE, ["A-OK-01"]),
        (749, DecisionOutcome.MANUAL_REVIEW, ["R-SCR-02"]),
        (600, DecisionOutcome.MANUAL_REVIEW, ["R-SCR-02"]),
        (599, DecisionOutcome.AUTO_REJECT, ["R-SCR-01"]),
    ],
)
def test_score_bands(personal, score, outcome, codes):
    result = decide(personal, [], score)
    assert result.outcome is outcome
    assert result.reason_codes == codes


def test_hard_rule_with_low_score_adds_score_code(personal):
    result = decide(personal, ["R-TEN-01"], 599)
    assert result.outcome is DecisionOutcome.AUTO_REJECT
    assert result.reason_codes == ["R-TEN-01", "R-SCR-01"]
```

The end-to-end acceptance test `backend/tests/acceptance/test_ac04_decision.py` (added in
`d7cee73`, 2026-12-13, group F, story E5-S4) asserts that a real submission stores **exactly
one** SYSTEM decision with its outcome, reason codes and the pinned policy version.

**Red, reproduced on 2026-12-20.** Git cannot show the original red run, so the tests were run
against two deliberately broken copies of `decide()` in a scratch checkout of `fce40cf`:

| Mutation | Result |
|----------|--------|
| `score >= auto_approve_score` → `score > auto_approve_score` (off-by-one at the approve cut-off) | 3 failed: `test_score_bands[750-AUTO_APPROVE]`, `test_decision_bands_follow_each_products_cutoffs`, `test_engine_has_no_product_specific_behaviour` |
| drop `codes.append(SCORE_REJECT)` (low score no longer explained) | 4 failed: `test_score_bands[599-AUTO_REJECT]`, `test_hard_rule_with_low_score_adds_score_code`, `test_decision_bands_follow_each_products_cutoffs`, `test_engine_has_no_product_specific_behaviour` |

### The implementation (green)

`backend/src/service/rules_engine.py`, from `89f02ab`; since `82a75d5` the same function, body
unchanged, lives in `backend/src/domain/underwriting_rules.py`:

```python
def decide(product: Product, hard_rule_codes: Sequence[str], score: int) -> DecisionResult:
    """Apply the decision bands; any hard-rule failure forces AUTO_REJECT."""
    score_rejected = score < product.auto_reject_score
    if hard_rule_codes or score_rejected:
        codes = list(dict.fromkeys(hard_rule_codes))
        if score_rejected:
            codes.append(SCORE_REJECT)
        return DecisionResult(outcome=DecisionOutcome.AUTO_REJECT, reason_codes=codes)
    if score >= product.auto_approve_score:
        return DecisionResult(outcome=DecisionOutcome.AUTO_APPROVE, reason_codes=[AUTO_APPROVE_OK])
    return DecisionResult(outcome=DecisionOutcome.MANUAL_REVIEW, reason_codes=[SCORE_MANUAL_REVIEW])
```

`DecisionResult.reason_codes` has `min_length=1` (`backend/src/types/underwriting.py`), so a
decision without a reason code cannot even be constructed (SM-04).

### Refactor

The rules engine itself has not been refactored since `89f02ab`. The refactor step for this
area happened around it, with the matrix tests green throughout:

- `test_rules_engine_no_literals.py` (also `89f02ab`) stops the engine from gaining a
  product-specific `if` or a hard-coded threshold.
- `41df5a3 refactor: route resume_state and history writes through ApplicationStateService`
  (group F follow-up) moved the `SUBMITTED` state-history write that follows `decide()` out of
  `ApplicationService` into `ApplicationStateService`, adding
  `test_application_state_resume.py`; the follow-up gate passed with 1450 backend tests at 100 %
  line and branch coverage (iteration log).
- `9c20397 test: domain-layer rule modules (red)` moved these tests to `tests/unit/domain/` and
  pointed them at `src.domain` (collection failed: `No module named 'src.domain'`);
  `82a75d5 feat: move pure business rules into a src/domain layer (green)` split the engine into
  `eligibility_rules.py` and `underwriting_rules.py` with `decide()` unchanged, and the same
  matrix tests passed (full suite 2334 passed, 100 % line and branch coverage).

### Run it

```bash
cd backend
uv run pytest -q tests/unit/domain/test_eligibility_and_underwriting_rules.py tests/acceptance/test_ac04_decision.py
# 26 passed (2026-12-21)
```

## Other recorded red-first evidence

- Group C (PM-001): the `REPLACE` regression tests were "verified red without the pragma: 14
  failures" before the fix ([.claude/state/failures.md](../.claude/state/failures.md), failure #3).
- Group E (PM-002): the dependency-override tests were "22 red before fix" (failure #4).
