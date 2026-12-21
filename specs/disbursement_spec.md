# Feature Spec: Approval and Disbursement

Root spec: [app_spec.md](app_spec.md). Source: BRD §11.1, §11.2.

## Purpose

Turn a fully verified application into a loan with a schedule, then release the full approved
amount once through a stub payment rail, recording who released what, when and how.

## Stories covered

[E7-S2](stories/E7-S2.md) loan, disbursement and repayment persistence ·
[E7-S3](stories/E7-S3.md) approval into a loan ·
[E7-S4](stories/E7-S4.md) approval and loan read API ·
[E8-S2](stories/E8-S2.md) single full release ·
[E8-S4](stories/E8-S4.md) disbursement endpoints ·
[E9-S1](stories/E9-S1.md) Operations Disbursement screen.
Features F149–F161, F171–F174, F180–F185, F186–F189 in [`features.json`](../features.json).

## Business rules

| ID | Rule |
|----|------|
| BR-08 | Approval needs every document VERIFIED (application in DOCS_VERIFIED) |
| BR-11 | Single full release: released amount = approved amount (more is rejected); records funding source (stub), operator and timestamp |
| BR-20 | The schedule is generated at approval; instalment 1 is due one month after the approval business date; a later disbursement does not change the schedule |
| NFR-02 | Schedules are append-only; disbursement never edits them |

Funding sources are `NEFT-STUB`, `RTGS-STUB` and `IMPS-STUB`
(`backend/src/repository/adapters/disbursement_rail_stub.py`).

## Acceptance Criteria

### AC-08: disbursement is recorded

- **Given** an approved loan
- **When** Operations disburses it (`POST /api/v1/loans/{loan_id}/disburse`)
- **Then** the released amount (= approved amount), the stub funding source, the operator and
  the timestamp are recorded, with a synthetic rail reference

### Supporting criteria (from the stories)

- **E7-S3 AC1, AC3** (F153, F155): **Given** an application not in DOCS_VERIFIED, **when** approval
  is attempted, **then** it is refused; on approval the loan takes its rate from the
  application's pinned policy version.
- **E8-S2 AC2** (F172): **Given** an unknown funding source or an amount above the approved
  amount, **when** disbursing, **then** a validation error is returned.
- **E8-S2 AC3–AC4** (F173, F174): **Given** a disbursed loan, **then** it is ACTIVE, the
  application walks APPROVED → DISBURSED → ACTIVE, the schedule is unchanged, and a second
  disbursement is refused.

## Tests

| Level | Tests |
|-------|-------|
| Acceptance | `backend/tests/acceptance/test_ac08_disbursement.py` |
| Unit | `backend/tests/unit/service/test_loan_service.py`, `test_loan_service_loan.py`, `test_disbursement_service.py`; `backend/tests/unit/repository/test_loan_repository.py`, `test_disbursement_rail_stub.py` |
| API | `backend/tests/api/test_approve.py`, `test_disbursements.py`, `test_loans.py` |
| E2E | `e2e/tests/stories/E9-S1.spec.ts` |
