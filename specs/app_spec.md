# TrueLend: Application Spec (root)

The root specification for TrueLend. It summarises purpose, users and scope, maps every
feature spec, and lists the acceptance criteria AC-01 to AC-10 with their feature spec and
tests. The detailed source is [brd/brd.md](brd/brd.md); stories are in [stories/](stories/).
If this file and the BRD ever disagree, the BRD and its amendments
([design/amendments/](design/amendments/)) win, and this file is corrected.

## Purpose

Horizon Bank cannot launch or change a loan product without a software release. TrueLend
moves every product rule into a **versioned, append-only policy document** edited through a
form-based Policy Editor, and runs the full lifecycle on it:
apply → score → underwrite → verify documents → approve → disburse → repay → track
delinquency → close. Every automated decision records its reason codes and the policy version
that produced it; every human action is audited (BRD §1, [docs/business-case.md](../docs/business-case.md)).

Business goals: **G1** launch and change products without code changes; **G2** automate the
clear-cut decisions; **G3** make every decision explainable and auditable; **G4** track
repayment health (DPD/NPA) automatically.

## Users

| Role | Main use | Screens |
|------|----------|---------|
| Applicant | choose a product, apply, upload documents, track, repay | Apply, Track, Repay |
| Policy Manager | edit thresholds, checklists, reason codes and products; validate; publish | Policy Editor |
| Underwriter | work the queue, verify documents, decide MANUAL_REVIEW cases | Underwriter Workbench |
| Operations | disburse, post repayments, advance the business date, run end of day | Disbursement, Operations |
| Admin / Credit Head | filter applications, override AUTO_REJECT, portfolio dashboard, audit log | Admin |

Identities are stubbed ("Sign in as…", seeded users in `backend/seed/users.json`). Roles are
enforced at the API layer (NFR-04).

## Scope

**In scope (v1):** product catalogue from the active policy; application intake with
per-product checklist and income gate; deterministic score stub (300–900); automated
underwriting with reason codes; document verification and re-upload; EMI schedule on
approval; single full disbursement (stub rail); repayments with interest-first allocation,
DPD buckets and an end-of-day job; admin filtering, audited AUTO_REJECT override, portfolio
dashboard and audit log; Policy Editor with validation, publish and version history; stub
sign-in, simulated business date, structured logs, health endpoint, `./init.sh` with seed data.

**Out of scope (v1):** real bureau, OCR and payment rails (all stubbed); collections, late
fees, penal interest, prepayment charges; tranche disbursement; overrides of MANUAL_REVIEW or
AUTO_APPROVE; maker–checker publishing; visual rule builder or expression rules; persistence
of runtime-published versions across restarts (in-memory DB); multi-currency; real
authentication; production deployment; loan-officer channel, co-applicants as entities,
top-ups and restructuring (BRD §5.2).

## Feature map

| Feature spec | Covers | ACs | Epics |
|--------------|--------|-----|-------|
| [product-catalog_spec.md](product-catalog_spec.md) | policy store, versioning, Policy Editor, catalogue | AC-01 | E3, E4 |
| [application-intake_spec.md](application-intake_spec.md) | apply, checklist, income gate, policy pin | AC-02, AC-05 | E5, E6-S3, E6-S4 |
| [underwriting_spec.md](underwriting_spec.md) | score stub, decision bands, reason codes, document verification | AC-03, AC-04, AC-06 | E5, E6, E7-S5 |
| [disbursement_spec.md](disbursement_spec.md) | approval into a loan, single full release | AC-08 | E7-S3, E8-S2, E9-S1 |
| [repayment_spec.md](repayment_spec.md) | EMI schedule, repayments, instalment status, DPD, EOD, closure | AC-07, AC-09 | E7, E8, E9 |
| [admin_spec.md](admin_spec.md) | application filters, AUTO_REJECT override, portfolio, audit log | AC-10 | E10 |

Platform stories (E1 foundations, E2 identity / audit / clock, E11 seed, start-up and
architecture tests) support every feature and are listed in
[stories/dependency-graph.md](stories/dependency-graph.md). Feature-level checks F001–F240
are tracked in [`features.json`](../features.json).

## Non-functional requirements

| ID | Requirement | Enforced by |
|----|-------------|-------------|
| NFR-01 | Money is `Decimal` in the backend and string decimals in the API; never float | `backend/tests/architecture/test_no_float_money.py`, `test_calculator_no_float.py`, `interest-precision-check` hook |
| NFR-02 | Policy versions, schedules, decisions and the audit log are append-only | `backend/tests/architecture/test_append_only.py`, `policy-immutability-check` hook |
| NFR-03 | PAN, Aadhaar and salary-document content never logged | `backend/src/config/masking.py`, `backend/tests/security/` |
| NFR-04 | Auth at the API layer; staff actions audited with user ID and timestamp | `backend/tests/api/test_require_roles.py`, `test_route_inventory.py` |
| NFR-05 | Alembic and policy migrations append-only (hash manifest) | `backend/tests/architecture/test_migration_manifest.py` |
| NFR-06 | Structured JSON logs with a request correlation ID | `backend/tests/api/test_correlation_id.py` |
| NFR-07 | `GET /health` returns 200 within 1 s of start-up | `backend/tests/api/test_health.py` |
| NFR-08 | Architecture rules as automated tests (immutability, EMI invariant, layering, no float money, append-only migrations) | `backend/tests/architecture/` |
| NFR-09 | Applicant screens responsive to 360 px; staff screens ≥ 1280 px | Playwright projects `applicant-360px`, `staff-1280px` |
| NFR-10 | `./init.sh` single-command start with seed data | `init.sh`, E11-S1/E11-S2 |
| NFR-11 | p95 API latency < 500 ms at demo scale | `backend/tests/performance/` |
| NFR-12 | WCAG 2.1 AA | axe checks in `e2e/fixtures/axe.ts` |
| NFR-13 | TDD, coverage ≥ 80 %, mypy / TS strict, functions < 50 lines, files < 300 lines | CI `quality-gate`, `backend/tests/architecture/test_quality_gate.py` |

## Acceptance Criteria

Each criterion is quoted from BRD §11.3. Details, business rules and the full test list are in
the feature spec.

| AC | Given / When / Then | Feature spec | Acceptance test |
|----|---------------------|--------------|-----------------|
| AC-01 | **Given** policy v1 with Personal, Vehicle and Education, **when** the catalogue is requested, **then** all three are returned with distinct rule sets and the policy version | [product-catalog](product-catalog_spec.md) | `backend/tests/acceptance/test_ac01_catalogue.py` |
| AC-02 | **Given** a selected product, **when** an application is started, **then** the document checklist matches that product's entry in the policy version | [application-intake](application-intake_spec.md) | `backend/tests/acceptance/test_ac02_checklist.py` |
| AC-03 | **Given** fixed age, income and bureau flags, **when** scored repeatedly, **then** the same score is returned every time | [underwriting](underwriting_spec.md) | `backend/tests/acceptance/test_ac03_score_determinism.py` |
| AC-04 | **Given** a scored application, **when** underwriting runs, **then** the outcome is AUTO_APPROVE, AUTO_REJECT or MANUAL_REVIEW with reason codes from the pinned policy version | [underwriting](underwriting_spec.md) | `backend/tests/acceptance/test_ac04_decision.py` |
| AC-05 | **Given** income below the product minimum, **when** submitted, **then** `PolicyViolationError` is raised (HTTP 422, `POLICY_VIOLATION`) and nothing is persisted | [application-intake](application-intake_spec.md) | `backend/tests/acceptance/test_ac05_policy_violation.py` |
| AC-06 | **Given** an application in the verification queue, **when** an underwriter marks a document, **then** it is VERIFIED or REJECTED (with reason) and the action is audited | [underwriting](underwriting_spec.md) | `backend/tests/acceptance/test_ac06_document_verification.py` |
| AC-07 | **Given** an approved loan, **when** the schedule is generated, **then** EMI follows BR-09 and Σ principal + Σ interest = total payable | [repayment](repayment_spec.md) | `backend/tests/acceptance/test_ac07_schedule.py` |
| AC-08 | **Given** an approved loan, **when** disbursed, **then** the released amount and stub funding source are recorded | [disbursement](disbursement_spec.md) | `backend/tests/acceptance/test_ac08_disbursement.py` |
| AC-09 | **Given** an active loan, **when** a repayment is posted, **then** outstanding principal falls and the bucket is recalculated per BR-13 | [repayment](repayment_spec.md) | `backend/tests/acceptance/test_ac09_repayment_bucket.py` |
| AC-10 | **Given** applications exist, **when** an Admin filters by status or product and overrides an AUTO_REJECT with comment and reason code, **then** the list filters correctly and the override is audited | [admin](admin_spec.md) | `backend/tests/acceptance/test_ac10_admin_override.py` |

All ten run in GitHub Actions CI (`backend:test`), which is success metric SM-09.
