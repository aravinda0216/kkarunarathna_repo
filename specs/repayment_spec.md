# Feature Spec: Repayment Schedule, Repayments and Delinquency

Root spec: [app_spec.md](app_spec.md). Source: BRD §11.2,
[AMD-002](design/amendments/AMD-002-unpaid-instalment-component-wise.md),
[AMD-003](design/amendments/AMD-003-instalment-payment-status.md). Owner agent:
[repayment-schedule-agent](../.claude/agents/repayment-schedule-agent.md). Procedure:
[repayment-schedule-builder](../.claude/skills/repayment-schedule-builder/SKILL.md).

## Purpose

Generate an exact EMI schedule on approval, apply repayments interest-first, and track
repayment health by days past due against the simulated business date (goal G4).

## Stories covered

[E7-S1](stories/E7-S1.md) EMI calculator and schedule ·
[E7-S2](stories/E7-S2.md) append-only schedules and repayments ·
[E7-S4](stories/E7-S4.md) loan and schedule read API ·
[E8-S1](stories/E8-S1.md) DPD buckets and EOD job ·
[E8-S3](stories/E8-S3.md) repayments and closure ·
[E8-S4](stories/E8-S4.md) repayment, business-date and EOD endpoints ·
[E9-S2](stories/E9-S2.md) Operations repayment screen ·
[E9-S3](stories/E9-S3.md) applicant Repay screen.
Features F144–F152, F157–F161, F167–F170, F175–F185, F190–F197 in [`features.json`](../features.json).

## Business rules

| ID | Rule |
|----|------|
| BR-09 | EMI = P·r·(1+r)^n / ((1+r)^n − 1), r = annual rate / 12 / 100; `Decimal`, ROUND_HALF_UP to 0.01; the final instalment absorbs rounding so Σ principal = P and Σ (principal + interest) = total payable |
| BR-10 | Schedules are append-only; payment progress is stored as InstalmentPayment rows |
| BR-12 | Repayments go to interest due first, then principal (oldest instalment first); any excess reduces outstanding principal; every posting recalculates the bucket |
| BR-13 | Bucket by DPD of the oldest unpaid instalment against the business date: CURRENT 0, DPD_30 1–30, DPD_60 31–60, DPD_90 61–90, NPA > 90; also recalculated by the end-of-day job |
| BR-17 | The loan closes automatically when outstanding principal and interest reach zero |
| BR-20 | Instalment 1 is due one month after the approval business date, then monthly (month-end clamped) |
| AMD-002 | An instalment is **settled** only when both its interest and its principal are fully paid; an overpaid component never covers the other |
| AMD-003 | `payment_status` = PAID when settled; else PARTIALLY_PAID if anything was paid; else UNPAID. `overdue` = not PAID and due date < business date. A CLOSED loan reports every instalment PAID |

## Acceptance Criteria

### AC-07: schedule invariant

- **Given** an approved loan
- **When** the schedule is generated
- **Then** EMI follows BR-09, Σ principal = approved amount, and Σ principal + Σ interest =
  total payable (checked for the min, max and mid amount and tenure of every seeded product)

### AC-09: repayment lowers principal and re-buckets

- **Given** an active loan
- **When** a repayment is posted (`POST /api/v1/loans/{loan_id}/repayments`)
- **Then** outstanding principal falls by the principal allocated and the bucket is
  recalculated per BR-13

### Supporting criteria (from the stories)

- **E8-S3 AC1–AC2** (F175–F177): **Given** instalment 1 of 100000.00 at 12 % for 12 months,
  **when** 8884.88 is paid, **then** interest 1000.00 and principal 7884.88 are allocated;
  **when** 600.00 is paid instead, **then** it all goes to interest and principal is unchanged.
- **E8-S1 AC2** (F168): **Given** DPD 0, 1, 30, 31, 60, 61, 90, 91, **then** the bucket is CURRENT,
  DPD_30, DPD_30, DPD_60, DPD_60, DPD_90, DPD_90, NPA.
- **E8-S1 AC3–AC4** (F169, F170): **Given** active loans, **when** the EOD job runs, **then** every
  ACTIVE loan is re-bucketed on the business date, CLOSED and undisbursed loans are skipped,
  and a second run on the same date changes nothing.
- **E8-S3 AC4** (F179): **Given** principal and due interest reach 0.00, **then** the loan and
  application become CLOSED and further postings are refused.

## Tests

| Level | Tests |
|-------|-------|
| Acceptance | `backend/tests/acceptance/test_ac07_schedule.py`, `backend/tests/acceptance/test_ac09_repayment_bucket.py` |
| Unit | `backend/tests/unit/domain/test_repayment_rules_schedule.py`, `test_repayment_rules_invariant.py`, `test_repayment_allocation.py`, `test_loan_progress_rules.py`, `test_instalment_status_rules.py`, `test_delinquency_rules.py`; `backend/tests/unit/service/test_repayment_service.py`, `test_delinquency_service.py`, `test_clock_service.py`; `backend/tests/unit/types/test_lending_allocation.py`, `test_money.py`; `backend/tests/unit/repository/test_schedule_repository.py` |
| API | `backend/tests/api/test_repayments.py`, `test_eod.py`, `test_business_date_advance.py`, `test_loans.py` |
| Integration | `backend/tests/integration/test_seed_buckets.py` |
| Architecture | `backend/tests/architecture/test_no_float_money.py`, `test_calculator_no_float.py`, `test_append_only.py` |
| E2E | `e2e/tests/stories/E9-S2.spec.ts`, `E9-S3.spec.ts` |
