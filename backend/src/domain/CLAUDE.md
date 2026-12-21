# backend/src/domain/ (pure business rules)

The domain layer sits between `types` and `config`. It holds the lending rules as plain
functions over `src.types` values: no database, no HTTP, no settings, no clock.

| Module | Rules |
|--------|-------|
| `eligibility_rules.py` | income gate (R-INC-01), age / amount / tenure ranges (R-AGE-01, R-AMT-01, R-TEN-01), document checklist |
| `underwriting_rules.py` | `decide`: score bands → AUTO_APPROVE / AUTO_REJECT / MANUAL_REVIEW with reason codes (BR-06, BR-07) |
| `policy_validator.py` | `validate_policy`: BR-19 threshold ordering, ranges, required reason codes, shape errors |
| `repayment_rules.py` | `emi`, `build_schedule` (last instalment absorbs rounding), instalment status, balances, interest-first `allocate` (BR-09, BR-12) |
| `delinquency_rules.py` | `days_past_due`, `bucket_for` (BR-13: CURRENT, DPD_30, DPD_60, DPD_90, NPA), overdue totals |

- Imports: stdlib, `pydantic`/`pydantic_core`, `src.types` and other `src.domain` modules only.
  `tests/architecture/test_layering.py::test_domain_is_pure` and the import-linter contracts in
  `backend/pyproject.toml` enforce it; CI runs `uv run lint-imports`.
- Thresholds, cut-offs and codes that vary by product come from the policy `Product` passed in;
  no product code or threshold literals (`test_rules_engine_no_literals.py`).
- Money is `Decimal`/`Money` with `ROUND_HALF_UP`; no `float` (`test_calculator_no_float.py` and
  the `interest-precision-check` hook scan this folder).
- Dates are parameters (the business date), never `date.today()`.
- Services in `src/service/` load data, call these functions and persist the result.
- Tests: `backend/tests/unit/domain/`, written first (red), at 100 % line and branch coverage.
