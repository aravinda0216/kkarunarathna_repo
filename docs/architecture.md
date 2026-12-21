# TrueLend Architecture

A summary of [specs/design/system-design.md](../specs/design/system-design.md). That document
holds the full detail and wins in any disagreement. Specs: [specs/app_spec.md](../specs/app_spec.md).

TrueLend runs as two local processes: a **FastAPI modular monolith** (Python 3.12) on `:8000`
with an **in-memory SQLite** database, and an **Angular 21 SPA** on `:4200` that calls it over
REST/JSON. Product rules are data: an immutable, versioned policy document in an append-only
table, evaluated by a fixed set of typed rule functions.

## 1. System context (C4 level 1)

```mermaid
C4Context
  title TrueLend - system context
  Person(applicant, "Applicant", "Applies, uploads documents, tracks, repays")
  Person(pm, "Policy Manager", "Edits and publishes policy versions")
  Person(uw, "Underwriter", "Verifies documents, decides MANUAL_REVIEW")
  Person(ops, "Operations", "Disburses, posts repayments, runs end of day")
  Person(admin, "Admin / Credit Head", "Filters, overrides AUTO_REJECT, portfolio, audit")

  System(truelend, "TrueLend", "Angular SPA + FastAPI monolith + in-memory SQLite. Policy-driven origination, servicing and delinquency")

  System_Ext(bureau, "Credit bureau (stub)", "Deterministic synthetic bureau flags")
  System_Ext(docstore, "Document store (stub)", "Keeps filename and size only; content discarded")
  System_Ext(rails, "Payment rails (stub)", "NEFT-STUB / RTGS-STUB / IMPS-STUB references")

  Rel(applicant, truelend, "Uses", "HTTPS/JSON in the browser")
  Rel(pm, truelend, "Uses")
  Rel(uw, truelend, "Uses")
  Rel(ops, truelend, "Uses")
  Rel(admin, truelend, "Uses")
  Rel(truelend, bureau, "Looks up flags", "in-process adapter")
  Rel(truelend, docstore, "Stores uploads", "in-process adapter")
  Rel(truelend, rails, "Releases funds", "in-process adapter")
```

All three external systems are in-process stubs behind `Protocol` ports
(`backend/src/types/ports.py`), so the services never depend on a concrete integration.

## 2. Container view

```mermaid
flowchart LR
  subgraph Browser
    SPA["Angular 21 SPA<br/>standalone components + signals"]
  end
  subgraph Host["Developer machine / CI runner"]
    NG["ng serve :4200<br/>proxy /api, /health to :8000"]
    subgraph API["uvicorn :8000 (one worker)"]
      MW["Middleware: correlation id,<br/>JSON logging, error mapping"]
      R["Controllers: src/api/routers"]
      SVC["Services: src/service"]
      REPO["Repositories + stub adapters:<br/>src/repository"]
      DB[("SQLite :memory:<br/>StaticPool")]
    end
  end
  SPA --> NG --> MW --> R --> SVC --> REPO --> DB
```

One worker is mandatory: the database lives in process memory, so a second worker would get
its own empty database. Data resets on restart and the seed reloads at start-up.

## 3. Underwriting flow (apply → score → decide → verify docs → approve → schedule)

```mermaid
sequenceDiagram
  autonumber
  actor A as Applicant
  actor U as Underwriter
  participant API as api/routers
  participant AS as ApplicationService
  participant PS as PolicyService
  participant SC as ScoringService
  participant RE as domain rules (eligibility, underwriting)
  participant DS as DocumentService
  participant LS as LoanService
  participant EMI as repayment_rules
  participant DB as Repositories (append-only)

  A->>API: POST /api/v1/applications
  API->>AS: submit(actor, command)
  AS->>PS: get_active() and pin the version
  AS->>RE: check_income(product, income)
  alt income below minimum
    RE-->>AS: ["R-INC-01"]
    AS-->>API: PolicyViolationError (422, nothing stored)
  else income ok
    AS->>SC: score(age, income, bureau flags)
    SC-->>AS: score 300..900 (deterministic)
    AS->>RE: decide(product, hard_rules(...), score)
    RE-->>AS: AUTO_APPROVE / AUTO_REJECT / MANUAL_REVIEW + reason codes
    AS->>DB: application, SYSTEM decision, state history, checklist (PENDING)
    AS-->>API: ApplicationDetail
  end
  A->>API: POST .../documents/{id}/upload
  U->>API: POST .../documents/{id}/verify (or reject with reason)
  API->>DS: verify / reject (audited)
  DS->>DB: all VERIFIED: application moves to DOCS_VERIFIED
  U->>API: POST /api/v1/applications/{id}/approve
  API->>LS: approve(application_id, underwriter)
  LS->>EMI: build_schedule(P, rate of pinned version, n, business date)
  EMI-->>LS: instalments (last absorbs rounding)
  LS->>DB: APPROVE decision, loan, append-only schedule, audit LOAN_APPROVED
```

## 4. Layered structure

The backend is a strict one-way layered architecture. A module may import only from its own
layer or a lower one.

| Role | Directory | Contains | May import |
|------|-----------|----------|------------|
| **Controllers** | `backend/src/api/routers` (+ `api/schemas`, `api/dependencies.py`, middleware) | HTTP mapping, auth (`require_roles`), request schemas | everything below |
| **Services** | `backend/src/service` | orchestration: intake, scoring, documents, underwriting, loans, repayment, delinquency, admin, portfolio; they load data, call the domain rules and persist | repository, config, domain, types |
| **Repositories** | `backend/src/repository` | SQLAlchemy models, repositories, migrations runner, stub adapters | config, domain, types |
| Config | `backend/src/config` | settings, logging, PII masking, scoring bands | domain, types |
| **Domain** | `backend/src/domain` | pure rules: `eligibility_rules`, `underwriting_rules`, `policy_validator`, `repayment_rules`, `delinquency_rules` | types, stdlib, pydantic |
| Types | `backend/src/types` | domain model: enums, `Money`, errors, state machine, policy document, validation vocabulary, value objects, ports | stdlib, pydantic |

Allowed direction: `api → service → repository → config → domain → types`. The domain layer
imports only the standard library, pydantic and `src.types`; it never touches FastAPI,
SQLAlchemy, settings or the clock. Rules are in [backend/src/domain/CLAUDE.md](../backend/src/domain/CLAUDE.md).

### How the layering is enforced

| Mechanism | Where | What it checks |
|-----------|-------|----------------|
| Layering test | `backend/tests/architecture/test_layering.py` | parses every module with `ast` and fails on any import of a higher layer (top-level, lazy or `TYPE_CHECKING`); `test_domain_is_pure` allows the domain only stdlib, pydantic and `src.types` |
| import-linter | `[tool.importlinter]` in `backend/pyproject.toml`; `uv run lint-imports` in the `backend:lint` CI job | a `layers` contract (`main > api > service > repository > config > domain > types`) and a `forbidden` contract (domain and types never import fastapi, starlette, sqlalchemy, alembic or uvicorn) |
| Write-time hook | `.claude/hooks/check-architecture.js` | blocks an agent edit that adds an upward import |
| No float money | `backend/tests/architecture/test_no_float_money.py`, `test_calculator_no_float.py` (every `src/domain` module); hook `interest-precision-check.js` | `Decimal` only in money code |
| No product literals | `backend/tests/architecture/test_rules_engine_no_literals.py` | `eligibility_rules.py` and `underwriting_rules.py` contain no product codes |
| No wall clock | `backend/tests/architecture/test_no_wall_clock.py` | business dates come from `ClockService` only |
| Append-only | `backend/tests/architecture/test_append_only.py`; hook `policy-immutability-check.js` | no update or delete path on append-only tables or published versions |
| Migrations | `backend/tests/architecture/test_migration_manifest.py` | `migrations/manifest.sha256` matches every migration file |

The frontend mirrors the layering (`core/models` → `core/api` → `core/state` → `features`);
see [frontend/src/CLAUDE.md](../frontend/src/CLAUDE.md).

## 5. Persistence and start-up

- **Append-only** tables (policy versions, decisions, state history, instalments, instalment
  payments, audit log) are protected three ways: repositories expose no update or delete,
  `AppendOnlyMixin` blocks ORM changes, and SQLite triggers abort `UPDATE`/`DELETE` with
  `recursive_triggers=ON` so `REPLACE` cannot bypass them
  ([PM-001](post-mortems/PM-001-replace-bypassed-append-only.md)).
- **Start-up** (`backend/src/service/bootstrap.py`): s10 migrations → s20 identity seed →
  s30 policy seed (v1) and pending policy migrations → s40 clock → s90 demo seed (only when
  `SEED_DEMO_DATA=true`).

## 6. Cross-cutting concerns

- **Money:** `Decimal` with `ROUND_HALF_UP` to the cent in the backend; string decimals on the
  wire (NFR-01).
- **Time:** a simulated business date (`ClockService`), advanced by Operations; never the wall
  clock.
- **PII:** PAN and Aadhaar are `SecretStr` on input, masked in every output except the entry
  form, and scrubbed from logs by a default-deny filter (learned rule 1).
- **Observability:** single-line JSON logs with an `X-Correlation-ID` per request; `GET /health`.
- **Security (demo):** stub sign-in gated by `APP_ENV=dev` and `AUTH_MODE=demo`; sessions
  expire; the backend binds to loopback by default (`95db7a9`).
