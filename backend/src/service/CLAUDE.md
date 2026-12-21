# backend/src/service/ (business logic)

- Services take a `Session` in `__init__`, compose repositories and other services, and check
  roles with `authorization.require_role` before any write.
- Rule logic is **data-driven**: read thresholds from the pinned `Product`; no product-specific
  `if` and no threshold literals (`test_rules_engine_no_literals.py`).
- Pure rules live in `backend/src/domain/` (see its CLAUDE.md); services orchestrate them. Money
  code here (`repayment_service.py`, `delinquency_service.py`, `loan_service.py`): `Decimal` only, no `float(`, float literals or `math.pow` (hook:
  `interest-precision-check`; tests: `test_no_float_money.py`, `test_calculator_no_float.py`).
- Every state change writes an audit entry through `AuditService`; decisions, state history,
  instalments and payments are append-only rows.
- Owners: underwriting → `.claude/agents/underwriting-agent.md`; schedule, repayment and DPD →
  `.claude/agents/repayment-schedule-agent.md`; policy publish → `policy-validator-agent`.
- Unit tests live in `backend/tests/unit/service/test_<module>.py`.
