# Feature Spec: Product Catalogue and Policy Versioning

Root spec: [app_spec.md](app_spec.md). Source: BRD §5.1, §11.2, [AMD-001](design/amendments/AMD-001-editor-metadata-and-apply-range.md).

## Purpose

Products are data, not code. The catalogue is read from the ACTIVE version of the policy
document; a Policy Manager changes products, thresholds, checklists and reason codes in the
Policy Editor, and each publish creates a new immutable version (goal G1, SM-01, SM-02).

## Stories covered

[E3-S1](stories/E3-S1.md) policy schema and BR-19 validation ·
[E3-S2](stories/E3-S2.md) append-only versions and seed v1 ·
[E3-S3](stories/E3-S3.md) policy service ·
[E3-S4](stories/E3-S4.md) catalogue API ·
[E4-S1](stories/E4-S1.md) Policy Manager endpoints ·
[E4-S2](stories/E4-S2.md) product forms ·
[E4-S3](stories/E4-S3.md) reason codes and new products ·
[E4-S4](stories/E4-S4.md) publish and history.
Features F054–F092 and F240 in [`features.json`](../features.json).

## Business rules

| ID | Rule |
|----|------|
| BR-01 | Product rules come from the versioned policy document; exactly one version is ACTIVE; each decision records its version |
| BR-02 | Published versions are immutable and append-only; an edit always creates a new version |
| BR-18 | A single Policy Manager publishes; the publish is audited (no maker–checker) |
| BR-19 | Validation: min < max for age, amount and tenure; reject cut-off < approve cut-off, both in 300–900; rate > 0; ≥ 1 required document; referenced reason codes exist; product codes unique |

Seed policy v1 (`backend/seed/policy-v1.json`) holds PERSONAL, VEHICLE and EDUCATION with the
values in BRD §11.2. Structural changes to the document go through an append-only policy
migration (`backend/migrations/policy/`), never an edit of a published version.

## Acceptance Criteria

### AC-01: catalogue from the active policy

- **Given** policy v1 with Personal, Vehicle and Education
- **When** the catalogue is requested (`GET /api/v1/catalogue`)
- **Then** all three are returned with distinct rule sets and the policy version

### Supporting criteria (from the stories)

- **E3-S2 AC2–AC3** (F060, F061): **Given** a stored version, **when** any code path tries to
  modify its snapshot, **then** it fails; at most one row is ACTIVE.
- **E3-S2 AC4** (F062): **Given** version N and a policy migration, **when** it is applied,
  **then** version N+1 is published and N is byte-for-byte unchanged.
- **E4-S1 AC2–AC3** (F075–F077): **Given** an invalid document, **when** it is validated or
  published, **then** the field errors are returned and nothing is written.
- **E4-S4 AC1, AC3** (F088, F090): **Given** a valid edit with a change note, **when** it is
  published, **then** a new version exists and the history lists it newest first.
- **E4-S4 AC5** (F092, SM-01): **Given** a threshold change published in the editor, **when**
  the next new application is submitted, **then** it is evaluated against the new version
  without a restart.

## Tests

| Level | Tests |
|-------|-------|
| Acceptance | `backend/tests/acceptance/test_ac01_catalogue.py` |
| Unit | `backend/tests/unit/types/test_policy_document.py`, `backend/tests/unit/domain/test_policy_validator.py`, `test_policy_validator_shape.py`; `backend/tests/unit/service/test_policy_service.py`, `test_catalogue_service.py`; `backend/tests/unit/repository/test_policy_version_repository.py`, `test_policy_seed.py`, `test_policy_migration_runner.py` |
| API | `backend/tests/api/test_catalogue.py`, `test_policies_read.py`, `test_policies_validate_redaction.py`, `test_policies_write.py`, `test_policies_publish.py`, `test_policies_metadata.py` |
| Architecture | `backend/tests/architecture/test_append_only.py`, `test_migration_manifest.py` |
| Frontend | `frontend/src/app/features/policy-editor/*.spec.ts` |
| E2E | `e2e/tests/stories/E4-S2.spec.ts`, `E4-S3.spec.ts`, `E4-S4.spec.ts`; journey in `E11-S4.spec.ts` |
