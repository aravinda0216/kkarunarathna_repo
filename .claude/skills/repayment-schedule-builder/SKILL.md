---
name: repayment-schedule-builder
description: EMI and amortisation schedule procedure for TrueLend (Decimal formula, half-up rounding, last-instalment absorption, invariant checks) with a worked example from a real test. Use when building, changing or verifying a repayment schedule.
---

# Repayment Schedule Builder

Implementation: `backend/src/domain/repayment_rules.py`. Reference test:
`backend/tests/unit/domain/test_repayment_rules_schedule.py::test_reference_schedule`.

## Procedure

1. Validate: principal > 0, annual_rate > 0, tenure >= 1 (else `ValueError`).
2. Work inside `localcontext()` with `prec = 50`. Use `Decimal` only: no `float`, no
   `math.pow`, no float literals (the `interest-precision-check` hook blocks them).
3. `r = annual_rate / 12 / 100`.
4. `EMI = P·r·(1+r)^n / ((1+r)^n − 1)`, quantised to `0.01` with `ROUND_HALF_UP`.
5. For instalment k = 1..n, starting with opening = P:
   - interest = round(opening · r)
   - k < n: payment = EMI, principal = EMI − interest
   - k = n: principal = opening (absorbs all rounding), payment = principal + interest
   - closing = opening − principal; due date = `add_months(approval_date, k)` (month-end clamp)

## Invariants: assert all four

1. Σ principal == P
2. Σ principal + Σ interest == Σ EMI (total payable)
3. row[k].opening_balance == row[k−1].closing_balance, final closing == `0.00`
4. every money field has `as_tuple().exponent == -2`

## Worked example (from `test_reference_schedule`)

P = 100000.00, rate = 12.00 % p.a., n = 12, approved 2027-01-31.

| | Value |
|---|---|
| r | 0.01 |
| EMI (rows 1–11) | 8884.88 |
| Row 1 | opening 100000.00, interest 1000.00, principal 7884.88, closing 92115.12, due 2027-02-28 |
| Row 12 | opening 8796.88, interest 87.97, principal 8796.88, EMI **8884.85**, closing 0.00 |
| Σ principal | 100000.00 |
| Σ interest | 6618.53 |
| Σ EMI | 106618.53 |

The last EMI is 0.03 lower than the others because it absorbs the accumulated rounding.

Half-up check (`test_interest_rounds_half_up`): opening 12344.50 at 1 % monthly gives
interest 123.445 → **123.45**.

## After the schedule

- Allocation of repayments is interest-first (`repayment_rules.allocate`).
- Instalment status follows AMD-003 (`repayment_rules.payment_status`).
- AC-07 (`backend/tests/acceptance/test_ac07_schedule.py`) runs the invariants over min, max
  and mid amounts and tenures of every seeded product.
