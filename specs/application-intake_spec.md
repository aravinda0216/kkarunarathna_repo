# Feature Spec: Application Intake

Root spec: [app_spec.md](app_spec.md). Source: BRD §5.1, §11.1, §11.2.

## Purpose

An applicant picks a product, enters their details and submits. The application is pinned to
the ACTIVE policy version, gets that product's document checklist, and is scored and decided
in the same request (see [underwriting_spec.md](underwriting_spec.md)). An income below the
product minimum is refused before anything is stored.

## Stories covered

[E5-S1](stories/E5-S1.md) persistence ·
[E5-S4](stories/E5-S4.md) intake orchestration with pinned version ·
[E5-S5](stories/E5-S5.md) submission and retrieval API ·
[E6-S3](stories/E6-S3.md) Apply screen ·
[E6-S4](stories/E6-S4.md) Track screen.
Features F093–F096, F110–F119, F134–F143 in [`features.json`](../features.json).

## Business rules

| ID | Rule |
|----|------|
| BR-03 | The checklist is generated from the product entry in the application's policy version |
| BR-04 | Declared monthly income < product minimum → `PolicyViolationError` (HTTP 422, `POLICY_VIOLATION`, reason `R-INC-01`); nothing is persisted |
| BR-15 | PAN, Aadhaar and document content are never logged; identifiers are masked everywhere except the entry form |
| BR-16 | An in-flight application stays on the version it was scored under; new versions apply only to new applications |

## Acceptance Criteria

### AC-02: checklist matches the product in the pinned version

- **Given** a selected product
- **When** an application is started (`POST /api/v1/applications`)
- **Then** the document checklist matches that product's `required_documents` in the policy
  version, each document `PENDING`

### AC-05: income below the minimum stores nothing

- **Given** a declared monthly income below the product minimum
- **When** the application is submitted
- **Then** `PolicyViolationError` is raised (HTTP 422, `POLICY_VIOLATION`) and no application,
  decision, score or document row is created

### Supporting criteria (from the stories)

- **E5-S4 AC2** (F111): **Given** a valid submission, **when** it is accepted, **then**
  `policy_version` = the active version and the state walks SUBMITTED → SCORED → outcome.
- **E5-S4 AC4** (F113, BR-16): **Given** an application under v1, **when** v2 is published,
  **then** it keeps v1 and its checklist, and a new application is pinned to v2.

## Tests

| Level | Tests |
|-------|-------|
| Acceptance | `backend/tests/acceptance/test_ac02_checklist.py`, `backend/tests/acceptance/test_ac05_policy_violation.py` |
| Unit | `backend/tests/unit/service/test_application_service.py`, `test_application_query_service.py`, `test_application_state_service.py`; `backend/tests/unit/repository/test_application_repository.py` |
| API | `backend/tests/api/test_applications.py`, `test_applications_validation.py`, `test_applications_read.py`, `test_free_text_redaction.py` |
| Frontend | `frontend/src/app/features/applicant/apply/`, `frontend/src/app/features/applicant/track/` specs |
| E2E | `e2e/tests/stories/E6-S3.spec.ts`, `E6-S4.spec.ts` |
