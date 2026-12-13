# TrueLend — Business Requirements Document (BRD)

**Loan Origination & Underwriting System for Horizon Bank (fictional)**

| Field | Value |
|---|---|
| Business case | BC-AINE-003 — Loan Origination & Underwriting System |
| Domain | Banking — Retail Lending |
| Source document | `docs/business-case.md` (draft v0.1, user-supplied; kept unchanged as the source) |
| Status | v1.0 — **approved** by user 2026-12-12; decomposed by `/spec` |
| Date | 2026-12-12 |
| Stack | FastAPI (Python 3.12) + Angular 21 + in-memory SQLite (SQLAlchemy) |
| Git host | GitHub (pull requests, GitHub Actions with Claude Code Action) |

> **Nature of this project.** TrueLend is a capstone demo, not a production bank platform. All data is synthetic. Compliance covers only what the brief asks for: an audit trail, append-only policy and schedule records, and PII-safe logging. The credit bureau, document OCR and payment rails are stubbed.

> **How this BRD relates to the source.** The business requirements come from `docs/business-case.md`. This document records the interview decisions (§7, §13, Appendix D) and maps the source's technology wording onto the project stack:
>
> | Source wording | This BRD |
> |---|---|
> | `BigDecimal` | Python `decimal.Decimal` in the backend; string-encoded decimals in the API |
> | H2 / SQLite | In-memory SQLite via SQLAlchemy |
> | `PolicyViolationException` | Domain error `PolicyViolationError`, returned as HTTP 422 with `code: "POLICY_VIOLATION"` |
> | "Rule Builder" (in the scaffold `CLAUDE.md` / `design.md`) | Form-based **Policy Editor** (there is no visual Rule Builder in v1) |
> | "Versioned policy file" | Versioned **policy document**: an immutable JSON snapshot in an append-only DB table, seeded from `policy-v1.json` |

---

## 1. Executive Summary

Horizon Bank can't launch or change a loan product without a software release. Eligibility thresholds, rates, tenures and document lists are written into the code. Underwriting decisions vary from one underwriter to the next and can't be traced back to the policy that applied at the time.

TrueLend replaces this with a **policy-driven platform**. All product rules live in a **versioned policy document**. Business users edit it through a form-based **Policy Editor**, and every publish creates a new immutable version. The platform covers the full lifecycle: **apply → score → underwrite → verify documents → approve → disburse → repay → track delinquency → close**. Every automated decision records reason codes and the policy version that produced it. Every human action (document verification, review decision, override, disbursement, policy publish) is audited.

---

## 2. Problem Statement

| # | Problem | Impact | Who feels it most |
|---|---|---|---|
| P1 | A new product, or a change to a threshold such as minimum income or interest rate, needs code changes and a release | Weeks to market; the bank can't respond to competitors or to changes in risk appetite | Retail Lending Product team |
| P2 | Underwriting decisions are manual and vary between underwriters | Similar applicants get different outcomes; credit-risk and fairness exposure | Credit Risk / Underwriting |
| P3 | Decisions can't be traced to the policy in force at the time | Weak audit defence; overrides go unexplained | Credit Risk, Internal Audit |
| P4 | Required documents aren't standardised per product | Incomplete applications, rework and delay | Underwriting, Applicants |
| P5 | Repayment schedules and delinquency buckets are worked out by hand or in spreadsheets | EMI rounding errors, late NPA identification, no portfolio view | Operations, Credit Head |

**Business owners:** Head of Retail Lending (product and policy) is the primary owner. The Chief Credit Officer (underwriting policy, overrides, NPA) is co-owner.

**Value proposition:**
- **Speed:** changes become policy edits that take minutes, not releases that take weeks.
- **Consistency:** the same input and policy version always produce the same decision.
- **Traceability:** every action is tied to a policy version, a user and a timestamp.
- **Accuracy:** EMI is computed in fixed-point decimal with a provable invariant.
- **Visibility:** a portfolio view by product and delinquency bucket.

**Business goals:**
- G1. Launch and change products without code changes.
- G2. Automate the clear-cut decisions so underwriters only handle the grey zone.
- G3. Make every decision explainable and auditable.
- G4. Track repayment health (DPD/NPA) automatically.

---

## 3. Target Users

| Role | Uses the system to… | Key screens | v1? |
|---|---|---|---|
| **Applicant** (customer, self-service) | Choose a product, upload documents (stub), submit, track status, re-upload rejected documents, view the schedule, post repayments | Apply, Track, Repay | Yes |
| **Policy Manager** (business analyst) | Edit per-product thresholds, checklists and reason codes; validate and publish a new policy version; view version history | Policy Editor | Yes |
| **Underwriter / Credit Officer** | Work the queue, verify documents, decide MANUAL_REVIEW cases, request re-upload | Underwriter Workbench | Yes |
| **Operations** | Disburse (stub funding source), post repayments for customers, advance the business date, run the end-of-day bucket job | Disbursement, Repayment, Operations | Yes |
| **Admin / Credit Head** | List and filter applications, override AUTO_REJECT with comment and reason code, view the portfolio dashboard and audit log | Admin Dashboard | Yes |
| Loan officer (branch-assisted channel) | Enter applications for walk-in customers | — | **No, deferred** |
| Internal Audit | Read the audit trail | Admin audit log view | Indirect |

**Access rules:**
- Authentication is enforced at the API (controller) layer through a FastAPI dependency. Roles are checked per endpoint.
- Applicants can only see their own applications and loans.
- Only Policy Managers can publish policy versions. Only Admins can override.
- Every Underwriter, Operations, Admin and Policy Manager action is audited with user ID and timestamp.
- Identities are stubbed. See §8.4 and decision G1.

---

## 4. Success Metrics (90-day horizon, demo environment with seed and synthetic data)

| ID | Metric | Target | How measured |
|---|---|---|---|
| SM-01 | Time for a threshold change (e.g. minimum income) to take effect | **< 15 min, zero code changes, zero redeploys** | Publish a new version in the Policy Editor; the next new application is evaluated against it |
| SM-02 | Time to add a 4th product | **< 1 day, configuration only** | Add the product in the Policy Editor; it appears in the catalogue and is evaluated |
| SM-03 | Share of applications decided automatically (AUTO_APPROVE + AUTO_REJECT) | **≥ 60%** on the synthetic set (seed is designed to give about 65%) | Decision log |
| SM-04 | Decisions carrying ≥ 1 reason code and a policy version | **100%** | Decision records |
| SM-05 | Decision determinism | **100%**: same input + same version gives the same decision | Repeat-run test |
| SM-06 | EMI schedule accuracy | Σ principal = loan amount exactly; Σ (principal + interest) = total payable, to ₹0.01 | Invariant test (AC-07, NFR-08) |
| SM-07 | Human actions and overrides audited | **100%**, with user ID, timestamp and reason | Audit log |
| SM-08 | PII (PAN, Aadhaar, salary-document content) in logs | **0 occurrences** | Log-scan test (NFR-03) |
| SM-09 | Acceptance criteria passing | **AC-01 to AC-10 all green** in GitHub Actions CI | AC-tagged tests |

**Capstone success:** rubric score ≥ 90 (Distinction), at least 3 pull-request-driven merges, zero direct commits to `main`.

---

## 5. Scope

### 5.1 In scope (v1)

| Area | Capability | ACs |
|---|---|---|
| Product catalogue | Three products (Personal, Vehicle, Education) from the active policy version, each with its own rule set | AC-01 |
| Application intake | Apply for a product; generate the per-product document checklist; reject below-minimum income with `PolicyViolationError` | AC-02, AC-05 |
| Credit scoring (stub) | Deterministic score (300–900) from age, income and bureau-stub credit-history flags | AC-03 |
| Underwriting | AUTO_APPROVE / AUTO_REJECT / MANUAL_REVIEW with reason codes from the application's policy version | AC-04 |
| Document verification | Underwriter queue; mark each document VERIFIED or REJECTED (with reason); request re-upload or reject the application | AC-06 |
| Repayment schedule | EMI schedule generated on approval; append-only | AC-07 |
| Disbursement (stub) | Single full release; record the released amount, funding source, timestamp and operator | AC-08 |
| Repayment & delinquency | Post repayments (interest first, then principal); recalculate the bucket; end-of-day job across all active loans; automatic closure | AC-09 |
| Admin | List and filter applications; audited AUTO_REJECT override; portfolio dashboard; audit log view | AC-10 |
| Policy Editor | Form-based editing of thresholds, checklists, reason codes and products; validation; publish creates an immutable version; version history | AC-01, NFR-02 |
| Platform | Stub sign-in, simulated business date, structured logs, health endpoint, single-command start with seed data | NFR-04, 06, 07, 10 |

**What counts as configuration (no code needed)** in the policy document:
- Per-product thresholds and parameters: minimum income, age range, loan amount limits, tenure range, annual interest rate, auto-approve and auto-reject score cut-offs.
- The required-document checklist for each product.
- Reason codes, each with an internal description and a customer-facing message.
- New products that reuse the existing rule types.

**What still needs code (and a spec + pull request):** new application form fields, new workflow states or steps, new rule types, and changes to the policy-document structure (done through an append-only policy migration).

### 5.2 Out of scope (v1)

- Real credit bureau (CIBIL etc.), document OCR or extraction, and disbursement rails (NEFT/RTGS/IMPS). All are stubbed.
- Collections and recovery workflow, late fees, penal interest, prepayment and foreclosure charges.
- Partial or tranche disbursement (Q4).
- Overrides of MANUAL_REVIEW or AUTO_APPROVE (Q1).
- Maker–checker approval of policy publishes (Q2).
- Visual drag-and-drop Rule Builder; generic expression rules (e.g. JSON Logic).
- Export or persistence of policy versions published at runtime (they are lost on restart; see §11).
- Multi-currency and FX.
- Real authentication (passwords, SSO, MFA).
- Production deployment, secret management, multi-region, distributed locking.
- Loan-officer assisted channel, co-applicants and guarantors as entities, top-up loans, restructuring.

**Future considerations:** maker–checker for publishing, tranche disbursement, overrides of other outcomes, a visual Rule Builder, policy export/import, file-backed persistence, the loan-officer channel, late fees and collections.

---

## 6. MVP Definition

The smallest deployable slice that delivers the core value (G1 + G2 + G3) is:

1. The **policy store and catalogue**: the seed `policy-v1.json` is loaded into the append-only policy table, and the catalogue API and UI show three products (AC-01).
2. **Intake + scoring + underwriting**: an applicant applies, gets a checklist, is scored, and receives an automated decision with reason codes and the policy version (AC-02 to AC-05).
3. **Policy Editor publish**: a threshold change creates v2 and the next new application is evaluated against it (SM-01).

The full v1 release then adds, in sprint order:
- Document verification (AC-06).
- Approval + EMI schedule (AC-07).
- Disbursement (AC-08).
- Repayment + delinquency + end-of-day job (AC-09).
- Admin filter, override and dashboard (AC-10).

**Sprint order** (20-hour time box): catalogue & policy store → intake + underwriting → document verification + schedule → disbursement + repayment → admin + overrides + dashboard.

---

## 7. Alternatives Considered

How policies are stored and evaluated:

| Option | Description | Pros | Cons | Decision |
|---|---|---|---|---|
| **1. Typed policy documents in the DB** | Each policy version is a full JSON snapshot, validated by a Pydantic schema and stored in an append-only `policy_versions` table. A fixed set of rule types (range, minimum, score band, document list) is evaluated by Python code in the rules-engine service | Maps directly onto the form-based editor; easy cross-field validation; deterministic; simple to make immutable; matches "new rule types need code" | Less flexible; a new rule type needs a merge request | **Chosen** |
| 2. Policy files on disk | The editor writes `policies/vN.json` into the repo or filesystem | Survives restarts; easy to diff | A running app writing into the repo conflicts with PR-only flow and the "agent-generated code only" rule; immutability is harder to enforce; two sources of truth alongside the DB | Rejected |
| 3. Generic expression engine (JSON Logic) | Rules are stored as expressions and evaluated by a library | Business users could add new logic without code | A form editor can't safely author arbitrary expressions; harder validation and reason-code explanation; beyond v1 scope; overruns the time box | Rejected |

**Consequences of Option 1:**
- The seed `policy-v1.json` is the only file. It is the initial version, loaded at startup.
- "Versioned policy file" in the source document means a versioned policy document.
- The rules-engine library left as "TBD" in `project-manifest.json` is resolved: **no external rules library**. The engine uses typed rule evaluators in plain Python.
- Versions published at runtime live only in the in-memory DB and are lost on restart. This is **accepted** for the demo, and there is no export feature in v1.

---

## 8. Technical Architecture

### 8.1 Stack

| Layer | Choice |
|---|---|
| Backend | FastAPI, Python 3.12, uv, ruff, mypy (strict), pytest |
| Frontend | Angular 21, TypeScript `strict`, Angular Material (neutral banking theme), vitest, Playwright E2E |
| Database | SQLite **in-memory** via SQLAlchemy 2.x; schema built by Alembic migrations at startup; seed data loaded after migrations |
| Rules engine | In-process backend service; typed rule evaluators over the Pydantic-validated policy document |
| CI / VCS | GitHub, GitHub Actions with Claude Code Action; pull-request-only merges into `main` |
| Run | `./init.sh` (backend :8000, frontend :4200) |

### 8.2 Layering

The architecture is strictly layered: Types → Config → Repository → Service → API → UI, with one-way dependencies (`.claude/architecture.md`). Product logic is data. No service may contain a product-specific `if`.

### 8.3 Main backend services

- **Policy service:** reads the active version; validates and publishes new versions (append-only); reads version history.
- **Rules engine:** evaluates eligibility (hard rules), score bands, the document checklist and reason codes against a given policy version.
- **Scoring service:** the deterministic score stub. It calls the bureau stub for flags.
- **Application service:** intake and the state machine.
- **Document service:** stub upload (metadata only), verification, re-upload requests.
- **Loan service:** approval, schedule generation (EMI calculator), disbursement, repayment allocation, closure.
- **Delinquency service:** DPD and bucket calculation; the end-of-day job.
- **Admin service:** filtering, overrides, portfolio aggregates.
- **Audit service:** writes the append-only audit log.
- **Clock service:** the simulated business date.
- **Identity:** stub sign-in and role resolution.

### 8.4 Identity (stubbed) — decision G1

- A "Sign in as…" screen lists the seeded users: 2 applicants, 1 Policy Manager, 1 Underwriter, 1 Operations user, 1 Admin. There are no passwords.
- On sign-in, the backend issues an opaque bearer token mapped server-side to the seeded user.
- A FastAPI dependency resolves the user and role on every request and enforces role checks and applicant data ownership.

### 8.5 Business date — decision G2

- A simulated **business date** is stored in the DB. It defaults to the real current date at startup.
- Operations and Admin can advance it.
- DPD, due-date checks and the end-of-day job all use the business date, never the wall clock.
- Operations triggers the end-of-day job from a button or endpoint. There is no background scheduler.

### 8.6 Migrations with an in-memory DB — decision G3

- **Schema:** Alembic migrations run against the fresh in-memory DB on every startup instead of `create_all`. A merged migration is never edited. An architecture test checks a hash manifest of the migration files so that changes can only append.
- **Policy structure:** numbered, append-only policy migrations upgrade a snapshot into a *new* version. Existing versions are never rewritten.
- **Append-only tables** (`policy_versions`, `repayment_schedules` and their instalments, `audit_log`, `decisions`): the repositories expose no update or delete operations, and tests cover this.

### 8.7 API conventions

- REST/JSON under `/api/v1`, plus `GET /health`.
- Money is sent as string-encoded decimals with 2 decimal places. Rates are string decimals.
- Errors use the shape `{ code, message, details }`. `PolicyViolationError` maps to **422** with `code: "POLICY_VIOLATION"` and the reason code(s).
- Every response carries an `X-Correlation-ID` header.
- Endpoints, schemas and status codes are defined in `/design`.

---

## 9. Data Model Overview

Fields and types are finalised in `/design`.

| Entity | Key contents | Notes |
|---|---|---|
| User | id, display name, role (APPLICANT, POLICY_MANAGER, UNDERWRITER, OPERATIONS, ADMIN) | Seeded |
| ApplicantProfile | user id, name, date of birth, synthetic PAN (masked in output), synthetic Aadhaar (masked), declared monthly income | PII fields never logged |
| PolicyVersion | version number, status (ACTIVE / SUPERSEDED), JSON snapshot (products, rules, checklists, reason codes), published by, published at, change note | Append-only; exactly one ACTIVE |
| Product (inside the snapshot) | code, name, min income, age range, amount range, tenure range, annual rate, approve and reject cut-offs, required documents | Configuration, not a table of logic |
| ReasonCode (inside the snapshot) | code, internal description, customer message | Q3 |
| Application | id, applicant, product code, policy version (pinned, A-07), amount, tenure, state, timestamps | State machine §11.1 |
| BureauReport (stub) | application, flags: prior default, recent delinquency, high existing EMI | Derived from the PAN (G4) |
| CreditScore | application, score (300–900), inputs snapshot | Deterministic |
| Decision | application, outcome, reason codes, policy version, decided by (SYSTEM / user), timestamp | Append-only |
| Document | application, document type, status (PENDING / UPLOADED / VERIFIED / REJECTED), rejection reason, filename, size, uploaded at | Metadata only (G7) |
| Override | application, admin, original decision, reason code, comment, policy version, timestamp | AUTO_REJECT only |
| Loan | application, approved amount, rate, tenure, EMI, outstanding principal, outstanding interest, bucket, state | |
| RepaymentSchedule / Instalment | loan, instalment no., due date, EMI, principal, interest, closing balance | Append-only |
| Disbursement | loan, released amount, funding source (stub), operator, timestamp | Single full release (Q4) |
| Repayment | loan, amount, posted by, business date, interest allocated, principal allocated | |
| BusinessDate | current business date, last EOD run | Singleton |
| AuditLog | actor, role, action, entity, entity id, before/after summary (PII-free), policy version, timestamp, correlation id | Append-only |

---

## 10. External Integrations

All integrations are stubs that sit behind repository/adapter interfaces so they could be replaced later.

| Integration | v1 behaviour |
|---|---|
| Credit bureau | **Stub (G4):** flags are derived deterministically from a hash of the synthetic PAN (same PAN, same flags). Applicants can't self-declare them |
| Document storage / OCR | **Stub (G7):** stores metadata only (type, filename, size, time). File content is discarded and never logged |
| Disbursement rails | **Stub:** records funding source (e.g. `NEFT-STUB`, `RTGS-STUB`, `IMPS-STUB`) and returns a synthetic reference |
| GitHub Actions | Runs lint, typecheck, unit/integration tests, architecture tests and Playwright E2E; Claude Code Action on pull requests |

---

## 11. Edge Cases & Constraints

### 11.1 Application lifecycle

`SUBMITTED → SCORED → AUTO_APPROVED | AUTO_REJECTED | MANUAL_REVIEW → (DOCS_PENDING ⇄) DOCS_VERIFIED → APPROVED → DISBURSED → ACTIVE → CLOSED`

- `REJECTED` can be reached from MANUAL_REVIEW or from document verification.
- `OVERRIDDEN` is an audited transition from `AUTO_REJECTED` into document verification. It is not an end state.
- **A-01:** AUTO_APPROVE is the credit decision only. Document verification still comes before final approval.
- **G5:** if any document is REJECTED, the underwriter either **requests re-upload** (the application moves to `DOCS_PENDING` until the applicant re-uploads, then returns to the queue) or **rejects the application** (`REJECTED`, with a reason code).
- Below-minimum income: intake fails with `PolicyViolationError` and **no application or decision is created**.

### 11.2 Business rules

All thresholds are seed values in policy v1 and editable (A-06).

**Seed policy v1:**

| Parameter | Personal | Vehicle | Education |
|---|---|---|---|
| Min monthly income (₹) | 25,000 | 20,000 | 15,000 |
| Age range (years) | 21–58 | 21–65 | 18–35 |
| Loan amount (₹) | 50,000 – 15,00,000 | 1,00,000 – 25,00,000 | 50,000 – 20,00,000 |
| Tenure (months) | 12–60 | 12–84 | 12–120 |
| Annual interest rate | 13.50% | 9.50% | 10.50% |
| Auto-approve score ≥ | 750 | 720 | 700 |
| Auto-reject score < | 600 | 580 | 560 |
| Required documents | ID proof, address proof, 3 salary slips, 6-month bank statement | ID proof, address proof, income proof, vehicle quotation | ID proof, admission letter, fee structure, co-applicant income proof |

(For Education, "co-applicant income proof" is a document type only. Co-applicants are not modelled as entities.)

| ID | Rule |
|---|---|
| BR-01 | Product rules come from the versioned policy document. Exactly one version is ACTIVE. Each decision records the version it used |
| BR-02 | Published versions are immutable and append-only. An edit always creates a new version |
| BR-03 | The document checklist is generated from the product entry in the application's policy version |
| BR-04 | Declared monthly income < product minimum → `PolicyViolationError` (HTTP 422); nothing is persisted |
| BR-05 | The score stub is deterministic, range 300–900. Illustrative formula: base 600 + income-band points + age-band points − penalties for adverse bureau flags (prior default, recent delinquency, high existing EMI) |
| BR-06 | Any hard rule fails (age, amount or tenure out of range) **or** score < reject cut-off → AUTO_REJECT. All hard rules pass **and** score ≥ approve cut-off → AUTO_APPROVE. Otherwise → MANUAL_REVIEW |
| BR-07 | Every decision carries ≥ 1 reason code from its policy version (e.g. `R-AGE-01`, `R-SCR-01`, `R-SCR-02`, `A-OK-01`). Each code has an internal description and a customer message (Q3) |
| BR-08 | Every required document must be marked VERIFIED or REJECTED (rejection needs a reason). Final approval needs all documents VERIFIED |
| BR-09 | EMI = P·r·(1+r)^n / ((1+r)^n − 1), with r = annual rate / 12 and n = tenure in months. Reducing balance, monthly (A-03). `Decimal` arithmetic, ROUND_HALF_UP to 2 decimal places. **The final instalment absorbs rounding** so Σ principal = P and Σ (principal + interest) = total payable |
| BR-10 | Repayment schedules are append-only |
| BR-11 | Disbursement is a single full release (Q4). It records the released amount (= approved amount; validation rejects more than approved), funding source (stub), operator and timestamp |
| BR-12 | Repayments are allocated to interest due first, then principal. Any excess reduces outstanding principal (A-04). Every posting triggers bucket recalculation |
| BR-13 | Bucket by DPD of the oldest unpaid instalment, measured against the **business date**: CURRENT = 0, DPD-30 = 1–30, DPD-60 = 31–60, DPD-90 = 61–90, NPA > 90. Recalculated on each posting and by the end-of-day job |
| BR-14 | An Admin may override **AUTO_REJECT only** (Q1), with a mandatory comment and reason code. Audited with user ID, timestamp, original decision and policy version |
| BR-15 | PAN, Aadhaar and salary-document content never appear in logs. Identifiers are masked in all output except the entry form |
| BR-16 | An in-flight application stays on the policy version it was scored under. New versions apply only to new applications (A-07) |
| BR-17 | A loan closes automatically when outstanding principal + interest reaches zero (A-05) |
| BR-18 | Publishing a version needs a single Policy Manager. No maker–checker (Q2). The publish is audited |
| BR-19 | Policy Editor validation: min < max for age, amount and tenure; reject cut-off < approve cut-off, both within 300–900; rate > 0; ≥ 1 required document; reason codes referenced by rules must exist; product codes unique |
| BR-20 | Schedule dates (G6): the schedule is generated at approval. Instalment 1 falls due one month after the approval business date, and monthly after that. Disbursement is assumed to happen on the approval business date. A later disbursement doesn't change the schedule (demo simplification, required by the append-only rule) |

### 11.3 Acceptance criteria

| AC | Requirement |
|---|---|
| AC-01 | **Given** policy v1 with Personal, Vehicle and Education, **when** the catalogue is requested, **then** all three are returned with distinct rule sets and the policy version |
| AC-02 | **Given** a selected product, **when** an application is started, **then** the document checklist matches that product's entry in the policy version |
| AC-03 | **Given** fixed age, income and bureau flags, **when** scored repeatedly, **then** the same score is returned every time |
| AC-04 | **Given** a scored application, **when** underwriting runs, **then** the outcome is AUTO_APPROVE, AUTO_REJECT or MANUAL_REVIEW with reason codes from the pinned policy version |
| AC-05 | **Given** income below the product minimum, **when** submitted, **then** `PolicyViolationError` is raised (HTTP 422, `POLICY_VIOLATION`) and nothing is persisted |
| AC-06 | **Given** an application in the verification queue, **when** an underwriter marks a document, **then** it is VERIFIED or REJECTED (with reason) and the action is audited |
| AC-07 | **Given** an approved loan, **when** the schedule is generated, **then** EMI follows BR-09 and Σ principal + Σ interest = total payable |
| AC-08 | **Given** an approved loan, **when** disbursed, **then** the released amount and stub funding source are recorded |
| AC-09 | **Given** an active loan, **when** a repayment is posted, **then** outstanding principal falls and the bucket is recalculated per BR-13 |
| AC-10 | **Given** applications exist, **when** an Admin filters by status or product and overrides an AUTO_REJECT with comment and reason code, **then** the list filters correctly and the override is audited |

**Supporting functions:**
- Policy Editor: view active version, edit, validate, publish, view history.
- End-of-day bucket job.
- Business-date advance.
- Admin portfolio dashboard: totals by product; count and amount per bucket including NPA; total overdue.
- Admin audit log view.
- Applicant Track view: status, missing or rejected documents, decision with customer-facing reason messages.

### 11.4 Non-functional requirements

| ID | Requirement |
|---|---|
| NFR-01 | Money is `decimal.Decimal` in the backend and string decimals in the API. Never float |
| NFR-02 | Policy versions, schedules, decisions and the audit log are append-only |
| NFR-03 | PAN, Aadhaar and salary-document content never logged; masking component + log-scan test |
| NFR-04 | Auth at the API layer (FastAPI dependency). Underwriter, Ops, Admin and Policy Manager actions audited with user ID and timestamp |
| NFR-05 | Alembic and policy migrations are append-only (hash-manifest test) |
| NFR-06 | Structured JSON logs with a request correlation ID |
| NFR-07 | `GET /health` returns 200 within 1 s of startup |
| NFR-08 | Architecture rules enforced as automated tests: policy immutability, EMI invariant, layering, no float money, migrations append-only |
| NFR-09 | Applicant screens are responsive down to 360 px. Staff screens are desktop-first (≥ 1280 px) |
| NFR-10 | Single-command local start (`./init.sh`) with seed data: policy v1 (3 products), seeded users, about 20 synthetic applications designed for about 65% automatic decisions with all three outcomes per product, and some backdated active loans covering every bucket including NPA (G8) |
| NFR-11 | Performance at demo scale: p95 API latency < 500 ms with seed data volumes (G10) |
| NFR-12 | Accessibility: WCAG 2.1 AA (G9) |
| NFR-13 | Code quality as in `CLAUDE.md`: TDD, coverage ≥ 80% floor, mypy strict / TS strict, functions < 50 lines, files < 300 lines |

### 11.5 Operational constraints

- Learning/demo capstone with synthetic data only, single currency (INR), 20-hour time box.
- No hand-written production code. The spec is the source of truth. Pull-request-only merges on GitHub, with no direct commits to `main`.
- **In-memory DB:** all data, including policy versions published at runtime, is reset on restart. Seed data reloads at startup. Accepted for v1.

### 11.6 Likely failure modes and mitigations

| Risk / failure | Mitigation |
|---|---|
| EMI rounding drift breaks the invariant | Final-instalment adjustment (BR-09), invariant test, precision hook blocking float money |
| A policy edit mutates history | Append-only repository (no update or delete), immutability test |
| PII leaks into logs | Masking component, log-scan test, detect hook |
| An invalid policy is published (e.g. cut-offs reversed) | BR-19 validation in the service, mirrored in the Policy Editor forms |
| A demo restart loses published versions and new data | Documented and accepted; seed reload makes the demo repeatable |
| DPD looks wrong because of wall-clock time | All date logic uses the business date (G2) |
| Concurrent publishes create two ACTIVE versions | Publish runs in one transaction; uniqueness constraint on ACTIVE status |
| Scope creep (late fees, collections, form builder, Rule Builder) | Out-of-scope list in §5.2 |
| Time-box overrun | MVP-first sprint order (§6) |

---

## 12. UI Context

| Screen | Role | Purpose |
|---|---|---|
| Sign in as… | All | Pick a seeded user (stub identity) |
| Apply | Applicant | Choose a product (catalogue shows key terms), enter details (amount, tenure, income, DOB, synthetic PAN/Aadhaar), see the checklist, upload documents (stub), submit; inline 422 policy-violation message |
| Track | Applicant | Status timeline, missing or rejected documents with re-upload, decision with customer messages |
| Repay | Applicant | Loan summary, schedule, outstanding amount, bucket, post a repayment |
| Policy Editor | Policy Manager | Active version view; typed forms per product (thresholds, checklist), reason-code table, add product, validation errors, publish with change note, version history (read-only older versions) |
| Underwriter Workbench | Underwriter | Queue (MANUAL_REVIEW, awaiting verification), application detail with score, bureau flags, reason codes and policy version; per-document verify or reject; approve, reject or request re-upload |
| Disbursement | Operations | Approved loans awaiting disbursement; record the stub funding source |
| Repayment / Operations | Operations | Post repayment for a loan; show the business date and advance it; run the end-of-day job and show the result summary |
| Admin Dashboard | Admin | Application list with status and product filters; override AUTO_REJECT (comment + reason code); portfolio totals by product and bucket, total overdue; audit log view |

- **Design system (G9):** Angular Material with a neutral banking theme. No external design references or brand guide.
- **Viewports:** applicant screens are responsive down to 360 px; staff screens are desktop-first at 1280 px and up.
- **Accessibility:** WCAG 2.1 AA (keyboard navigation, labelled form controls, sufficient contrast, status not conveyed by colour alone).
- **Money display:** ₹ with Indian digit grouping (e.g. ₹15,00,000.00). PAN and Aadhaar are shown masked (e.g. `XXXXX1234X`, `XXXX XXXX 1234`).

---

## 13. Open Questions

All of the source document's open questions and interview gaps are resolved (Appendix D). **No open questions remain for v1.** Items left for `/design`:
- Exact REST endpoints, request and response schemas, and status codes.
- The exact score-stub band tables (BR-05). These must be chosen so the seed set gives ≥ 60% automatic decisions.
- The structure of the policy-document JSON schema.

---

## Appendix D — Decision Log (interview outcomes, 2026-12-11/12)

| ID | Question | Decision |
|---|---|---|
| B1 | Rule Builder vs Policy Editor | Form-based Policy Editor; no visual Rule Builder in v1 |
| B2 | Source stack wording | Translated to FastAPI / `Decimal` / in-memory SQLite / Angular; `PolicyViolationError` → HTTP 422 |
| B3 | Git host | **GitHub**: GitHub Actions with Claude Code Action; pull requests |
| B4 / C | Policy file vs DB | **Option 1:** typed policy documents in an append-only DB table, seeded from `policy-v1.json`; versions published at runtime are lost on restart (accepted); no export in v1 |
| Q1 | Override scope | AUTO_REJECT only |
| Q2 | Maker–checker on publish | No; a single Policy Manager, audited |
| Q3 | Reason-code wording for applicants | Each code has an internal description and a customer message; applicants see the customer message |
| Q4 | Tranche disbursement | No; single full release |
| A-01…A-07 | Assumptions | All confirmed as written in the source document (A-07 recorded as BR-16, A-05 as BR-17) |
| G1 | Stub identity | "Sign in as…" seeded users, opaque bearer token, role checked at the API layer |
| G2 | As-of date for DPD and EOD | Simulated business date in the DB; Ops/Admin advance it; EOD job triggered manually |
| G3 | In-memory DB vs append-only migrations | Alembic runs at startup; hash-manifest test; append-only policy migrations; repositories without update or delete for append-only tables |
| G4 | Source of credit flags | Bureau stub derives them deterministically from the synthetic PAN |
| G5 | Rejected document | Underwriter requests re-upload (`DOCS_PENDING`) or rejects the application |
| G6 | Schedule dates | Generated at approval; first due date one month after the approval business date |
| G7 | Upload stub | Metadata only; content discarded, never logged |
| G8 | Seed applications | About 20 synthetic applications, about 65% automatic, all outcomes per product; backdated loans covering every bucket |
| G9 | UI design | Angular Material neutral theme, no design references, WCAG 2.1 AA |
| G10 | Performance | p95 < 500 ms at demo scale; health 200 within 1 s |

## Appendix E — Glossary

| Term | Meaning |
|---|---|
| EMI | Equated Monthly Instalment |
| DPD | Days Past Due (measured against the business date) |
| NPA | Non-Performing Asset (> 90 DPD) |
| Policy version | Immutable snapshot of all product rules; exactly one is ACTIVE |
| Reason code | Policy-defined code explaining a decision, with internal and customer texts |
| Business date | Simulated system date used for all date-dependent logic |
| PAN / Aadhaar | Indian tax ID / national ID (synthetic values only) |
| PR | GitHub pull request |
