# TrueLend: Component Map

Produced by `/design` on 2026-12-12. Maps every story in `specs/stories/` to the files it **creates** or **modifies**, plus its tests. Builder agents route from this table and `folder-structure.md`.

Path abbreviations: `S/` = `backend/src/`, `T/` = `backend/tests/`, `F/` = `frontend/src/app/`. Frontend unit specs (`*.spec.ts`) sit beside the file they test.

## Ownership rules

1. **One creator per file.** The story in the "Creates" column owns the file's initial content. Later stories listed under "Modifies" make additive edits only.
2. **No same-group overlap.** No two stories in the same dependency group (A-J, see `specs/stories/dependency-graph.md`) create or modify the same file, so a group can be built in parallel without merge conflicts. Every "Modifies" entry points to a file created in an earlier group. This was checked mechanically when the map was generated.
3. **Registries are discovered, not edited.** Routers (`S/api/routers/__init__.py`), startup steps (`S/service/startup/sNN_*.py`) and ORM models (`S/repository/models/__init__.py`) are auto-discovered, so adding one never touches a shared file.
4. **Schema is already migrated.** E1-S3 writes the complete v1 schema (`0001`-`0004`) from `data-models.md`; later stories add ORM models that must match it (`test_schema_parity.py`). A story that needs a schema change adds a new revision `0005_*` and appends it to `backend/migrations/manifest.sha256`.
5. **Read models live in `S/types/views/`.** They are created by the Group-D story that owns the table and match `api-contracts.schema.json` field-for-field; API routers return them directly. `S/api/schemas/` holds only request bodies and API-only wrappers.
6. **Frontend contracts are generated up-front.** E1-S5 writes every `F/core/models/*.ts` interface and every `F/core/api/*-api.service.ts` client from `api-contracts.schema.json`. UI stories consume them and must not fork them; if a contract changes, update `api-contracts.md`, the schema and these files in the same MR.
7. **Root test files.** `T/conftest.py` is owned by E1-S1 / E1-S3 / E1-S4 only. Other stories put fixtures in a directory-level `conftest.py` they create (e.g. `T/api/conftest.py`, E2-S4) or in `T/factories/<area>.py`.


## Group A

| Story | Layer | Creates | Modifies | Tests |
|---|---|---|---|---|
| E1-S1 | Types | `backend/pyproject.toml`<br>`backend/uv.lock`<br>`backend/src/__init__.py`<br>`S/types/__init__.py`<br>`S/types/enums.py`<br>`S/types/money.py`<br>`S/types/errors.py`<br>`S/types/state_machine.py`<br>`S/types/pagination.py`<br>`S/types/ports.py`<br>`S/types/views/__init__.py`<br>`.github/workflows/ci.yml` | - | `T/conftest.py`<br>`T/unit/types/test_enums.py`<br>`T/unit/types/test_money.py`<br>`T/unit/types/test_state_machine.py`<br>`T/unit/types/test_errors.py` |
| E1-S5 | UI | `frontend/angular.json`<br>`frontend/package.json`<br>`frontend/tsconfig.json`<br>`frontend/tsconfig.app.json`<br>`frontend/tsconfig.spec.json`<br>`frontend/vitest.config.ts`<br>`frontend/eslint.config.js`<br>`frontend/proxy.conf.json`<br>`frontend/src/main.ts`<br>`frontend/src/index.html`<br>`frontend/src/styles.scss`<br>`frontend/src/theme/_truelend-theme.scss`<br>`frontend/src/environments/environment.ts`<br>`F/app.config.ts`<br>`F/app.routes.ts`<br>`F/app.component.ts`<br>`F/layout/shell/shell.component.ts`<br>`F/layout/toolbar/toolbar.component.ts`<br>`F/core/auth/session.service.ts`<br>`F/core/http/auth.interceptor.ts`<br>`F/core/http/correlation-id.interceptor.ts`<br>`F/core/http/error.interceptor.ts`<br>`F/core/http/api-error.ts`<br>`F/core/models/*.models.ts + enums.ts` (all 9 files)<br>`F/core/api/*-api.service.ts` (all 10 clients)<br>`F/shared/pipes/inr-money.pipe.ts`<br>`F/shared/pipes/mask-pan.pipe.ts`<br>`F/shared/pipes/mask-aadhaar.pipe.ts`<br>`F/shared/pipes/state-label.pipe.ts`<br>`F/shared/pipes/bucket-label.pipe.ts`<br>`F/shared/components/status-chip.component.ts`<br>`F/shared/components/error-alert.component.ts`<br>`F/shared/components/confirm-dialog.component.ts`<br>`F/shared/components/page-header.component.ts`<br>`F/shared/components/empty-state.component.ts`<br>`F/shared/components/decision-panel.component.ts`<br>`F/shared/components/document-checklist.component.ts`<br>`F/shared/components/repayment-form.component.ts`<br>`F/shared/validators/money.validators.ts`<br>`F/shared/util/decimal-string.ts`<br>`e2e/package.json`<br>`e2e/playwright.config.ts`<br>`e2e/fixtures/axe.ts` | - | *.spec.ts beside every pipe, interceptor, util, validator and shared component<br>`e2e/tests/stories/E1-S5.spec.ts` (shell axe at 360/1280) |

## Group B

| Story | Layer | Creates | Modifies | Tests |
|---|---|---|---|---|
| E1-S2 | Config | `S/config/__init__.py`<br>`S/config/settings.py`<br>`S/config/context.py`<br>`S/config/masking.py`<br>`S/config/logging_config.py`<br>`S/config/constants.py`<br>`backend/.env.example` | - | `T/unit/config/test_settings.py`<br>`T/unit/config/test_masking.py`<br>`T/unit/config/test_logging_config.py` |
| E3-S1 | Types | `S/types/policy_document.py`<br>`S/types/policy_validation.py` | - | `T/unit/types/test_policy_document.py`<br>`T/unit/types/test_policy_validation.py` |
| E7-S1 | Service | `S/service/__init__.py`<br>`S/service/emi_calculator.py`<br>`S/service/loan_figures.py`<br>`S/types/lending.py` | - | `T/unit/service/test_emi_calculator.py`<br>`T/unit/service/test_schedule_invariant.py` (hypothesis, 1000 cases)<br>`T/unit/service/test_loan_figures.py`<br>`T/architecture/test_calculator_no_float.py` |

## Group C

| Story | Layer | Creates | Modifies | Tests |
|---|---|---|---|---|
| E1-S3 | Repository | `S/repository/__init__.py`<br>`S/repository/database.py`<br>`S/repository/base.py`<br>`S/repository/ids.py`<br>`S/repository/models/__init__.py`<br>`S/repository/models/sequence.py`<br>`S/repository/adapters/__init__.py`<br>`backend/alembic.ini`<br>`backend/migrations/env.py`<br>`backend/migrations/script.py.mako`<br>`backend/migrations/versions/0001_identity_clock_sequences.py`<br>`backend/migrations/versions/0002_policy_audit.py`<br>`backend/migrations/versions/0003_applications.py`<br>`backend/migrations/versions/0004_loans_overrides.py`<br>`backend/migrations/manifest.sha256`<br>`backend/migrations/policy/__init__.py`<br>`S/service/bootstrap.py`<br>`S/service/startup/__init__.py`<br>`S/service/startup/s10_migrations.py` | `T/conftest.py` (engine + session fixtures) | `T/unit/repository/test_database.py`<br>`T/unit/repository/test_ids.py`<br>`T/unit/repository/test_base_money_column.py`<br>`T/architecture/test_migration_manifest.py`<br>`T/architecture/test_schema_parity.py`<br>`T/unit/service/test_bootstrap.py` |
| E5-S3 | Service | `S/service/rules_engine.py`<br>`S/types/underwriting.py` | - | `T/unit/service/test_rules_engine.py`<br>`T/architecture/test_rules_engine_no_literals.py` |

## Group D

| Story | Layer | Creates | Modifies | Tests |
|---|---|---|---|---|
| E1-S4 | API | `backend/src/main.py`<br>`S/api/__init__.py`<br>`S/api/app.py`<br>`S/api/middleware.py`<br>`S/api/error_handlers.py`<br>`S/api/dependencies.py`<br>`S/api/schemas/__init__.py`<br>`S/api/schemas/common.py`<br>`S/api/routers/__init__.py`<br>`S/api/routers/health.py` | `T/conftest.py` (TestClient fixture) | `T/api/test_health.py`<br>`T/api/test_correlation_id.py`<br>`T/api/test_error_envelope.py` |
| E2-S1 | Repository | `S/repository/models/identity.py`<br>`S/repository/user_repository.py`<br>`S/repository/session_token_repository.py`<br>`S/repository/identity_seed.py`<br>`backend/seed/users.json`<br>`S/types/identity.py`<br>`S/types/views/identity_views.py`<br>`S/service/startup/s20_identity_seed.py` | - | `T/unit/repository/test_user_repository.py`<br>`T/unit/repository/test_session_token_repository.py`<br>`T/unit/repository/test_identity_seed.py` |
| E2-S2 | Service | `S/repository/models/audit.py`<br>`S/repository/audit_log_repository.py`<br>`S/service/audit_service.py`<br>`S/types/views/audit_views.py` | - | `T/unit/repository/test_audit_log_repository.py`<br>`T/unit/service/test_audit_service.py` |
| E2-S3 | Service | `S/repository/models/clock.py`<br>`S/repository/clock_repository.py`<br>`S/service/clock_service.py`<br>`S/types/views/clock_views.py`<br>`S/service/startup/s40_clock_init.py` | - | `T/unit/service/test_clock_service.py`<br>`T/architecture/test_no_wall_clock.py` |
| E3-S2 | Repository | `S/repository/models/policy.py`<br>`S/repository/policy_version_repository.py`<br>`S/repository/policy_migration_runner.py`<br>`S/repository/policy_seed.py`<br>`backend/seed/policy-v1.json`<br>`backend/migrations/policy/README.md`<br>`S/types/views/policy_views.py`<br>`S/service/startup/s30_policy_seed.py` | - | `T/unit/repository/test_policy_version_repository.py`<br>`T/unit/repository/test_policy_seed.py`<br>`T/unit/repository/test_policy_migration_runner.py`<br>`T/fixtures/policy_migrations/p0001_example.py` |
| E5-S1 | Repository | `S/repository/models/application.py`<br>`S/repository/models/decision.py`<br>`S/repository/models/document.py`<br>`S/repository/application_repository.py`<br>`S/repository/scoring_repository.py`<br>`S/repository/decision_repository.py`<br>`S/repository/document_repository.py`<br>`S/repository/override_repository.py`<br>`S/service/application_state_service.py`<br>`S/types/views/application_views.py` | - | `T/factories/applications.py`<br>`T/unit/repository/test_application_repository.py`<br>`T/unit/repository/test_decision_repository.py`<br>`T/unit/repository/test_document_repository.py`<br>`T/unit/service/test_application_state_service.py` |
| E7-S2 | Repository | `S/repository/models/loan.py`<br>`S/repository/loan_repository.py`<br>`S/repository/schedule_repository.py`<br>`S/repository/disbursement_repository.py`<br>`S/repository/repayment_repository.py`<br>`S/types/views/loan_views.py`<br>`S/types/views/operations_views.py` | - | `T/factories/loans.py`<br>`T/unit/repository/test_loan_repository.py`<br>`T/unit/repository/test_schedule_repository.py` |

## Group E

| Story | Layer | Creates | Modifies | Tests |
|---|---|---|---|---|
| E2-S4 | API | `S/service/identity_service.py`<br>`S/api/schemas/auth.py`<br>`S/api/routers/auth.py`<br>`S/api/routers/business_date.py` | `S/api/dependencies.py` (current_actor, require_roles, page_params) | `T/api/conftest.py` (sign_in_as helper)<br>`T/unit/service/test_identity_service.py`<br>`T/api/test_auth.py`<br>`T/api/test_require_roles.py`<br>`T/api/test_business_date_read.py` |
| E3-S3 | Service | `S/service/policy_service.py` | - | `T/factories/policy.py`<br>`T/unit/service/test_policy_service.py` |
| E5-S2 | Service | `S/repository/adapters/bureau_stub.py`<br>`S/config/scoring_bands.py`<br>`S/service/scoring_service.py` | - | `T/unit/repository/test_bureau_stub.py`<br>`T/unit/service/test_scoring_service.py` |
| E8-S1 | Service | `S/service/delinquency_service.py`<br>`S/service/loan_query_service.py` | - | `T/unit/service/test_delinquency_service.py`<br>`T/unit/service/test_loan_query_service.py` |
| E8-S2 | Service | `S/service/disbursement_service.py`<br>`S/repository/adapters/disbursement_rail_stub.py` | - | `T/unit/service/test_disbursement_service.py`<br>`T/unit/repository/test_disbursement_rail_stub.py` |
| E10-S2 | Service | `S/service/portfolio_service.py` | - | `T/unit/service/test_portfolio_service.py` |

## Group F

| Story | Layer | Creates | Modifies | Tests |
|---|---|---|---|---|
| E2-S5 | UI | `F/features/sign-in/sign-in.page.ts`<br>`F/core/auth/auth.guard.ts`<br>`F/core/auth/role.guard.ts`<br>`F/core/auth/role-home.ts`<br>`F/core/state/business-date.store.ts`<br>`F/layout/nav/nav-items.ts`<br>`F/features/admin/admin-tabs.component.ts`<br>`F/features/applicant/apply/apply.routes.ts` (stub: routes = [])<br>`F/features/applicant/track/track.routes.ts` (stub: routes = [])<br>`F/features/applicant/repay/repay.routes.ts` (stub: routes = [])<br>`F/features/policy-editor/policy.routes.ts` (stub: routes = [])<br>`F/features/workbench/workbench.routes.ts` (stub: routes = [])<br>`F/features/operations/operations-home.routes.ts` (stub: routes = [])<br>`F/features/operations/disbursements.routes.ts` (stub: routes = [])<br>`F/features/admin/applications.routes.ts` (stub: routes = [])<br>`F/features/admin/portfolio.routes.ts` (stub: routes = [])<br>`F/features/admin/audit-log.routes.ts` (stub: routes = [])<br>`e2e/fixtures/auth.fixture.ts` | `F/app.routes.ts` (final route table + guards)<br>`F/core/auth/session.service.ts` (user, role signals)<br>`F/layout/toolbar/toolbar.component.ts` (user, role, business date, sign out)<br>`F/layout/shell/shell.component.ts` (role nav) | sign-in.page.spec.ts, auth.guard.spec.ts, role.guard.spec.ts, toolbar.component.spec.ts<br>`e2e/tests/stories/E2-S5.spec.ts` |
| E3-S4 | API | `S/service/catalogue_service.py`<br>`S/api/routers/catalogue.py` | - | `T/unit/service/test_catalogue_service.py`<br>`T/api/test_catalogue.py`<br>`T/acceptance/test_ac01_catalogue.py` |
| E4-S1 | API | `S/api/schemas/policy.py`<br>`S/api/routers/policies.py` | - | `T/api/test_policies.py` |
| E5-S4 | Service | `S/service/application_service.py`<br>`S/service/application_query_service.py` | `S/types/views/application_views.py` (detail-level helpers if needed) | `T/unit/service/test_application_service.py`<br>`T/unit/service/test_application_query_service.py`<br>`T/acceptance/test_ac02_checklist.py`<br>`T/acceptance/test_ac03_score_determinism.py`<br>`T/acceptance/test_ac04_decision.py`<br>`T/acceptance/test_ac05_policy_violation.py` |
| E6-S1 | Service | `S/service/document_service.py`<br>`S/service/underwriting_service.py`<br>`S/repository/adapters/document_store_stub.py` | - | `T/unit/service/test_document_service.py`<br>`T/unit/service/test_underwriting_service.py`<br>`T/acceptance/test_ac06_document_verification.py` |
| E8-S3 | Service | `S/service/repayment_service.py` | `S/types/lending.py` (Allocation) | `T/unit/service/test_repayment_service.py`<br>`T/acceptance/test_ac09_repayment_bucket.py` |
| E10-S1 | Service | `S/service/admin_service.py` | - | `T/unit/service/test_admin_service.py` |

## Group G

| Story | Layer | Creates | Modifies | Tests |
|---|---|---|---|---|
| E4-S2 | UI | `F/features/policy-editor/policy-editor.page.ts`<br>`F/features/policy-editor/policy-editor.store.ts`<br>`F/features/policy-editor/policy-validators.ts`<br>`F/features/policy-editor/product-form.factory.ts`<br>`F/features/policy-editor/product-panel.component.ts`<br>`F/features/policy-editor/required-documents-chips.component.ts` | `F/features/policy-editor/policy.routes.ts` | policy-validators.spec.ts, product-panel.component.spec.ts, policy-editor.store.spec.ts<br>`e2e/tests/stories/E4-S2.spec.ts` |
| E5-S5 | API | `S/api/schemas/applications.py`<br>`S/api/routers/applications.py` | - | `T/api/test_applications.py` |
| E6-S2 | API | `S/api/schemas/documents.py`<br>`S/api/schemas/underwriting.py`<br>`S/api/routers/documents.py`<br>`S/api/routers/underwriting.py` | - | `T/api/test_documents.py`<br>`T/api/test_underwriting_queue.py`<br>`T/api/test_underwriting_actions.py` |
| E7-S3 | Service | `S/service/loan_service.py` | - | `T/unit/service/test_loan_service.py`<br>`T/acceptance/test_ac07_schedule.py` |
| E8-S4 | API | `S/api/schemas/loans.py`<br>`S/api/schemas/operations.py`<br>`S/api/routers/repayments.py`<br>`S/api/routers/disbursements.py`<br>`S/api/routers/operations.py` | `S/api/routers/business_date.py` (POST /business-date/advance) | `T/api/test_disbursements.py`<br>`T/api/test_repayments.py`<br>`T/api/test_business_date_advance.py`<br>`T/api/test_eod.py`<br>`T/acceptance/test_ac08_disbursement.py` |
| E10-S3 | API | `S/api/schemas/admin.py`<br>`S/api/routers/admin.py` | - | `T/api/test_admin.py`<br>`T/acceptance/test_ac10_admin_override.py` |

## Group H

| Story | Layer | Creates | Modifies | Tests |
|---|---|---|---|---|
| E4-S4 | UI | `F/features/policy-editor/publish-dialog.component.ts`<br>`F/features/policy-editor/policy-history.page.ts`<br>`F/features/policy-editor/policy-version-view.page.ts` | `F/features/policy-editor/policy.routes.ts`<br>`F/features/policy-editor/policy-editor.page.ts`<br>`F/features/policy-editor/policy-editor.store.ts` (server 422 mapping) | publish-dialog.component.spec.ts, policy-history.page.spec.ts<br>`e2e/tests/stories/E4-S4.spec.ts` |
| E6-S3 | UI | `F/features/applicant/apply/apply.page.ts`<br>`F/features/applicant/apply/product-card.component.ts`<br>`F/features/applicant/apply/application-form.component.ts` | `F/features/applicant/apply/apply.routes.ts` | apply.page.spec.ts, application-form.component.spec.ts<br>`e2e/tests/stories/E6-S3.spec.ts` (360 px) |
| E6-S4 | UI | `F/features/applicant/track/track.page.ts`<br>`F/features/applicant/track/track-detail.page.ts`<br>`F/features/applicant/track/status-timeline.component.ts` | `F/features/applicant/track/track.routes.ts` | track.page.spec.ts, status-timeline.component.spec.ts<br>`e2e/tests/stories/E6-S4.spec.ts` (360 px) |
| E7-S4 | API | `S/api/routers/loans.py` | `S/api/routers/underwriting.py` (POST /applications/{id}/approve) | `T/api/test_loans.py`<br>`T/api/test_approve.py` |
| E9-S1 | UI | `F/features/operations/disbursements.page.ts`<br>`F/features/operations/disburse-dialog.component.ts` | `F/features/operations/disbursements.routes.ts` | disbursements.page.spec.ts, disburse-dialog.component.spec.ts<br>`e2e/tests/stories/E9-S1.spec.ts` |
| E10-S4 | UI | `F/features/admin/applications-list.page.ts`<br>`F/features/admin/override-dialog.component.ts` | `F/features/admin/applications.routes.ts` | applications-list.page.spec.ts, override-dialog.component.spec.ts<br>`e2e/tests/stories/E10-S4.spec.ts` |
| E10-S5 | UI | `F/features/admin/portfolio.page.ts`<br>`F/features/admin/audit-log.page.ts` | `F/features/admin/portfolio.routes.ts`<br>`F/features/admin/audit-log.routes.ts` | portfolio.page.spec.ts, audit-log.page.spec.ts<br>`e2e/tests/stories/E10-S5.spec.ts` |
| E11-S1 | Service | `backend/seed/scenarios.json`<br>`S/service/seed/__init__.py`<br>`S/service/seed/scenario_models.py`<br>`S/service/seed/seed_runner.py`<br>`S/service/seed/seed_actions.py`<br>`S/service/startup/s90_demo_seed.py` | - | `T/integration/test_seed_outcomes.py` (counts, >= 60% auto, outcomes per product)<br>`T/integration/test_seed_buckets.py`<br>`T/integration/test_seed_determinism.py` |

## Group I

| Story | Layer | Creates | Modifies | Tests |
|---|---|---|---|---|
| E4-S3 | UI | `F/features/policy-editor/reason-codes-table.component.ts`<br>`F/features/policy-editor/add-product-dialog.component.ts` | `F/features/policy-editor/policy-editor.page.ts` (Reason codes tab, Add product)<br>`F/features/policy-editor/policy-editor.store.ts`<br>`F/features/policy-editor/policy-validators.ts` (reason-code uniqueness, product-code uniqueness) | reason-codes-table.component.spec.ts, add-product-dialog.component.spec.ts<br>`e2e/tests/stories/E4-S3.spec.ts` |
| E7-S5 | UI | `F/features/workbench/queue.page.ts`<br>`F/features/workbench/application-review.page.ts`<br>`F/features/workbench/document-review-table.component.ts`<br>`F/features/workbench/reject-document-dialog.component.ts`<br>`F/features/workbench/reject-application-dialog.component.ts` | `F/features/workbench/workbench.routes.ts` | queue.page.spec.ts, application-review.page.spec.ts, dialogs *.spec.ts<br>`e2e/tests/stories/E7-S5.spec.ts` |
| E9-S2 | UI | `F/features/operations/operations-home.page.ts`<br>`F/features/operations/business-date-panel.component.ts`<br>`F/features/operations/eod-panel.component.ts`<br>`F/features/operations/loan-repayment-panel.component.ts` | `F/features/operations/operations-home.routes.ts` | operations-home.page.spec.ts, eod-panel.component.spec.ts<br>`e2e/tests/stories/E9-S2.spec.ts` |
| E9-S3 | UI | `F/features/applicant/repay/repay.page.ts`<br>`F/features/applicant/repay/loan-summary-card.component.ts`<br>`F/features/applicant/repay/schedule-table.component.ts` | `F/features/applicant/repay/repay.routes.ts` | repay.page.spec.ts, schedule-table.component.spec.ts<br>`e2e/tests/stories/E9-S3.spec.ts` (360 px) |
| E11-S2 | Config | `backend/Dockerfile`<br>`frontend/Dockerfile`<br>`frontend/nginx.conf`<br>`docker-compose.yml`<br>`scripts/ci/wait_for_health.sh` | `init.sh` (deps if missing, port checks, trap to stop children, health wait) | `T/integration/test_startup_health.py` (health < 1 s after startup log)<br>scripts/ci/test_init_sh.bats or shell smoke step in CI |
| E11-S3 | API | `T/architecture/test_layering.py`<br>`T/architecture/test_no_float_money.py`<br>`T/architecture/test_append_only.py`<br>`T/security/test_pii_logs.py`<br>`T/performance/test_p95.py`<br>`scripts/ci/quality_gate.py` | `.github/workflows/ci.yml` (quality-gate job)<br>`T/architecture/test_schema_parity.py` (strict: every migrated table has a model) | (the created files are the tests) |

## Group J

| Story | Layer | Creates | Modifies | Tests |
|---|---|---|---|---|
| E11-S4 | UI | `e2e/tests/journey-1-policy-change.spec.ts`<br>`e2e/tests/journey-2-loan-lifecycle.spec.ts`<br>`e2e/tests/journey-3-override.spec.ts`<br>`e2e/tests/journey-4-delinquency.spec.ts` | `.github/workflows/ci.yml` (e2e job) | (the created files are the tests) |

## Endpoint -> router -> service ownership

| Endpoint (api-contracts.md) | Router file | Service | Router story | Service story |
|---|---|---|---|---|
| EP-01 GET /health | `S/api/routers/health.py` | - | E1-S4 | - |
| EP-02..05 /auth/* | `S/api/routers/auth.py` | `identity_service.py` | E2-S4 | E2-S4 (repos E2-S1) |
| EP-06 GET /business-date | `S/api/routers/business_date.py` | `clock_service.py` | E2-S4 | E2-S3 |
| EP-07 POST /business-date/advance | `S/api/routers/business_date.py` | `clock_service.py` + `audit_service.py` | E8-S4 | E2-S3 |
| EP-08 POST /operations/eod | `S/api/routers/operations.py` | `delinquency_service.py` | E8-S4 | E8-S1 |
| EP-09 GET /catalogue | `S/api/routers/catalogue.py` | `catalogue_service.py` | E3-S4 | E3-S4 (policy E3-S3) |
| EP-10..14 /policies* | `S/api/routers/policies.py` | `policy_service.py` | E4-S1 | E3-S3 |
| EP-15..17 /applications | `S/api/routers/applications.py` | `application_service.py`, `application_query_service.py` | E5-S5 | E5-S4 |
| EP-18..20 documents | `S/api/routers/documents.py` | `document_service.py` | E6-S2 | E6-S1 |
| EP-21..23 queue, request-reupload, reject | `S/api/routers/underwriting.py` | `underwriting_service.py` | E6-S2 | E6-S1 |
| EP-24 approve | `S/api/routers/underwriting.py` | `loan_service.py` | E7-S4 | E7-S3 |
| EP-25..27 /loans, detail, schedule | `S/api/routers/loans.py` | `loan_query_service.py` | E7-S4 | E8-S1 |
| EP-28..29 /loans/{id}/repayments | `S/api/routers/repayments.py` | `repayment_service.py`, `loan_query_service.py` | E8-S4 | E8-S3 |
| EP-30..31 disbursements | `S/api/routers/disbursements.py` | `disbursement_service.py`, `loan_query_service.py` | E8-S4 | E8-S2 |
| EP-32..33 admin applications, override | `S/api/routers/admin.py` | `admin_service.py`, `application_query_service.py` | E10-S3 | E10-S1 |
| EP-34..35 portfolio, audit log | `S/api/routers/admin.py` | `portfolio_service.py` | E10-S3 | E10-S2 |

## Notes on non-obvious placements

- `S/service/application_state_service.py` is created by **E5-S1** (not E5-S4) because E6-S1 and E10-S1 transition application state in the same group as E5-S4.
- `S/repository/override_repository.py` and the `Override` model are created by **E5-S1** so the application detail view (E5-S4) can include `override` without waiting for E10-S1.
- `S/service/loan_query_service.py` is created by **E8-S1** because E8-S4 (Group G) needs loan read models before E7-S4 (Group H) exposes the loan GET endpoints.
- `S/service/loan_figures.py` (pure schedule-progress math) is created by **E7-S1** so delinquency (E8-S1), repayment (E8-S3), loan queries (E8-S1) and the portfolio (E10-S2) share one implementation.
- The pending-disbursement list (EP-30) is assembled in the router (E8-S4) from `loan_query_service`, not inside `disbursement_service` (E8-S2), to keep Group E files disjoint.
- `S/types/ports.py` declares all three adapter protocols up-front in **E1-S1**, because E5-S2 and E8-S2 (both Group E) implement different adapters.
- `.github/workflows/ci.yml` is created by **E1-S1** with backend and frontend jobs (frontend jobs gate their steps on `frontend/package.json`), so pull-request workflow runs start from the first PR.

