# Feature Spec: Scoring, Underwriting and Document Verification

Root spec: [app_spec.md](app_spec.md). Source: BRD §11.1, §11.2. Owner agent:
[underwriting-agent](../.claude/agents/underwriting-agent.md). Procedure:
[loan-policy-evaluator](../.claude/skills/loan-policy-evaluator/SKILL.md).

## Purpose

Decide clear-cut cases automatically and route the grey zone to an underwriter (goal G2), with
every decision explained by reason codes from the pinned policy version (G3). An underwriter
then verifies each document before final approval.

## Stories covered

[E5-S2](stories/E5-S2.md) bureau and score stubs ·
[E5-S3](stories/E5-S3.md) rules engine ·
[E5-S4](stories/E5-S4.md) intake orchestration ·
[E6-S1](stories/E6-S1.md) upload, verification and re-upload ·
[E6-S2](stories/E6-S2.md) document and queue API ·
[E7-S5](stories/E7-S5.md) Underwriter Workbench.
Features F097–F109, F120–F133, F162–F166 in [`features.json`](../features.json).

## Business rules

| ID | Rule |
|----|------|
| BR-05 | Deterministic score 300–900: base 600 + income-band points + age-band points − penalties for adverse bureau flags (tables in `backend/src/config/scoring_bands.py`) |
| BR-06 | Any hard rule fails (age, amount, tenure) **or** score < reject cut-off → AUTO_REJECT; all pass **and** score ≥ approve cut-off → AUTO_APPROVE; otherwise MANUAL_REVIEW |
| BR-07 | Every decision carries ≥ 1 reason code from its policy version (`A-OK-01`, `R-AGE-01`, `R-AMT-01`, `R-TEN-01`, `R-SCR-01`, `R-SCR-02`, `R-DOC-01`, `R-UW-01`) |
| BR-08 | Every required document is marked VERIFIED or REJECTED (rejection needs a reason); final approval needs all VERIFIED |
| A-01 | AUTO_APPROVE is the credit decision only; documents are still verified before approval |
| G5 | On a rejected document the underwriter requests re-upload (→ DOCS_PENDING) or rejects the application with a reason code |

## Acceptance Criteria

### AC-03: deterministic score

- **Given** fixed age, income and bureau flags
- **When** the application is scored repeatedly
- **Then** the same score is returned every time (and the same outcome and reason codes under
  one policy version, SM-05)

### AC-04: automated decision with reason codes

- **Given** a scored application
- **When** underwriting runs
- **Then** the outcome is AUTO_APPROVE, AUTO_REJECT or MANUAL_REVIEW, stored as exactly one
  SYSTEM decision with reason codes and the pinned policy version (SM-04)

### AC-06: document verification is audited

- **Given** an application in the verification queue
- **When** an underwriter marks a document
- **Then** it is VERIFIED or REJECTED (with a non-empty reason) and the action is audited with
  the underwriter ID and policy version

### Supporting criteria (from the stories)

- **E6-S1 AC3** (F124): **Given** every document VERIFIED, **then** the application moves to
  DOCS_VERIFIED automatically.
- **E6-S1 AC4** (F125): **Given** ≥ 1 REJECTED document, **when** re-upload is requested,
  **then** the application moves to DOCS_PENDING and returns to its earlier state once every
  rejected document is re-uploaded.
- **E6-S1 AC5** (F126, F127): **Given** a reviewable application, **when** the underwriter rejects
  it, **then** it becomes REJECTED with a REJECT decision whose reason code exists in the
  pinned version.

## Tests

| Level | Tests |
|-------|-------|
| Acceptance | `backend/tests/acceptance/test_ac03_score_determinism.py`, `test_ac04_decision.py`, `test_ac06_document_verification.py` |
| Unit | `backend/tests/unit/domain/test_eligibility_and_underwriting_rules.py`; `backend/tests/unit/service/test_scoring_service.py`, `test_document_service.py`, `test_underwriting_service.py`, `test_underwriting_queue_service.py`, `test_underwriting_application_actions.py`, `test_underwriting_error_rules.py`; `backend/tests/unit/repository/test_bureau_stub.py` |
| API | `backend/tests/api/test_documents.py`, `test_document_review.py`, `test_underwriting_queue.py`, `test_underwriting_actions.py` |
| Architecture | `backend/tests/architecture/test_rules_engine_no_literals.py`, `test_no_wall_clock.py` |
| E2E | `e2e/tests/stories/E7-S5.spec.ts`, `E6-S4.spec.ts` (re-upload) |
