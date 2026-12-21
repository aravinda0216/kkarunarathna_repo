# TrueLend: Folder Structure

Produced by `/design` on 2026-12-12. Builder agents route from this tree and `component-map.md`. Every directory has a one-line annotation (`# ...`). Key files are listed so ownership is unambiguous; file-to-story ownership is in `component-map.md`.

Hard constraints the tree is built around:

- Backend layer directories are exactly `backend/src/{types,config,repository,service,api}/` (singular). The `check-architecture` hook keys on `/src/<layer>/` and on `from src.<layer>` imports. Always import with the `src.` prefix (`from src.types.money import Money`).
- Files < 300 lines, functions < 50 lines (hooks). The tree splits modules accordingly; if a file grows past 300 lines, split it inside the same directory.
- Tests mirror the source layers. pytest runs with `--import-mode=importlib`, so test folders need no `__init__.py`.
- **Parallel-safe ownership.** Stories in the same dependency group must never edit the same file. The tree therefore uses (a) auto-discovered routers (`api/routers/__init__.py` imports every module exposing `router`), (b) auto-discovered startup steps (`service/startup/sNN_*.py`, run in filename order), (c) auto-imported ORM models (`repository/models/__init__.py` uses `pkgutil`), and (d) read-model DTOs in `types/views/`, created by the Group-D story that owns the underlying table. The frontend's `core/models` and `core/api` clients are generated up-front in E1-S5 from `api-contracts.schema.json`.

```text
kkarunarathna_repo/                                  # repo root (GitHub repository)
├── .github/workflows/ci.yml                         # CI pipeline (deployment.md §3)
├── docker-compose.yml                               # optional containerised demo/staging run (backend + frontend, no DB service)
├── init.sh                                          # single-command local start (E11-S2)
├── CLAUDE.md, project-manifest.json, features.json  # harness files (unchanged by builders except features.json status)
├── docs/                                            # source business case (read-only)
├── specs/                                           # BRD, stories, design (this folder), test artefacts
├── scripts/                                         # repo-level helper scripts
│   └── ci/                                          # CI-only scripts
│       ├── quality_gate.py                          # coverage >= 80%, strict flags, function/file length gate (E11-S3 AC6)
│       └── wait_for_health.sh                       # poll /health for CI e2e job
├── e2e/                                             # Playwright end-to-end suite (E11-S4), runs against init.sh stack
│   ├── playwright.config.ts                         # baseURL :4200, projects: applicant-360px, staff-1280px
│   ├── package.json                                 # @playwright/test, @axe-core/playwright
│   ├── fixtures/                                    # shared Playwright fixtures
│   │   ├── auth.fixture.ts                          # signInAs(role) via the /sign-in screen
│   │   └── axe.ts                                   # expectNoSeriousA11yViolations(page)
│   └── tests/                                       # Playwright specs
│       ├── stories/                                 # per-UI-story behaviour + axe specs, one file per story (E1-S5.spec.ts ...)
│       ├── journey-1-policy-change.spec.ts
│       ├── journey-2-loan-lifecycle.spec.ts
│       ├── journey-3-override.spec.ts
│       └── journey-4-delinquency.spec.ts
├── backend/                                         # FastAPI service (Python 3.12, uv)
│   ├── pyproject.toml                               # deps, ruff, mypy --strict, pytest, coverage config
│   ├── uv.lock                                      # locked dependencies
│   ├── alembic.ini                                  # Alembic config (script_location = migrations)
│   ├── Dockerfile                                   # python:3.12-slim, uv sync, single-worker uvicorn
│   ├── .env.example                                 # documented env vars (no secrets)
│   ├── migrations/                                  # append-only schema history (G3)
│   │   ├── env.py                                   # uses the live connection passed by init_database()
│   │   ├── script.py.mako                           # revision template
│   │   ├── manifest.sha256                          # sha256 of every file in versions/ and policy/ (E1-S3 AC3)
│   │   ├── versions/                                # Alembic revisions (never edited after merge)
│   │   │   ├── 0001_identity_clock_sequences.py     # users, applicant_profiles, session_tokens, business_date, id_sequences
│   │   │   ├── 0002_policy_audit.py                 # policy_versions (+partial unique, triggers), audit_log (+triggers)
│   │   │   ├── 0003_applications.py                 # applications, state history, bureau_reports, credit_scores, decisions, documents
│   │   │   └── 0004_loans_overrides.py              # loans, instalments, instalment_payments, disbursements, repayments, overrides
│   │   └── policy/                                  # numbered append-only policy-document migrations (pNNNN_*.py); empty in v1 except README.md
│   ├── seed/                                        # seed DATA files loaded at startup (data, not code)
│   │   ├── policy-v1.json                           # exact content in data-models.md §4.1
│   │   ├── users.json                               # 6 users + 2 applicant profiles
│   │   └── scenarios.json                           # 20 seed applications + loan timeline (data-models.md §5.4-5.5)
│   ├── src/                                         # application package (import root `src`)
│   │   ├── __init__.py
│   │   ├── main.py                                  # `app = create_app()` uvicorn entry point
│   │   ├── types/                                   # Layer 1: pure domain vocabulary, no I/O
│   │   │   ├── __init__.py
│   │   │   ├── enums.py                             # Role, ApplicationState, DecisionOutcome, DocumentStatus, Bucket, LoanState, PolicyStatus, FundingSource, PaymentStatus, AuditAction
│   │   │   ├── money.py                             # Money/Rate Decimal types, MoneyStr/RateStr strict API annotations
│   │   │   ├── errors.py                            # DomainError hierarchy with stable codes
│   │   │   ├── state_machine.py                     # TRANSITIONS table + assert_transition()
│   │   │   ├── policy_document.py                   # PolicyDocument, Product, RequiredDocument, ReasonCode models
│   │   │   ├── policy_validation.py                 # BR-19 cross-field validation, REQUIRED_REASON_CODES
│   │   │   ├── identity.py                          # Actor (user_id, role, display_name)
│   │   │   ├── underwriting.py                      # BureauFlags, ScoreInputs, ScoreResult, DecisionResult
│   │   │   ├── lending.py                           # ScheduleLine, Allocation
│   │   │   ├── pagination.py                        # Page[T], PageParams
│   │   │   ├── ports.py                             # Protocols: BureauPort, DocumentStorePort, DisbursementRailPort
│   │   │   └── views/                               # read-model DTOs (Pydantic) returned by services and served as API responses
│   │   │       ├── __init__.py
│   │   │       ├── identity_views.py                # UserView, ApplicantProfileView, MeView
│   │   │       ├── audit_views.py                   # AuditEntryView
│   │   │       ├── clock_views.py                   # BusinessDateView
│   │   │       ├── policy_views.py                  # PolicyVersionSummary/Detail, CatalogueProduct, Catalogue
│   │   │       ├── application_views.py             # ApplicationSummary/Detail, DecisionView, DocumentView, TimelineEntry, OverrideView, DocumentCounts
│   │   │       ├── loan_views.py                    # LoanSummary/Detail, InstalmentView, ScheduleView, DisbursementView, RepaymentView, RepaymentResult, DisbursementResult
│   │   │       └── operations_views.py              # EodResult, BucketChange, PortfolioView, aggregates
│   │   ├── config/                                  # Layer 2: settings, logging, masking, constants
│   │   │   ├── __init__.py
│   │   │   ├── settings.py                          # Settings (APP_ENV, AUTH_MODE, LOG_LEVEL, CORS_ORIGINS, SEED_DEMO_DATA, SEED_DIR, SESSION_*)
│   │   │   ├── context.py                           # correlation_id_var ContextVar + accessors
│   │   │   ├── masking.py                           # mask_pan, mask_aadhaar, mask_pii(text|dict)
│   │   │   ├── logging_config.py                    # JsonFormatter, PiiRedactionFilter, configure_logging()
│   │   │   ├── scoring_bands.py                     # income/age bands, flag penalties (data-models.md §5.2)
│   │   │   └── constants.py                         # ID prefixes, upload limits/content types, pagination defaults, funding sources
│   │   ├── repository/                              # Layer 3: persistence, seed loaders, external stubs
│   │   │   ├── __init__.py
│   │   │   ├── database.py                          # engine (StaticPool), SessionLocal, get_session(), init_database()
│   │   │   ├── base.py                              # DeclarativeBase, MoneyColumn/RateColumn, AppendOnlyMixin
│   │   │   ├── ids.py                               # IdSequenceRepository.next_id(prefix)
│   │   │   ├── models/                              # SQLAlchemy ORM models (one file per aggregate)
│   │   │   │   ├── __init__.py                      # pkgutil auto-import of every model module so Base.metadata is complete
│   │   │   │   ├── sequence.py                      # IdSequence
│   │   │   │   ├── identity.py                      # User, ApplicantProfile, SessionToken
│   │   │   │   ├── clock.py                         # BusinessDateRow
│   │   │   │   ├── audit.py                         # AuditLogEntry
│   │   │   │   ├── policy.py                        # PolicyVersionRow
│   │   │   │   ├── application.py                   # Application, ApplicationStateHistory, BureauReport, CreditScore
│   │   │   │   ├── decision.py                      # Decision, Override
│   │   │   │   ├── document.py                      # Document
│   │   │   │   └── loan.py                          # Loan, Instalment, InstalmentPayment, Disbursement, Repayment
│   │   │   ├── user_repository.py                   # users + applicant profiles
│   │   │   ├── session_token_repository.py          # issue / resolve / revoke
│   │   │   ├── clock_repository.py                  # business_date singleton get/save
│   │   │   ├── audit_log_repository.py              # add + query only
│   │   │   ├── policy_version_repository.py         # add, get, get_active, list_all, supersede_active_and_add
│   │   │   ├── policy_migration_runner.py           # loads migrations/policy/pNNNN_*.py, applies pending upgrades
│   │   │   ├── application_repository.py            # applications + state history
│   │   │   ├── scoring_repository.py                # bureau_reports + credit_scores
│   │   │   ├── decision_repository.py               # add + list_for_application only
│   │   │   ├── document_repository.py               # create_checklist, update_status, counts
│   │   │   ├── override_repository.py               # overrides
│   │   │   ├── loan_repository.py                   # loans list/filter/update balances
│   │   │   ├── schedule_repository.py               # add_schedule, list_instalments, unpaid_instalments, payments
│   │   │   ├── disbursement_repository.py           # disbursements (unique per loan)
│   │   │   ├── repayment_repository.py              # repayments
│   │   │   ├── identity_seed.py                     # load users.json (users + applicant profiles)
│   │   │   ├── policy_seed.py                       # load policy-v1.json as version 1
│   │   │   └── adapters/                            # stubbed external integrations (BRD §10)
│   │   │       ├── __init__.py
│   │   │       ├── bureau_stub.py                   # BureauStub.lookup(pan) via sha256 bytes
│   │   │       ├── document_store_stub.py           # measure size, discard content
│   │   │       └── disbursement_rail_stub.py        # synthetic reference NEFT-STUB-000123
│   │   ├── service/                                 # Layer 4: business logic (only clock_service may read the wall clock)
│   │   │   ├── __init__.py
│   │   │   ├── clock_service.py                     # business date, advance, record_eod_run, initialise, now_utc
│   │   │   ├── audit_service.py                     # record / query with masking + correlation id
│   │   │   ├── identity_service.py                  # users, sign-in, resolve, sign-out, profile
│   │   │   ├── policy_service.py                    # active, version, validate, publish, history
│   │   │   ├── catalogue_service.py                 # catalogue view from active policy
│   │   │   ├── rules_engine.py                      # check_income, hard_rules, decide, checklist (no product literals)
│   │   │   ├── scoring_service.py                   # deterministic score stub
│   │   │   ├── application_state_service.py         # transition() via state machine table + history
│   │   │   ├── application_service.py               # intake orchestration (submit)
│   │   │   ├── application_query_service.py         # summary/detail views, role redaction, list filters
│   │   │   ├── document_service.py                  # upload stub, verify, reject, auto DOCS_VERIFIED, resume
│   │   │   ├── underwriting_service.py              # queue, request_reupload, reject_application
│   │   │   ├── emi_calculator.py                    # pure Decimal emi() + build_schedule()
│   │   │   ├── loan_figures.py                      # pure schedule-progress math: settled, outstanding_interest, total_overdue, next_due, oldest_overdue_due_date
│   │   │   ├── loan_service.py                      # approve() -> loan + schedule + decision
│   │   │   ├── loan_query_service.py                # loan views, schedule progress, next due, overdue, payoff
│   │   │   ├── disbursement_service.py              # single full release
│   │   │   ├── repayment_service.py                 # allocation, closure
│   │   │   ├── delinquency_service.py               # dpd, bucket_for, recalculate, run_eod
│   │   │   ├── admin_service.py                     # list_applications, override
│   │   │   ├── portfolio_service.py                 # portfolio aggregates, audit log query
│   │   │   ├── bootstrap.py                         # runs service/startup/ steps in filename order (system-design.md §7.4)
│   │   │   ├── startup/                             # one module per startup step, each exposing run(session, settings)
│   │   │   │   ├── __init__.py
│   │   │   │   ├── s10_migrations.py                # init_database()
│   │   │   │   ├── s20_identity_seed.py             # users + profiles
│   │   │   │   ├── s30_policy_seed.py               # policy v1 + pending policy migrations
│   │   │   │   ├── s40_clock_init.py                # business date = today, last EOD null
│   │   │   │   └── s90_demo_seed.py                 # scenario replay + startup EOD (skipped if SEED_DEMO_DATA=false)
│   │   │   └── seed/                                # demo seed runner (E11-S1)
│   │   │       ├── __init__.py
│   │   │       ├── scenario_models.py               # Pydantic models for scenarios.json
│   │   │       ├── seed_runner.py                   # timeline replay through services, clock rewind/advance
│   │   │       └── seed_actions.py                  # per-event helpers (submit, upload, verify, approve, disburse, pay)
│   │   └── api/                                     # Layer 5: HTTP boundary
│   │       ├── __init__.py
│   │       ├── app.py                               # create_app(): lifespan(bootstrap), middleware, handlers, routers
│   │       ├── middleware.py                        # CorrelationIdMiddleware, access log
│   │       ├── error_handlers.py                    # domain error -> envelope mapping, 500 handler
│   │       ├── dependencies.py                      # get_session, current_actor, require_roles, page_params
│   │       ├── schemas/                             # request bodies + API-only responses (read models come from types/views)
│   │       │   ├── __init__.py
│   │       │   ├── common.py                        # ErrorBody, PageOut[T]
│   │       │   ├── auth.py                          # SignInRequest, SignInResponse
│   │       │   ├── policy.py                        # PolicyValidateRequest, PolicyValidationResult, PolicyPublishRequest
│   │       │   ├── applications.py                  # ApplicationCreateRequest
│   │       │   ├── documents.py                     # RejectDocumentRequest, upload form handling
│   │       │   ├── underwriting.py                  # RejectApplicationRequest, RequestReuploadRequest, ApplicationStateResult
│   │       │   ├── loans.py                         # RepaymentRequest, DisburseRequest
│   │       │   ├── operations.py                    # AdvanceBusinessDateRequest
│   │       │   └── admin.py                         # OverrideRequest, OverrideResult
│   │       └── routers/                             # one router per resource group, prefix /api/v1
│   │           ├── __init__.py                      # include_all(app): auto-discovers sibling modules exposing `router`
│   │           ├── health.py                        # GET /health
│   │           ├── auth.py                          # /auth/users, /auth/sign-in, /auth/sign-out, /auth/me
│   │           ├── business_date.py                 # /business-date, /business-date/advance
│   │           ├── catalogue.py                     # /catalogue
│   │           ├── policies.py                      # /policies, /policies/active, /policies/validate, /policies/{version}
│   │           ├── applications.py                  # POST/GET /applications, GET /applications/{id}
│   │           ├── documents.py                     # .../documents/{document_id}/upload|verify|reject
│   │           ├── underwriting.py                  # /underwriting/queue, request-reupload, reject, approve
│   │           ├── loans.py                         # GET /loans, /loans/{id}, /loans/{id}/schedule
│   │           ├── repayments.py                    # GET/POST /loans/{id}/repayments
│   │           ├── disbursements.py                 # /disbursements/pending, /loans/{id}/disburse
│   │           ├── operations.py                    # /operations/eod
│   │           └── admin.py                         # /admin/applications, override, portfolio, audit-log
│   └── tests/                                       # pytest suite (mirrors layers)
│       ├── conftest.py                              # root fixtures only: engine/session (E1-S3), TestClient (E1-S4)
│       ├── factories/                               # test data builders, one module per area
│       │   ├── policy.py                            # policy documents / versions (E3-S3)
│       │   ├── applications.py                      # applications, documents, decisions (E5-S1)
│       │   └── loans.py                             # loans, schedules, payments (E7-S2)
│       ├── fixtures/                                # static test data
│       │   └── policy_migrations/                   # sample pNNNN migration used by the runner test
│       ├── unit/                                    # fast isolated tests
│       │   ├── types/                               # enums, money, state machine, policy validation
│       │   ├── config/                              # settings, masking, logging filter
│       │   ├── repository/                          # repositories, seed loaders, adapters
│       │   └── service/                             # services incl. rules engine, scoring, EMI, allocation, EOD
│       ├── api/                                     # TestClient tests per router (status codes, roles, envelopes); conftest.py with sign-in helpers (E2-S4)
│       ├── acceptance/                              # AC-01..AC-10 tagged tests (pytest -m ac01 ...)
│       ├── integration/                             # full-startup tests: seed outcomes/buckets/determinism (E11-S1), startup health (E11-S2)
│       ├── architecture/                            # NFR-08 executable rules
│       │   ├── test_layering.py                     # import-direction scan (E11-S3 AC1)
│       │   ├── test_no_float_money.py               # no float money in models/schemas (E11-S3 AC2)
│       │   ├── test_append_only.py                  # AO tables reject update/delete (E11-S3 AC4)
│       │   ├── test_migration_manifest.py           # hash manifest (E1-S3 AC3)
│       │   ├── test_schema_parity.py                # migrations == ORM metadata
│       │   ├── test_no_wall_clock.py                # only clock_service reads the clock (E2-S3 AC4)
│       │   ├── test_rules_engine_no_literals.py     # no product codes in rules engine (E5-S3 AC5)
│       │   └── test_calculator_no_float.py          # AST scan of emi_calculator (E7-S1 AC5)
│       ├── security/                                # PII log scan (E11-S3 AC3)
│       └── performance/                             # p95 latency (E11-S3 AC5)
└── frontend/                                        # Angular 21 SPA (npm)
    ├── angular.json                                 # build/serve config, proxy, budgets
    ├── package.json                                 # Angular, Material, vitest, eslint
    ├── tsconfig.json, tsconfig.app.json, tsconfig.spec.json   # strict: true everywhere
    ├── vitest.config.ts                             # unit test runner + coverage thresholds
    ├── eslint.config.js                             # angular-eslint, no-explicit-any, ban parseFloat/Number on money
    ├── proxy.conf.json                              # /api and /health -> http://localhost:8000
    ├── Dockerfile                                   # build + nginx static serve (staging profile)
    ├── nginx.conf                                   # SPA fallback + /api reverse proxy
    └── src/                                         # application source
        ├── main.ts                                  # bootstrapApplication(AppComponent, appConfig)
        ├── index.html                               # lang="en", viewport meta
        ├── styles.scss                              # global styles, .table-scroll, focus styles
        ├── theme/                                   # Material theming
        │   └── _truelend-theme.scss                 # neutral banking palette, AA contrast
        ├── environments/                            # build-time config
        │   └── environment.ts                       # apiBaseUrl ('' -> same origin via proxy)
        └── app/                                     # root of the Angular app
            ├── app.config.ts                        # providers: router, http + interceptors, animations
            ├── app.routes.ts                        # top-level route table: every lazy feature routes file + guards (final form by E2-S5)
            ├── app.component.ts                     # root component hosting the shell
            ├── core/                                # singletons: session, http, API clients, models
            │   ├── auth/                            # identity + guards
            │   │   ├── session.service.ts           # token/user signals, sessionStorage persistence
            │   │   ├── auth.guard.ts                # authGuard
            │   │   ├── role.guard.ts                # roleGuard(...roles)
            │   │   └── role-home.ts                 # ROLE_HOME map
            │   ├── http/                            # functional interceptors + error model
            │   │   ├── auth.interceptor.ts          # bearer token, 401 -> /sign-in
            │   │   ├── correlation-id.interceptor.ts# X-Correlation-ID per request
            │   │   ├── error.interceptor.ts         # envelope -> ApiError
            │   │   └── api-error.ts                 # ApiError type + helpers (fieldErrors, reasonCodes)
            │   ├── models/                          # TS interfaces mirroring api-contracts.schema.json
            │   │   ├── enums.ts                     # string-union types for all enums + label maps
            │   │   ├── common.models.ts             # Page<T>, Money (= string), ErrorBody
            │   │   ├── auth.models.ts
            │   │   ├── policy.models.ts
            │   │   ├── catalogue.models.ts
            │   │   ├── application.models.ts
            │   │   ├── loan.models.ts
            │   │   ├── operations.models.ts
            │   │   └── admin.models.ts
            │   ├── api/                             # typed HttpClient wrappers, one per resource group
            │   │   ├── auth-api.service.ts
            │   │   ├── business-date-api.service.ts
            │   │   ├── catalogue-api.service.ts
            │   │   ├── policy-api.service.ts
            │   │   ├── applications-api.service.ts
            │   │   ├── documents-api.service.ts
            │   │   ├── underwriting-api.service.ts
            │   │   ├── loans-api.service.ts
            │   │   ├── operations-api.service.ts
            │   │   └── admin-api.service.ts
            │   └── state/                           # app-wide signal stores
            │       └── business-date.store.ts       # current business date signal
            ├── layout/                              # chrome around routed pages
            │   ├── shell/                           # toolbar + nav + <main> router outlet
            │   │   └── shell.component.ts
            │   ├── toolbar/                         # title, user, role, business date, sign out
            │   │   └── toolbar.component.ts
            │   └── nav/                             # role-filtered nav items
            │       └── nav-items.ts
            ├── shared/                              # reusable, stateless building blocks
            │   ├── pipes/                           # formatting pipes
            │   │   ├── inr-money.pipe.ts
            │   │   ├── mask-pan.pipe.ts
            │   │   ├── mask-aadhaar.pipe.ts
            │   │   ├── state-label.pipe.ts
            │   │   └── bucket-label.pipe.ts
            │   ├── components/                      # presentational components (inputs/outputs only, no API calls)
            │   │   ├── status-chip.component.ts     # text + icon status (not colour only)
            │   │   ├── error-alert.component.ts     # role="alert" error region
            │   │   ├── confirm-dialog.component.ts
            │   │   ├── page-header.component.ts
            │   │   ├── empty-state.component.ts
            │   │   ├── decision-panel.component.ts  # outcome + customer messages (used by apply + track)
            │   │   ├── document-checklist.component.ts  # document rows with status + upload/re-upload output (apply + track)
            │   │   └── repayment-form.component.ts  # amount input + validation, emits amount (repay + operations)
            │   ├── validators/                      # reusable form validators
            │   │   └── money.validators.ts          # decimal-string, >0, max 2 dp, within range
            │   └── util/                            # pure helpers
            │       └── decimal-string.ts            # BigInt paise compare/add (no floats)
            └── features/                            # lazy-loaded role features
                ├── sign-in/                         # stub identity picker (E2-S5)
                │   └── sign-in.page.ts
                ├── applicant/                       # APPLICANT routes: /apply, /track, /repay (one lazy routes file per area)
                │   ├── apply/                       # E6-S3
                │   │   ├── apply.routes.ts
                │   │   ├── apply.page.ts
                │   │   ├── product-card.component.ts
                │   │   └── application-form.component.ts
                │   ├── track/                       # E6-S4
                │   │   ├── track.routes.ts
                │   │   ├── track.page.ts
                │   │   ├── track-detail.page.ts
                │   │   └── status-timeline.component.ts
                │   └── repay/                       # E9-S3
                │       ├── repay.routes.ts
                │       ├── repay.page.ts
                │       ├── loan-summary-card.component.ts
                │       └── schedule-table.component.ts
                ├── policy-editor/                   # POLICY_MANAGER routes: /policy, /policy/history, /policy/versions/:version
                │   ├── policy.routes.ts
                │   ├── policy-editor.page.ts        # tabs: Products, Reason codes
                │   ├── policy-editor.store.ts       # draft document, validation errors (signals)
                │   ├── policy-validators.ts         # BR-19 mirror validators + messages
                │   ├── product-form.factory.ts      # typed FormGroup per product
                │   ├── product-panel.component.ts   # expansion panel with threshold fields
                │   ├── required-documents-chips.component.ts
                │   ├── reason-codes-table.component.ts      # E4-S3
                │   ├── add-product-dialog.component.ts      # E4-S3
                │   ├── publish-dialog.component.ts          # E4-S4
                │   ├── policy-history.page.ts               # E4-S4
                │   └── policy-version-view.page.ts          # E4-S4 read-only
                ├── workbench/                       # UNDERWRITER routes: /workbench, /workbench/:applicationId (E7-S5)
                │   ├── workbench.routes.ts
                │   ├── queue.page.ts
                │   ├── application-review.page.ts
                │   ├── document-review-table.component.ts
                │   ├── reject-document-dialog.component.ts
                │   └── reject-application-dialog.component.ts
                ├── operations/                      # OPERATIONS routes: /operations, /operations/disbursements
                │   ├── operations-home.routes.ts    # E9-S2
                │   ├── disbursements.routes.ts      # E9-S1
                │   ├── operations-home.page.ts      # E9-S2
                │   ├── business-date-panel.component.ts
                │   ├── eod-panel.component.ts
                │   ├── loan-repayment-panel.component.ts
                │   ├── disbursements.page.ts        # E9-S1
                │   └── disburse-dialog.component.ts
                └── admin/                           # ADMIN routes: /admin, /admin/portfolio, /admin/audit-log
                    ├── admin-tabs.component.ts      # static tab nav for the three admin views (E2-S5)
                    ├── applications.routes.ts       # E10-S4
                    ├── portfolio.routes.ts          # E10-S5
                    ├── audit-log.routes.ts          # E10-S5
                    ├── applications-list.page.ts    # E10-S4
                    ├── override-dialog.component.ts # E10-S4
                    ├── portfolio.page.ts            # E10-S5
                    └── audit-log.page.ts            # E10-S5
```

Unit tests for the frontend sit beside the code as `*.spec.ts` (vitest). Component templates and styles may be inline or `*.html`/`*.scss` siblings; both count toward the 300-line limit per file.
