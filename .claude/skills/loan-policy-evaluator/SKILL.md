---
name: loan-policy-evaluator
description: Step-by-step procedure for evaluating an applicant against a TrueLend policy version (income gate, score, hard rules, decision band, reason codes, checklist). Use when reasoning about, testing or debugging an underwriting decision.
---

# Loan Policy Evaluator

How `ApplicationService.submit` (`backend/src/service/application_service.py`) turns an
application into a decision. Follow these steps in order when you predict a decision, write a
test for one, or explain one to a user.

## Inputs

- The **ACTIVE** policy version (`PolicyService.get_active()`), parsed as `PolicyDocument`
  (`backend/src/types/policy_document.py`). Its version number is pinned on the application.
- The product with `code == product_code` from that document.
- Applicant: date of birth, declared monthly income, amount, tenure, bureau flags
  (`backend/src/repository/adapters/bureau_stub.py`, synthetic only).
- The **business date** from `ClockService.today()`, never the wall clock.

## Procedure

1. **Income gate** (`eligibility_rules.check_income`). If income < `min_monthly_income`, raise
   `PolicyViolationError(["R-INC-01"])`. Nothing is stored (AC-05).
2. **Age** = completed years on the business date.
3. **Score** (`scoring_service.py`, tables in `backend/src/config/scoring_bands.py`):
   `clamp(300, 900, 600 + income_points + age_points − Σ flag penalties)`.
   Penalties: `prior_default` 200, `recent_delinquency` 120, `high_existing_emi` 60.
4. **Hard rules** (`eligibility_rules.hard_rules`), inclusive ranges, one code per failure, in this
   order: `R-AGE-01`, `R-AMT-01`, `R-TEN-01`.
5. **Decide** (`underwriting_rules.decide`):
   - any hard-rule code, or score < `auto_reject_score` → `AUTO_REJECT` with the hard-rule
     codes, then `R-SCR-01` if the score is below the cut-off;
   - score >= `auto_approve_score` → `AUTO_APPROVE`, `["A-OK-01"]`;
   - otherwise → `MANUAL_REVIEW`, `["R-SCR-02"]`.
6. **Checklist** (`eligibility_rules.checklist`): the product's `required_documents`, in policy order.
7. Record the decision (append-only), the state path and the policy version pin.

## Worked example (seed PERSONAL product, `backend/seed/policy-v1.json`)

Thresholds: income >= 25000.00, age 21–58, amount 50000.00–1500000.00, tenure 12–60,
reject < 600, approve >= 750. Applicant aged 30, income 60000.00, amount 500000.00,
tenure 36, no flags (hard rules pass):
score = 600 + 100 (60000–99999.99 band) + 40 (26–35 band) = 740 → `MANUAL_REVIEW`,
`["R-SCR-02"]`. The same applicant with income 100000.00 scores 790 → `AUTO_APPROVE`.

## Where to check your answer

- `backend/tests/unit/domain/test_eligibility_and_underwriting_rules.py`: decision matrix
- `backend/tests/acceptance/test_ac03_score_determinism.py`: same inputs ⇒ same decision
- `backend/tests/acceptance/test_ac04_decision.py`: one decision + policy pin per submission
- `backend/tests/acceptance/test_ac05_policy_violation.py`: income gate stores nothing

Never hard-code a threshold in a test; read it from the seed product (see `test_ac07_schedule.py`).
