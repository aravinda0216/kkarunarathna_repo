# Evaluator report: sprint ac04-outcomes (AC-04 MANUAL_REVIEW and AUTO_REJECT)

- Contract: `sprint-contracts/sprint-ac04-outcomes.json` (story E5-S4, feature F111)
- Branch: `test/ac04-full-flow-outcomes` (390567b contract, 6f8c9ce tests)
- Evaluated: 2026-12-21, verification mode `local` (backend :8000, Angular :4200), fresh in-memory start with
  `APP_ENV=dev AUTH_MODE=demo SEED_DEMO_DATA=true`
- Data: synthetic only (PANs TRLPA0002K / TRLPA0004K / TRLPA0019K, Aadhaar 800000000101)

## Overall verdict: PASS (all five criteria), with one contract-command defect (T-AC04-03, existing errors outside this sprint)

## Layer 1: tests and static checks

| Check | Result | Evidence |
|-------|--------|----------|
| T-AC04-01 `uv run pytest -q tests/acceptance/test_ac04_decision.py` | PASS | `10 passed, 1 warning in 0.43s` |
| CI backend-test `SEED_DEMO_DATA=false uv run pytest -q -m "not integration and not performance" --cov=src` | PASS | `2318 passed, 29 deselected`; `TOTAL ... 97%` |
| T-AC04-02 `uv run pytest -q` (full) | PASS | `2347 passed, 1 warning in 41.17s` |
| T-AC04-03 ruff check / ruff format --check / lint-imports | PASS | `All checks passed!`, `312 files already formatted`, `Contracts: 2 kept, 0 broken.` |
| T-AC04-03 `mypy --strict src tests` | FAIL as written (existing errors, outside this sprint) | `Found 38 errors in 18 files (checked 298 source files)`. None are in `test_ac04_decision.py`. All are in files this branch does not touch (e.g. `tests/unit/service/test_portfolio_service.py` x9, `tests/api/test_lifespan.py` x3). `mypy --strict src tests/acceptance/test_ac04_decision.py` -> `Success: no issues found in 134 source files`. The CI typecheck job runs `mypy --strict src/` only. |
| T-AC04-04 `git diff --stat main -- backend/src` | PASS | empty; the whole diff is `test_ac04_decision.py` plus the contract |

Independent check of the inputs against the source data:
- BureauStub flags, recomputed with `hashlib.sha256(pan).digest()` and thresholds 26/38/64:
  TRLPA0002K (F,F,F), TRLPA0004K (F,T,F), TRLPA0019K (T,T,F). These match the test's `_FLAGS`.
- `src/config/scoring_bands.py`: base 600, income 100000-199999.99 -> +150, age 36-50 -> +60, penalties
  prior_default 200 / recent_delinquency 120. Scores: 810 / 690 / 490. `seed/policy-v1.json` PERSONAL has
  auto_reject_score 600, auto_approve_score 750, max_tenure_months 60, min_age 21, max_amount 1500000.00.
  So 690 falls in [600, 750) (MANUAL_REVIEW), 490 < 600 (R-SCR-01), and 810 >= 750 with tenure 61 gives R-TEN-01 only.

## Per-criterion verdicts

### C-AC04-01 MANUAL_REVIEW via ApplicationService.submit: PASS
- Test `[manual_review_score_band]` checks: timeline == [SUBMITTED, SCORED, MANUAL_REVIEW]; `COUNT(*) FROM decisions == 1`;
  (decided_by, decided_by_role) == ("SYSTEM", None); outcome == MANUAL_REVIEW; reason_codes == ["R-SCR-02"];
  stored score is in `[product.auto_reject_score, product.auto_approve_score)`, read from the pinned version;
  `detail.latest_outcome` and `detail.decision.id` / codes agree with the stored row. All of these are asserted, not just executed.
- Live API: APP-000021 (TRLPA0004K) -> `state=MANUAL_REVIEW latest_outcome=MANUAL_REVIEW n_decisions=1 decided_by=SYSTEM codes=['R-SCR-02']`,
  timeline `['SUBMITTED','SCORED','MANUAL_REVIEW']`, score 690.

### C-AC04-02 AUTO_REJECT (score / hard rule / combined): PASS
- Tests `[auto_reject_score_band]`, `[auto_reject_hard_rule_only]` and `[auto_reject_hard_rules_and_score]` assert exactly
  ['R-SCR-01'], ['R-TEN-01'] and ['R-AGE-01','R-AMT-01','R-SCR-01'], plus state AUTO_REJECTED, one SYSTEM decision and
  outcome AUTO_REJECT. They also assert the score band: below the cut-off for score and combined, at or above approve for hard-rule-only.
  The breaching inputs come from the pinned product (`max_tenure_months + 1`, `min_age - 1`, `max_amount + 0.01`).
- Live API:
  - APP-000022 (TRLPA0019K) -> `AUTO_REJECTED / AUTO_REJECT / ['R-SCR-01']`, score 490
  - APP-000023 (TRLPA0002K, tenure 61) -> `AUTO_REJECTED / AUTO_REJECT / ['R-TEN-01']`, score 810
  - APP-000025 (extra check of the combined case over HTTP: TRLPA0019K, DOB 2006-01-01, amount 1500000.01) ->
    `AUTO_REJECTED AUTO_REJECT ['R-AGE-01', 'R-AMT-01', 'R-SCR-01'] 1`

### C-AC04-03 Reason codes belong to the pinned version: PASS
- Service tests assert `set(decision.reason_codes) <= set(reason_codes)`, with `reason_codes` read from
  `PolicyService.get_version(active.version)`. They also assert `decision.policy_version == detail.policy_version == active.version`,
  so the active version is the pinned version. The pinning test reads v2 through `get_version(2)`.
- The API test checks codes against `GET /api/v1/policies/active` `document.reason_codes`.
- Live: every code seen (R-SCR-02, R-SCR-01, R-TEN-01, R-AGE-01, R-AMT-01) is in the active v1 `reason_codes` list.

### C-AC04-04 Decision policy_version == pinned == active; v2 thresholds applied: PASS
- `test_band_thresholds_come_from_the_pinned_version` publishes v2 with PERSONAL auto_approve_score = v1 (750) + 70 = 820.
  It asserts that the edit landed on PERSONAL in v2, that the stored score is in [750, 820), that
  `detail.policy_version == decision.policy_version == 2`, that the decision is SYSTEM / MANUAL_REVIEW / ['R-SCR-02'],
  and that the state is MANUAL_REVIEW.
- Live: for every application, `app.policy_version=1 decision.policy_version=1 active=1`
  (GET /api/v1/policies/active -> version 1). The control case APP-000024 (TRLPA0002K, tenure 36) was AUTO_APPROVED with
  A-OK-01 under v1. This confirms that under v1 the same 810 score approves, which is the baseline the v2 test relies on.

### C-AC04-05 HTTP API as applicant and underwriter: PASS
- Test `test_api_shows_non_approve_outcomes_with_pinned_reason_codes[manual_review, auto_reject_score, auto_reject_hard_rule]`
  asserts, for both readers: status 200, state/latest_outcome, policy_version == active, exactly one decision whose id equals
  `decision.id`, SYSTEM, the codes, `customer_messages == [messages[code] ...]` from the active policy, and decision.policy_version == active.
- Live (each GET was made as u-applicant-1 and as u-underwriter; output identical for both readers):
  ```
  review   POST 201 -> MANUAL_REVIEW  MANUAL_REVIEW ['R-SCR-02'] decision.policy_version=1 active=1 msgs_match=True
  rejscore POST 201 -> AUTO_REJECTED AUTO_REJECT   ['R-SCR-01'] decision.policy_version=1 active=1 msgs_match=True
  rejten   POST 201 -> AUTO_REJECTED AUTO_REJECT   ['R-TEN-01'] decision.policy_version=1 active=1 msgs_match=True
  ```
- PII: no raw PAN or Aadhaar appeared in any response body (`pan` = `XXXXX0004X` etc.).

## Layer 2: Playwright MCP (underwriter, 1280x800, demo sign-in as Vikram Rao / Underwriter)

| App | Steps | Snapshot evidence | Screenshot |
|-----|-------|-------------------|------------|
| APP-000021 | /workbench -> queue link APP-000021 | `Manual review`; `PAN: XXXXX0004X`; `Score: "690"`; `Decided under: Policy v1`; `R-SCR-02 Credit score in the manual-review band` | `specs/reviews/screenshots/sprint-ac04/ac04-manual-review-APP-000021-1280.png` |
| APP-000022 | /workbench/APP-000022 | `Auto rejected`; `PAN: XXXXX0019X`; `Score: "490"`; `Policy v1`; `R-SCR-01 Credit score below the auto-reject cut-off`; `No decision can be recorded while the application is Auto rejected.` | `specs/reviews/screenshots/sprint-ac04/ac04-auto-reject-score-APP-000022-1280.png` |
| APP-000023 | /workbench/APP-000023 | `Auto rejected`; `61 months`; `PAN: XXXXX0002X`; `Score: "810"`; `Policy v1`; `R-TEN-01` | `specs/reviews/screenshots/sprint-ac04/ac04-auto-reject-hard-rule-APP-000023-1280.png` |

The UI shows masked PAN and Aadhaar only (`XXXX XXXX 0101`). A grep for `TRLPA` across all captured snapshots found nothing.
Note: right after the first sign-in click the browser tab closed (a harness/browser event, not an app error). I reopened it and
signed in again once, and from then on everything worked as expected.

## Weaknesses (none blocking)

1. The expected code lists in the parametrize tables are literals that follow the BR-06/07 mapping. They are not computed from the
   policy. The inputs that trigger them, and the score-band preconditions, are derived from the pinned product, so a policy
   change would fail the precondition asserts rather than pass silently. This is acceptable.
2. The API test covers 3 of the 4 service cases; the combined age/amount/score case is service-level only. I checked it over
   HTTP during this evaluation (APP-000025), but no automated test does.
3. The API test does not assert the timeline or the stored score band; it relies on the service-level test for those.
4. The pinning test asserts the version as `== 2` rather than against `PolicyService.get_active()` after publish, and does not
   check the timeline or `latest_outcome`. This is minor.
5. Contract command T-AC04-03 (`mypy --strict src tests`) cannot pass on this codebase because of 38 errors in files the branch
   does not touch. Either fix the command (`mypy --strict src` plus the new test file, matching CI) or fix those errors in a separate sprint.
6. Local runs used Python 3.13; CI uses 3.12.

## Process hygiene
- Backend (PID 98081 -> uvicorn 98092) and frontend (PID 98083 -> node 98125/98126) were started by the evaluator and stopped
  by PID. Ports 8000 and 4200 had no listeners afterwards.
- No tests or production code were modified.
