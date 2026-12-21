# AMD-003 - E7-S4 AC3 / EP-27: derivation of `payment_status` and `overdue` on InstalmentView

| Field | Value |
|---|---|
| Status | Decided by the user (coordinator ruling), 2026-12-20, at the start of group H |
| Affects | E7-S4 AC3 (EP-27 `InstalmentView`), E9-S3 (Repay schedule table) |
| Files changed | `api-contracts.md` (InstalmentView note), `data-models.md` (section 6 derived values); no schema change (`PaymentStatus` enum already has the three values) |

## 1. Problem

`InstalmentView` carries `payment_status` (UNPAID | PARTIALLY_PAID | PAID) and `overdue`, but no spec text said how either is derived. The E9-S3 mockup already contains a rule.

## 2. Decision (the E9-S3 mockup rule)

For an instalment with `interest_paid`, `principal_paid` summed over its InstalmentPayment rows (unpaid interest = `interest - interest_paid`, unpaid principal = `principal - principal_paid`):

- `payment_status = PAID` when unpaid interest <= 0 AND unpaid principal <= 0 (this is exactly `loan_figures.is_settled`, AMD-002);
- else `PARTIALLY_PAID` when any interest or principal has been paid (`interest_paid > 0` or `principal_paid > 0`);
- else `UNPAID`.
- `overdue = (payment_status != PAID) AND due_date < business_date`.

The business date is the simulated clock (BR-20), never the wall clock. An instalment due today is therefore not yet overdue.

## 3. CLOSED loans

A CLOSED loan owes nothing (instalments prepaid at closure are never charged), so its schedule reports every instalment as `PAID` with `overdue = false`, consistent with the loan summary and detail. `interest_paid` / `principal_paid` still show the amounts actually posted.
