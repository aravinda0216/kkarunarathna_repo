---
description: Run the EMI, schedule, repayment and no-float architecture tests and report whether the money invariants hold
---

# Check the EMI and schedule invariants

Run these from the repo root and report each group's pass/fail count. Do not change code.

```bash
cd backend
uv run pytest -q tests/unit/domain
uv run pytest -q tests/acceptance/test_ac07_schedule.py tests/acceptance/test_ac09_repayment_bucket.py
uv run pytest -q tests/unit/service/test_repayment_service.py tests/unit/service/test_delinquency_service.py
uv run pytest -q tests/architecture/test_no_float_money.py tests/architecture/test_calculator_no_float.py
```

Then summarise in a table:

| Invariant | Evidence | Status |
|-----------|----------|--------|
| Σ principal = approved principal | `test_ac07_schedule.py`, `test_reference_schedule` | |
| Σ principal + Σ interest = Σ EMI | `test_reference_schedule` | |
| balances chain, final closing 0.00 | `test_rows_chain_and_use_two_decimal_places` | |
| half-up rounding to the cent | `test_interest_rounds_half_up` | |
| interest-first allocation | `test_repayment_service.py` | |
| no float in money code | `test_no_float_money.py`, `test_calculator_no_float.py` | |

For any failure, quote the assertion message and point to the line in
`backend/src/domain/repayment_rules.py`, `delinquency_rules.py` or `backend/src/service/repayment_service.py` it
implicates. See the `repayment-schedule-builder` skill for the rules.
