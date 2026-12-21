# TrueLend: System Design

Source: `specs/brd/brd.md` v1.0, `specs/stories/` (48 stories, E1-E11), `.claude/architecture.md`. Produced by `/design` on 2026-12-12.

Companion documents: `api-contracts.md` (+ `.schema.json`), `data-models.md` (+ `.schema.json`), `folder-structure.md`, `component-map.md`, `deployment.md`.

---

## 1. Purpose and shape

TrueLend is a demo loan-origination platform for a fictional bank. It runs as **two local processes**:

- a **FastAPI modular monolith** (Python 3.12) on `:8000` holding all business logic and an **in-memory SQLite** database, and
- an **Angular 21 SPA** on `:4200` (dev server) that talks to it over REST/JSON.

Product rules (eligibility thresholds, rates, tenures, score cut-offs, document checklists, reason codes) are **data**: an immutable, versioned policy document in an append-only table. Services evaluate that data with a fixed set of typed rule evaluators. No service contains a product-specific `if`.

Design goals, in priority order: correctness of money and decisions (Decimal, deterministic, append-only history), traceability (policy version + reason codes + audit on everything), configurability without code (G1), and simplicity at demo scale (20-hour time box).

---

## 2. Topology

```mermaid
flowchart LR
  subgraph Browser
    SPA["Angular 21 SPA<br/>standalone components + signals<br/>Material neutral theme"]
  end
  subgraph Host["Developer machine / CI runner"]
    NG["ng serve :4200<br/>proxy /api, /health -> :8000"]
    subgraph API["uvicorn :8000 (single process, single worker)"]
      MW["Middleware: correlation id, CORS,<br/>JSON logging, error mapping"]
      R["Routers /api/v1/*"]
      SVC["Services (rules engine, intake,<br/>documents, loans, delinquency, admin)"]
      REPO["Repositories + stub adapters<br/>(bureau, document store, rails)"]
      DB[("SQLite :memory:<br/>StaticPool, one connection")]
    end
  end
  SPA -- "HTTPS-less local REST/JSON<br/>Bearer token, X-Correlation-ID" --> NG
  NG --> MW --> R --> SVC --> REPO --> DB
```

- **One worker is mandatory.** The database lives in process memory; a second uvicorn worker would get its own empty DB. `init.sh`, the Dockerfile and CI all start uvicorn without `--workers`.
- In dev the Angular dev server proxies `/api` and `/health` to `:8000` (`frontend/proxy.conf.json`), so the browser sees one origin. CORS (`CORS_ORIGINS`, default `http://localhost:4200`) is configured anyway for direct calls and Playwright.
- Nothing else runs: no external DB, cache, queue, scheduler or object store. Bureau, document storage and disbursement rails are in-process stubs.

---

## 3. Backend components

### 3.1 Layers and directories

The hook `.claude/hooks/check-architecture.js` derives the layer from the path segment `backend/src/<layer>/` and blocks `from src.<higher_layer>` imports. Layer directories are therefore singular and fixed:

| Layer (rank) | Directory | Contains | May import |
|---|---|---|---|
| Types (1) | `backend/src/types/` | Enums, `Money`/`Rate`, domain errors, state-machine table, policy-document Pydantic models + BR-19 validation, domain value objects (`Actor`, `BureauFlags`, `ScoreResult`, `DecisionResult`, `ScheduleLine`, `Allocation`, `Page[T]`), adapter `Protocol`s, and `views/` read-model DTOs (Pydantic) whose fields match `api-contracts.schema.json` | stdlib, pydantic |
| Config (2) | `backend/src/config/` | `Settings`, JSON logging + PII redaction filter, maskers, request-context `ContextVar`s (correlation id), constants (scoring bands, upload limits, id prefixes, pagination defaults) | types |
| Repository (3) | `backend/src/repository/` | SQLAlchemy engine/session, ORM models, Alembic runner, repositories, seed loaders (policy v1, users), **external stub adapters** (`adapters/bureau_stub.py`, `document_store_stub.py`, `disbursement_rail_stub.py`) | types, config |
| Service (4) | `backend/src/service/` | Business logic and orchestration: clock, audit, identity, policy, rules engine, scoring, application intake + state service, documents, underwriting, EMI calculator, loans, disbursement, repayment, delinquency/EOD, admin, portfolio, bootstrap, seed runner | types, config, repository |
| API (5) | `backend/src/api/` | FastAPI app factory, middleware, exception handlers, dependencies (`get_session`, `current_actor`, `require_roles`), auto-discovered routers, request-body schemas (responses reuse `types/views`) | all lower |
| UI (6) | `frontend/` | Angular SPA (separate codebase; talks to the API over HTTP only) | API over HTTP |

`backend/src/main.py` (outside the layer folders) only does `app = create_app()`; it is the uvicorn entry point named in `project-manifest.json`.

External stubs live in the Repository layer because BRD §10 puts integrations "behind repository/adapter interfaces" and `.claude/architecture.md` lists "external data sources" under Repository. Each adapter has a `Protocol` in `src/types/ports.py` so services depend on the protocol, not the stub.

### 3.2 Service catalogue

| Service module (`backend/src/service/`) | Responsibility | Key collaborators |
|---|---|---|
| `clock_service.py` | Business-date singleton: `today()`, `advance(days)`, `record_eod_run()`, internal `initialise(date)` for startup/seed. The **only** module allowed to call `date.today()`/`datetime.now()` (E2-S3 AC4) | `ClockRepository` |
| `audit_service.py` | `record(...)`, `query(...)`; masks summary/changes; stamps correlation id and business date | `AuditLogRepository`, `config.masking`, `config.context` |
| `identity_service.py` | List users, sign in (issue token), resolve token, sign out, current profile | `UserRepository`, `SessionTokenRepository` |
| `policy_service.py` | `get_active`, `get_version`, `validate`, `publish` (single transaction), `list_history` | `PolicyVersionRepository`, `AuditService` |
| `catalogue_service.py` | Builds catalogue view from the active policy | `PolicyService` |
| `rules_engine.py` | Pure functions over a `Product`: `check_income`, `hard_rules`, `decide`, `checklist`. No product literals (architecture test) | types only |
| `scoring_service.py` | `score(age, income, flags) -> ScoreResult` using `config/scoring_bands.py` | `BureauPort` |
| `application_state_service.py` | `transition(app, to_state, actor)`: asserts via the state-machine table, writes history row | `ApplicationRepository`, `StateHistoryRepository` |
| `application_service.py` | Intake orchestration (E5-S4) | policy, rules engine, scoring, bureau, repositories, audit |
| `application_query_service.py` | Builds summary/detail views with role redaction; list/filter | repositories, policy (reason-code texts) |
| `document_service.py` | Upload stub, verify, reject; auto `DOCS_VERIFIED`; re-upload resume | `DocumentRepository`, `DocumentStorePort`, state service, audit |
| `underwriting_service.py` | Queue, `request_reupload`, `reject_application` | repositories, state service, policy, audit |
| `emi_calculator.py` | Pure Decimal `emi()` and `build_schedule()` (E7-S1) | types only |
| `loan_figures.py` | Pure schedule-progress math shared by loan queries, repayment, delinquency and portfolio: `is_settled` (component-wise, data-models 3.16 / AMD-002), `outstanding_interest`, `total_overdue`, `next_due_date`, `oldest_overdue_due_date` (E7-S1) | types only |
| `loan_service.py` | `approve()` -> loan + schedule + decision (E7-S3) | calculator, clock, policy, repositories, audit |
| `loan_query_service.py` | Loan summary/detail, schedule view with payment progress, `next_due_date`, `total_overdue`, `payoff_amount` | repositories, clock |
| `disbursement_service.py` | Single full release (E8-S2) | `DisbursementRailPort`, repositories, state service, audit |
| `repayment_service.py` | Allocation, bucket recalculation, closure (E8-S3) | repositories, delinquency, clock, audit |
| `delinquency_service.py` | `dpd`, `bucket_for`, `recalculate(loan)`, `run_eod(actor)` (E8-S1) | repositories, clock, audit |
| `admin_service.py` | Filtered list, `override()` (E10-S1) | repositories, state service, policy, audit |
| `portfolio_service.py` | Portfolio aggregates, audit-log query (E10-S2) | repositories, clock |
| `bootstrap.py` + `startup/` | Startup sequence (§7.4): runs `startup/sNN_*.py` modules in filename order | everything above |
| `seed/` | Seed scenario runner (E11-S1), interprets `backend/seed/scenarios.json` | services |

### 3.3 Cross-cutting concerns

| Concern | Design |
|---|---|
| Correlation id | `CorrelationIdMiddleware` (API) reads/creates `X-Correlation-ID`, stores it in `config.context.correlation_id_var` (a `ContextVar`), sets the response header. The JSON log formatter and `AuditService` read the same `ContextVar`. |
| Logging | `config/logging_config.py`: one-line JSON (`timestamp`, `level`, `logger`, `message`, `correlation_id`, plus `extra`). `PiiRedactionFilter` replaces PAN/Aadhaar regex matches with masked forms and drops keys `pan`, `aadhaar`, `file_content`. Request access log records method, path template, status, duration only (no bodies). |
| Authentication | `api/dependencies.py`: `current_actor` parses `Authorization: Bearer`, hashes the token, resolves via `IdentityService`; returns an `Actor(user_id, role, display_name)` (types). `require_roles(*roles)` wraps it and raises `ForbiddenError`. Ownership checks happen in services (`actor.role == APPLICANT and resource.applicant_id != actor.user_id` -> `NotFoundError`). |
| Errors | Domain errors in `types/errors.py` carry a stable `code`; `api/error_handlers.py` maps them to the envelope (`api-contracts.md` §1.4). `RequestValidationError` -> 422 `VALIDATION_ERROR` with `details.errors[{field, message}]` (no input echo, so no PII in error bodies). Catch-all -> 500 `INTERNAL_ERROR`. |
| Money | `types/money.py` `Money` (Decimal, quantize 2 dp, ROUND_HALF_UP, `TypeError` on float). API request fields use a strict `MoneyStr` annotated type (`str` + regex, `strict=True`) so JSON numbers fail. Responses serialise via `Money.__str__` -> `"1500000.00"`. ORM `MoneyColumn` = `Numeric(14,2, asdecimal=True)` with a bind guard. |
| Transactions | One SQLAlchemy session per request (`get_session` commits on success, rolls back on exception, E1-S3 AC4). Services never commit; multi-step operations (publish, intake, approve, repayment) are therefore atomic. |
| Time | All business logic takes the business date from `ClockService`. `*_at` timestamps come from a `Clock.now_utc()` helper inside `clock_service.py` too. |

---

## 4. Frontend components

| Area | Design |
|---|---|
| App style | Angular 21 standalone components, `provideRouter` with lazy `loadChildren` per role feature, `provideHttpClient(withInterceptors([...]))`, `provideAnimationsAsync`, Angular Material + CDK. No NgModules, no NgRx. |
| State | Signals. `SessionService` (token + current user + role as signals, token persisted in `sessionStorage`), `BusinessDateStore` (signal refreshed after advance/EOD), feature-local stores as injectable classes with `signal`/`computed` (e.g. `PolicyEditorStore` holds the draft document and server validation errors). HTTP via typed `*ApiService` classes returning `Observable`, converted with `toSignal` or `firstValueFrom` in components. |
| Routing | `/sign-in`; `/apply`, `/track`, `/track/:applicationId`, `/repay` (APPLICANT); `/policy`, `/policy/history`, `/policy/versions/:version` (POLICY_MANAGER); `/workbench`, `/workbench/:applicationId` (UNDERWRITER); `/operations`, `/operations/disbursements` (OPERATIONS); `/admin`, `/admin/portfolio`, `/admin/audit-log` (ADMIN). `''` redirects to the role home or `/sign-in`. |
| Guards | Functional `authGuard` (token present, else `/sign-in`) and `roleGuard(...roles)` (wrong role -> redirect to own home, E2-S5 AC3). Role homes in `core/auth/role-home.ts`: APPLICANT `/apply`, POLICY_MANAGER `/policy`, UNDERWRITER `/workbench`, OPERATIONS `/operations`, ADMIN `/admin`. |
| Interceptors | `authInterceptor` (adds bearer token; on 401 clears session and navigates to `/sign-in`), `correlationIdInterceptor` (UUID per request via `crypto.randomUUID()`), `errorInterceptor` (normalises the error envelope into `ApiError {status, code, message, details}`). |
| Shared pipes | `inrMoney` (string decimal -> `₹15,00,000.00`, Indian grouping, no float conversion), `maskPan`, `maskAadhaar`, `stateLabel` (enum -> text), `bucketLabel` (`DPD_30` -> `DPD-30`). |
| Money in the UI | Decimal strings stay strings. Comparisons and range checks (amount within product range, repayment > 0) use `shared/util/decimal-string.ts`, which converts to integer paise via `BigInt`. No `parseFloat`/`Number()` on money (lint rule + unit test). |
| Forms | Typed reactive forms. Policy Editor validators in `features/policy-editor/policy-validators.ts` mirror BR-19 messages exactly as the backend (`data-models.md` §4), and server 422 errors are mapped back onto `products[i].<field>` controls by `product_code` + `field`. |
| Accessibility | Labelled controls (`mat-label`), visible focus, `role="alert"` regions for errors, status chips with text + icon (never colour alone), data tables alongside any chart. Axe checks in Playwright at 360 px (applicant) and 1280 px (staff). |
| Responsive | Applicant pages use a single-column layout below 600 px; wide tables (schedule) scroll inside a `.table-scroll` container so the page never scrolls horizontally. Staff pages target >= 1280 px. |

---

## 5. Key data flows

### 5.1 Sign-in (G1)

```mermaid
sequenceDiagram
  participant UI as SPA /sign-in
  participant API as auth router
  participant ID as IdentityService
  UI->>API: GET /api/v1/auth/users
  API-->>UI: Page<UserView>
  UI->>API: POST /api/v1/auth/sign-in {user_id}
  API->>ID: sign_in(user_id)
  ID->>ID: token = token_urlsafe(32); store sha256(token)
  API-->>UI: {token, token_type, user}
  UI->>UI: SessionService.set(token, user); navigate(roleHome)
```

### 5.2 Application intake (E5-S4, AC-02..AC-05)

```mermaid
sequenceDiagram
  participant UI as Apply screen
  participant API as POST /applications
  participant AS as ApplicationService
  participant PS as PolicyService
  participant RE as RulesEngine
  participant BU as BureauStub
  participant SC as ScoringService
  UI->>API: {product_code, amount, tenure_months, income, dob, pan, aadhaar}
  API->>AS: submit(actor, cmd)
  AS->>PS: get_active() -> (version N, document)
  AS->>RE: check_income(product, income)
  alt income < minimum
    RE-->>AS: [R-INC-01]
    AS-->>API: raise PolicyViolationError (nothing written)
    API-->>UI: 422 POLICY_VIOLATION
  else ok
    AS->>BU: lookup(pan) -> flags
    AS->>SC: score(age, income, flags)
    AS->>RE: hard_rules + decide(product, codes, score)
    AS->>AS: insert application(policy_version=N, masked PII, pan_sha256)<br/>SUBMITTED -> SCORED -> outcome (history rows)<br/>insert bureau_report, credit_score, decision(SYSTEM)<br/>create_checklist(required_documents)<br/>audit APPLICATION_SUBMITTED
    API-->>UI: 201 ApplicationDetail
  end
```

Determinism (SM-05): the only inputs are the request, the pinned policy document and the business date (for age). No randomness, no wall clock.

### 5.3 Documents, approval, schedule (E6-S1, E7-S3)

1. Applicant uploads each PENDING document -> `UPLOADED` (metadata only).
2. Underwriter verifies/rejects each `UPLOADED` document. When all are `VERIFIED` and the state is `AUTO_APPROVED`/`MANUAL_REVIEW`/`OVERRIDDEN`, the document service transitions to `DOCS_VERIFIED`.
3. If any is `REJECTED`: underwriter either `request-reupload` (store `resume_state`, -> `DOCS_PENDING`; applicant re-uploads all rejected docs -> back to `resume_state`) or `reject` (-> `REJECTED`, Decision `REJECT`).
4. `approve` (only from `DOCS_VERIFIED`): reads the **pinned** policy product rate, computes EMI and the schedule anchored on the current business date, inserts loan (`APPROVED`) + instalments (append-only) + Decision `APPROVE`, moves the application to `APPROVED`, audits `LOAN_APPROVED`.

### 5.4 Disbursement, repayment, delinquency (E8)

```mermaid
sequenceDiagram
  participant OPS as Operations UI
  participant DS as DisbursementService
  participant RS as RepaymentService
  participant DL as DelinquencyService
  OPS->>DS: POST /loans/{id}/disburse {funding_source}
  DS->>DS: assert loan APPROVED; rail stub -> reference<br/>insert disbursement; loan ACTIVE;<br/>app APPROVED->DISBURSED->ACTIVE; audit
  OPS->>RS: POST /loans/{id}/repayments {amount}
  RS->>RS: allocate (due interest -> due principal -><br/>upcoming instalment -> excess principal)<br/>insert repayment + instalment_payments
  RS->>DL: recalculate(loan, business_date)
  DL-->>RS: dpd, bucket
  RS->>RS: closed? (principal 0 and due interest 0) -> loan + app CLOSED
  OPS->>DL: POST /operations/eod
  DL->>DL: for each ACTIVE loan: recalc; collect changes;<br/>record_eod_run(); audit EOD_RUN
```

EOD runs **synchronously inside the request** (at most a few dozen loans) and returns its summary; there is no scheduler (BRD §8.5).

### 5.5 Policy publish (E3-S3, SM-01)

`POST /policies` -> `PolicyService.publish(document, change_note, actor)`: parse + BR-19 validate (collect all errors) -> on error raise `ValidationError(errors)` (422, nothing written) -> otherwise in the request transaction: `supersede_active_and_add(new_version)` (UPDATE status of N to `SUPERSEDED`, INSERT N+1 `ACTIVE`), audit `POLICY_PUBLISHED`. The partial unique index guarantees at most one ACTIVE row even under concurrent publishes; the loser gets an `IntegrityError` mapped to 409 `INVALID_STATE`. The very next `GET /catalogue` or `POST /applications` reads version N+1; in-flight applications keep their pinned version (BR-16).

---

## 6. Rules and calculations (summary)

Details and exact tables are in `data-models.md` §5-6.

- **Bureau stub:** flags from bytes of `sha256(PAN)`.
- **Score:** `clamp(300, 900, 600 + income_points + age_points - penalties)` with the band tables in `config/scoring_bands.py`.
- **Decision (BR-06):** hard-rule failure or score < reject cut-off -> AUTO_REJECT; else score >= approve cut-off -> AUTO_APPROVE; else MANUAL_REVIEW. Reason codes always non-empty and from the pinned version.
- **EMI (BR-09):** `r = annual_rate / 1200`; `emi = P*r*(1+r)^n / ((1+r)^n - 1)` in `Decimal` (context precision 28), `ROUND_HALF_UP` to 2 dp; per-instalment interest = round(opening x r); final instalment principal = remaining balance (absorbs rounding). Due dates = approval date + k calendar months, clamped to month end.
- **Allocation (BR-12):** due interest (oldest first) -> due principal -> next not-yet-due instalment (interest then principal) -> excess as principal on later instalments.
- **DPD/bucket (BR-13):** oldest unpaid (not settled, data-models 3.16) instalment with `due_date < business_date`; CURRENT 0, DPD_30 1-30, DPD_60 31-60, DPD_90 61-90, NPA > 90.

---

## 7. Persistence

### 7.1 In-memory SQLite

`create_engine("sqlite+pysqlite:///:memory:", poolclass=StaticPool, connect_args={"check_same_thread": False})`. `StaticPool` keeps one connection so every session sees the same database (E1-S3 AC1). A `connect` event sets `PRAGMA foreign_keys=ON`. FastAPI runs sync route handlers in a thread pool; with one shared connection, SQLAlchemy sessions serialise on it, which is acceptable at demo scale (p95 target 500 ms). Tests get a fresh engine per test via a fixture that calls `init_database(engine)`.

### 7.2 Append-only enforcement (NFR-02, NFR-08)

Three layers, all tested by `tests/architecture/test_append_only.py`:

1. Repositories for AO tables expose only `add`/`get`/`list` methods.
2. `AppendOnlyMixin` registers SQLAlchemy `before_update`/`before_delete` mapper events that raise `AppendOnlyViolationError`. `PolicyVersion` overrides `before_update` to allow only `status` ACTIVE -> SUPERSEDED.
3. SQLite triggers (created in migrations) `RAISE(ABORT)` on UPDATE/DELETE, catching raw SQL too.

### 7.3 Migrations (G3, NFR-05)

- Alembic lives in `backend/migrations/` with `env.py` reading the engine passed in `config.attributes["connection"]`, so `init_database()` runs `command.upgrade(cfg, "head")` against the live in-memory connection (E1-S3 AC2).
- **The full v1 schema is authored up-front by E1-S3** as a linear chain: `0001_identity_clock_sequences`, `0002_policy_audit`, `0003_applications`, `0004_loans_overrides`, transcribed from `data-models.md`. Rationale: six Group-D stories (E2-S1, E2-S2, E2-S3, E3-S2, E5-S1, E7-S2) build in parallel; if each wrote its own revision they would all claim the same `down_revision` and create multiple heads. Authoring the schema once removes that conflict; later stories add only ORM models and repositories. A parity test (`tests/architecture/test_schema_parity.py`) runs Alembic's `compare_metadata` between the migrated DB and `Base.metadata` and fails on any drift. Any schema change after merge is a new revision `0005_...`.
- `backend/migrations/manifest.sha256` lists `sha256  path` for every file in `migrations/versions/` and `migrations/policy/`. `test_migration_manifest.py` fails if a listed file is missing or changed (new files must be appended to the manifest in the same MR).
- Policy migrations (`backend/migrations/policy/pNNNN_*.py`) upgrade a snapshot's structure into a **new** version at startup; none exist in v1, but the runner and its test (with a fixture migration under `tests/fixtures/policy_migrations/`) ship in E3-S2.

### 7.4 Startup sequence (`service/bootstrap.py`, FastAPI lifespan)

`bootstrap.startup()` calls `configure_logging(settings)`, then discovers `service/startup/s*.py` and runs each module's `run(session, settings)` in filename order inside one session/transaction per step. Each step is owned by one story, so parallel stories never edit a shared startup file:

1. `s10_migrations.py` (E1-S3): `init_database(engine)` -> Alembic upgrade head.
2. `s20_identity_seed.py` (E2-S1): 6 users + 2 applicant profiles from `backend/seed/users.json`.
3. `s30_policy_seed.py` (E3-S2): policy v1 from `backend/seed/policy-v1.json` (`source = SEED`, `published_by = system`), then pending policy migrations.
4. `s40_clock_init.py` (E2-S3): `ClockService.initialise(today)` -> `business_date = today`, `last_eod_* = null` (E2-S3 AC1).
5. `s90_demo_seed.py` (E11-S1): if `SEED_DEMO_DATA` (default `false`; `init.sh` and the e2e runs set it to `true`), `SeedRunner.run(scenarios.json)` rewinds to `today - 210` via `initialise`, replays the scenario through the real services, advances back to `today`, and runs EOD as `u-operations`. Test fixtures set `SEED_DEMO_DATA=false` for speed.
6. Log `startup complete` (JSON, with seed counts). Uvicorn only accepts connections after the lifespan startup finishes, so `/health` is green within 1 s of that log line (NFR-07). Target startup time < 3 s.

---

## 8. Security and privacy (demo-appropriate)

- **Identity** is a stub by design (no passwords). Tokens are 256-bit random, stored hashed, revocable, and die on restart.
- **Authorisation** is declarative per route (`require_roles`) plus ownership checks in services. Applicants get 404 (not 403) for others' resources to avoid enumeration.
- **PII:** raw PAN/Aadhaar only in `applicant_profiles` (synthetic) and transiently in the intake request; applications store masked values + PAN hash. Responses carry only masked values. The logging filter, masked `__repr__`, PII-free audit summaries, and validation errors that never echo input together give SM-08 = 0; `tests/security/test_pii_logs.py` drives a full lifecycle and scans captured logs.
- **Uploads:** content type allow-list and 10 MiB cap; bytes are counted and discarded; filenames are stored as metadata only and never used as paths.
- **Out of scope (BRD §5.2):** real auth, TLS, secrets management, rate-limit enforcement.

---

## 9. Performance

Demo volumes (about 25 applications, 8 loans, a few hundred instalments and audit rows) make every query trivially fast on in-memory SQLite. Indexes in `data-models.md` cover the list filters. List endpoints are paginated (default 50). N+1 risks (queue and list views needing document counts and applicant names) are handled with one aggregate query per page. `tests/performance/test_p95.py` asserts p95 < 500 ms over 200 requests (E11-S3 AC5).

---

## 10. Decisions and alternatives

| # | Decision | Alternatives considered | Rationale |
|---|---|---|---|
| D1 | Modular monolith, strict 5 backend layers + UI | Microservices per domain | BRD-settled. One process is required anyway by the in-memory DB; layering gives the separation. |
| D2 | Typed policy documents (Pydantic) in an append-only table; no rules library | Policy files on disk; JSON Logic | BRD §7 Option 1. Form editor maps 1:1 onto typed fields; deterministic and explainable. |
| D3 | **Application state machine as a data table** (`types/state_machine.py`) enforced by one `ApplicationStateService` that also writes history | `if` checks scattered in each service; a state-machine library | One place to read and test legal moves (E1-S1 AC3); history rows feed the Track timeline for free; no extra dependency. |
| D4 | **EOD runs synchronously in the request** and returns a summary | APScheduler/background task; Celery | BRD G2 says manual trigger, no scheduler. Demo scale finishes in milliseconds; synchronous keeps it deterministic and testable. |
| D5 | **limit/offset pagination** with `{items, total, limit, offset}` | Cursor pagination; unpaginated lists | Simple, matches audit-log "50 per page" UI and admin filters; data is small and ordering stable. |
| D6 | **Angular standalone + signals, no NgRx**; lazy feature routes per role; functional guards; interceptors for token + correlation id | NgModules; NgRx store | Angular 21 idiom; app state is small (session, business date, form drafts); fewer files for builder agents. |
| D7 | **Rate limits documented as nominal, not enforced** | slowapi middleware | Local single-user demo; enforcement adds dependency and flaky tests for no demo value. 429 code reserved. |
| D8 | Full v1 schema authored once in E1-S3 as 4 linear migrations + parity test | One migration per story | Avoids multiple Alembic heads from parallel Group-D stories (§7.3). |
| D9 | String ids with prefix + sequence (`APP-000001`) from an `id_sequences` table | UUID4; integer autoincrement | Deterministic seed across restarts (E11-S1 AC5), readable in demos and audit logs, still strings per convention. |
| D10 | Store masked PAN/Aadhaar + PAN SHA-256 on applications, not raw values | Store raw (synthetic) values | Data minimisation; the bureau stub only needs the hash, output only needs masked values. |
| D11 | Stub integrations in the Repository layer behind `types/ports.py` protocols | Stubs in the Service layer | BRD §10 "behind repository/adapter interfaces"; replaceable without touching services. |
| D12 | Seed runner replays scenarios through real services with a rewound clock | Insert fixture rows directly | Seed data is guaranteed consistent with business rules (decisions, schedules, buckets), doubles as an integration test, and the clock only ever moves forward after `initialise`. |
| D13 | Payment progress in `instalment_payments` rows, schedule never edited | Mutable `paid_*` columns on instalments | BR-10 append-only schedule (E7-S2 AC3). |
| D14 | Synchronous handlers (`def`) with sync SQLAlchemy | async SQLAlchemy + aiosqlite | In-memory SQLite + StaticPool is simplest and well-trodden with sync sessions; no I/O to overlap. |
| D15 | Parallel-safe file ownership: auto-discovered routers, startup steps and ORM models; read-model DTOs in `types/views/` owned by the Group-D table owner; frontend models + API clients generated up-front (E1-S5) | Central registries edited by every story | Stories in the same dependency group build in parallel; no two of them touch the same file (`component-map.md` enforces this). |
| D16 | `product_name` snapshot columns on `applications` and `loans` | Look up names from the pinned policy on every read | List views and loan read models need no policy lookup, which removes cross-story coupling and N+1 policy parsing. |

---

## 11. Story ambiguities resolved by this design

| # | Story / AC | Ambiguity | Resolution |
|---|---|---|---|
| A1 | E2-S3 AC1 vs E11-S1 AC4 | `last_eod_run` is null at startup, but seeding runs EOD at startup | Clock initialises with null (asserted in E2-S3's isolated test); the seed runner then runs EOD, so after full startup `last_eod_business_date = today`. |
| A2 | E2-S3 / E2-S4 AC5 | `last_eod_run` is a date (business date) but the shared naming asks for `last_eod_run_at` | Store and expose both: `last_eod_business_date` (date) and `last_eod_run_at` (timestamp). |
| A3 | E2-S3 AC2 | `advance` only moves forward, but backdated loans need past dates | Internal-only `ClockService.initialise(date)` used at startup/seed; the API exposes only `advance`. |
| A4 | E5-S5 AC1 | Response `decision {outcome, reason_codes, customer_messages}` vs shared `reason_codes [{code, customer_message, internal_description}]` | `DecisionView.reason_codes` is the object array (internal_description null for applicants) **and** `customer_messages` is provided as a flat string array. |
| A5 | E3-S1 AC1 vs shared naming | Product keys `code`/`name` vs `product_code`/`product_name` | Inside the policy document: `code`/`name` (story). In API resources: `product_code`/`product_name`. |
| A6 | E10-S3 AC1 | Query params `status`/`product` vs field names `state`/`product_code` | Every list endpoint uses query params `status` and `product` consistently; response fields stay `state`/`product_code`. |
| A7 | E8-S3 AC1 | Paying instalment 1 before its due date: interest first or all to principal? | Allocation includes the next not-yet-due instalment (interest then principal) before excess goes to principal, so AC1's 1000.00/7884.88 split holds whether or not instalment 1 is due yet. `payoff_amount` accounts for that instalment's interest. |
| A8 | E7-S2 / E8-S2 | No loan-state enum defined in E1-S1 | Added `LoanState {APPROVED, ACTIVE, CLOSED}` in `types/enums.py` (built with E7-S2). |
| A9 | E5-S5 AC1 / E11-S1 | DOB/PAN/Aadhaar/income are form inputs per application, yet only 2 applicants exist | Applications store per-application declared KYC (masked); the profile only pre-fills name/DOB/income. Seed applications use distinct synthetic PANs to exercise each bureau flag. |
| A10 | E6-S1 AC1 / E6-S2 AC1 | When is upload allowed? | Document `PENDING` or `REJECTED`, application in `AUTO_APPROVED`, `MANUAL_REVIEW`, `OVERRIDDEN`, `DOCS_PENDING`; otherwise 409. AUTO_REJECTED applications cannot upload until overridden. |
| A11 | E8-S4 AC5 | Is ADMIN allowed to run EOD/disburse? | No: both are OPERATIONS-only (BRD §3/§8.5); ADMIN may advance the business date. |
| A12 | E8-S2 AC2 | Is an explicit amount lower than approved allowed? | No: single full release, so any explicit `amount` must equal `approved_amount` (422 otherwise). |
| A13 | E10-S1 AC4 vs E10-S4 AC3 | Backend requires non-empty comment; UI requires >= 10 chars | Backend also enforces 10..1000 chars so UI and API agree. |
| A14 | E7-S4 AC2 | "amount, rate" in loan detail | Exposed as `approved_amount` and `annual_rate` (E7-S2 column names). |
| A15 | E6-S4 AC1 | Status timeline needs history the stories never persist | Added `application_state_history` (append-only), written by `ApplicationStateService` on every transition. |
| A16 | E1-S3 vs parallel Group-D stories | Who writes migrations? | E1-S3 writes the complete v1 schema (D8). |
| A17 | E2-S3 AC4 | "no module under services/" | The service layer directory is `backend/src/service/` (singular, matching the architecture hook); the test scans that path. |
| A18 | E4-S1 AC2 | Should a type-invalid document get 422 or `{valid:false}`? | `/policies/validate` reports shape errors inside `errors[]` (200) so the editor can show them inline; only a missing/non-object `document` is 422. Publish returns 422 for any invalid document. |

---

## 12. Risks specific to this design

| Risk | Mitigation |
|---|---|
| Builders run multiple uvicorn workers or `--reload` with a fresh process mid-demo | `init.sh` and Dockerfile pin a single worker; restart semantics documented in `deployment.md`. |
| Clamp at 300 makes "each flag strictly lowers score" false for already-low inputs | Test inputs chosen with flag-free score >= 500 (noted in `data-models.md` §5.2). |
| Seed DPD values drift by month length | Targets sit mid-bucket (DPD 15/45/75/140) with >= 10 days of slack. |
| Schema/ORM drift because migrations were written up-front | `test_schema_parity.py` in CI. |
| One shared SQLite connection under concurrent requests | Sync handlers; SQLAlchemy serialises; demo concurrency is tiny; p95 test guards it. |
