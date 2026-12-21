# Feature Spec: Admin (Applications, Override, Portfolio, Audit Log)

Root spec: [app_spec.md](app_spec.md). Source: BRD §3, §11.2, §11.3.

## Purpose

Give the Admin / Credit Head oversight: find applications by status or product, override an
automatic rejection with an audited justification, see the portfolio by product and
delinquency bucket, and read the audit trail (goal G3).

## Stories covered

[E2-S2](stories/E2-S2.md) append-only audit log ·
[E10-S1](stories/E10-S1.md) filters and AUTO_REJECT override ·
[E10-S2](stories/E10-S2.md) portfolio metrics and audit query ·
[E10-S3](stories/E10-S3.md) admin endpoints ·
[E10-S4](stories/E10-S4.md) applications list and override dialog ·
[E10-S5](stories/E10-S5.md) portfolio dashboard and audit log view.
Features F034–F038, F198–F219 in [`features.json`](../features.json).

## Business rules

| ID | Rule |
|----|------|
| BR-14 | An Admin may override **AUTO_REJECT only**, with a mandatory comment and a reason code from the pinned policy (`O-OVR-01`, `O-OVR-02`); audited with user ID, timestamp, original decision and policy version |
| — | `OVERRIDDEN` is not an end state: the application continues to document verification |
| NFR-02 | The audit log is append-only |
| NFR-04 | Admin endpoints require the ADMIN role |

## Acceptance Criteria

### AC-10: filter and audited override

- **Given** applications exist
- **When** an Admin filters by status or product (`GET /api/v1/admin/applications`) and
  overrides an AUTO_REJECT with a comment and reason code
  (`POST /api/v1/admin/applications/{application_id}/override`)
- **Then** the list filters correctly, the application becomes OVERRIDDEN and reaches
  underwriting, and the override is audited (`DECISION_OVERRIDDEN`)

### Supporting criteria (from the stories)

- **E10-S1 AC4** (F201): **Given** an application in any state other than AUTO_REJECTED, or an
  empty comment, or a reason code missing from the pinned policy, **when** an override is
  attempted, **then** it is refused.
- **E10-S2 AC1–AC3** (F202–F204): **Given** active loans, **when** the portfolio is requested
  (`GET /api/v1/admin/portfolio`), **then** it shows count and outstanding principal per
  product and per bucket (every bucket listed, even at 0) and the total overdue; CLOSED loans
  are excluded from buckets and undisbursed loans from outstanding totals.
- **E10-S2 AC4** (F205): **Given** audit entries, **when** the log is queried with filters
  (`GET /api/v1/admin/audit-log`), **then** entries come newest first with a total count.

## Tests

| Level | Tests |
|-------|-------|
| Acceptance | `backend/tests/acceptance/test_ac10_admin_override.py` |
| Unit | `backend/tests/unit/service/test_admin_service.py`, `test_admin_override_rejections.py`, `test_admin_authorization.py`, `test_portfolio_service.py`, `test_audit_service.py`; `backend/tests/unit/repository/test_audit_log_repository.py` |
| API | `backend/tests/api/test_admin.py`, `test_admin_access.py`, `test_admin_reports.py` |
| Frontend | `frontend/src/app/features/admin/*.spec.ts` |
| E2E | `e2e/tests/stories/E10-S4.spec.ts`, `E10-S5.spec.ts`; journey in `E11-S4.spec.ts` |
