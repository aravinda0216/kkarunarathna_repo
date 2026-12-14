# TrueLend — Business Requirements Document (BRD)

**Loan Origination & Underwriting System for Horizon Bank**

| Field | Value |
|---|---|
| Business case | BC-AINE-003 — Loan Origination & Underwriting System |
| Domain | Banking — Retail Lending |
| Client (fictional) | Horizon Bank |
| Document path | `docs/business-case.md` (read by the reviewer plugin) |
| Status | Draft v0.1, pending confirmation in the `/brd` interview |
| Source | AI-Native Engineer Capstone brief BC-AINE-003, Sections 3, 5 and 6 |

> **Nature of this project.** TrueLend is a capstone demonstration system, not a production bank platform. All data is synthetic. Compliance features are limited to what the brief requires: an audit trail, append-only policy and schedule records, and PII-safe logging. Real regulatory reporting, bureau integration and payment rails are stubbed or out of scope.

---

## 1. Executive Summary

Horizon Bank cannot launch or change a loan product without a software release. Product rules (eligibility thresholds, rates, tenures, document lists) are written into the code, so every change waits on developers. Underwriting decisions also vary by underwriter and cannot be traced to the policy that applied when the decision was made.

TrueLend replaces this with a **policy-driven platform**. Each product's rules live in a **versioned policy file**. Business users edit that file through a Policy Editor, and the system applies whichever version is active. The platform covers the full lifecycle: **apply → score → underwrite → verify documents → approve → disburse → repay → track delinquency**. Every automated decision records reason codes and the policy version that produced it.

---

## 2. Business Problem (Why)

### 2.1 Problems today

| # | Problem | Impact | Who feels it most |
|---|---|---|---|
| P1 | Launching a new loan product, or changing a threshold such as minimum income or interest rate, needs code changes and a release cycle | It takes weeks to get to market, and the bank cannot react to competitors or to changes in risk appetite | **Retail Lending Product team** |
| P2 | Underwriting decisions are made by hand and vary between underwriters | Similar applicants get different outcomes, and there is credit-risk and fairness exposure | **Credit Risk / Underwriting** |
| P3 | Decisions cannot be traced to the policy that applied at the time | Weak audit defence, and overrides go unexplained | **Credit Risk, Internal Audit** |
| P4 | Required documents are not standardised per product | Applications arrive incomplete, causing rework and delay | **Underwriting, Applicants** |
| P5 | Repayment schedules and delinquency buckets are worked out by hand or in spreadsheets | EMI rounding errors, late NPA identification, no portfolio view | **Operations, Credit Head** |

### 2.2 Business owner

- **Primary owner:** Head of Retail Lending (product and policy).
- **Co-owner:** Chief Credit Officer (underwriting policy, overrides, NPA).

### 2.3 Value proposition

1. **Speed:** a product or threshold change becomes a policy edit (minutes) rather than a release (weeks).
2. **Consistency:** the same input and the same policy version always give the same decision.
3. **Traceability:** every decision, document verification and override is tied to a policy version, a user and a timestamp.
4. **Accuracy:** EMI and interest are computed in fixed-point decimal, with a provable invariant (principal + interest = total payable).
5. **Visibility:** a portfolio view by product and delinquency bucket.

---

## 3. Goals and Success Metrics

### 3.1 Business goals

- G1. Launch and change loan products without code changes.
- G2. Automate the clear-cut decisions so underwriters only handle the grey zone.
- G3. Make every decision explainable and auditable.
- G4. Track repayment health (DPD/NPA) automatically.

### 3.2 Success metrics (90-day horizon)

Targets apply to the demo environment with seed and synthetic data.

| ID | Metric | Target | How measured |
|---|---|---|---|
| SM-01 | Time to change a product threshold (e.g. minimum income) and have it take effect | **< 15 minutes, zero code changes, zero redeploys** | Policy Editor creates a new version; the next application is evaluated against it |
| SM-02 | Time to add a new product (4th product) | **< 1 day, configuration only** | New product entry in the policy file appears in the catalogue and is evaluated |
| SM-03 | Share of applications decided automatically (AUTO_APPROVE + AUTO_REJECT) | **≥ 60%** on the synthetic application set | Decision log |
| SM-04 | Decisions carrying reason codes and a policy version | **100%** | Decision records |
| SM-05 | Decision determinism | **100%**: same input + same policy version → same decision | Repeat-run test |
| SM-06 | EMI schedule accuracy | Σ principal = loan amount exactly; Σ (principal + interest) = total payable, to ₹0.01 | Invariant test (AC-07, NFR-08) |
| SM-07 | Underwriter actions and overrides audited | **100%** with user ID, timestamp, reason | Audit log |
| SM-08 | PII (PAN, Aadhaar, salary docs) in logs | **0 occurrences** | Log scan test (NFR-03) |
| SM-09 | Acceptance criteria passing | **AC-01 to AC-10 all green** in CI | AC-tagged tests |

**Capstone success:** rubric score ≥ 90 (Distinction), at least 3 PR-driven merges, zero direct commits to `main`.

---

## 4. Project Nature and Constraints

| Item | Decision |
|---|---|
| Type | **Learning/demo capstone**, not a production system |
| Data | Synthetic only (Synthetic-Data Rule); no real customer data |
| Currency | Single currency (INR); no multi-currency or FX |
| Compliance depth | Brief NFRs only: audit trail, append-only policy and schedules, PII-safe structured logs, auth boundary at the controller layer. No RBI regulatory reporting, KYC/AML integration or data-residency work |
| Integrations | All stubbed: credit bureau, document OCR, disbursement rails (NEFT/RTGS/IMPS) |
| Database | In-memory (H2/SQLite) is acceptable; schema and policy migrations are append-only |
| Engineering rules | No hand-written production code (agent-generated only); spec is truth; PR-only merges |
| Deployment | Local single-command start with seed data (3 products + sample applications) |

---

## 5. Stakeholders and Users

### 5.1 User roles (v1)

| Role | Uses the system to… | Key screens | In v1? |
|---|---|---|---|
| **Applicant (customer)** | Choose a product, upload documents (stub), submit, track status, view schedule, post repayments | Apply, Track, Repay | **Yes, self-service** |
| **Product / Policy Manager** (business analyst) | Edit per-product thresholds and parameters; publish a new policy version | Policy Editor | Yes |
| **Underwriter / Credit Officer** | Work the application queue, verify documents, review MANUAL_REVIEW cases, decide | Underwriter Workbench | Yes |
| **Operations** | Trigger disbursement, record funding source, post repayments for customers, run end-of-day bucket job | Disbursement, Repayment | Yes |
| **Admin / Credit Head** | List and filter applications, override AUTO_REJECT with comment and reason code, view the portfolio dashboard | Admin Dashboard | Yes |
| Loan officer (assisted, branch-captured applications) | Enter applications for walk-in customers | n/a | **No, deferred.** Applicants self-serve in v1 |
| Internal Audit | Read audit trail | n/a (read via admin/audit log) | Indirect |

### 5.2 Access rules

- Authentication is enforced at the controller layer (NFR-04). Simple role-based access with stubbed identities is acceptable.
- Applicants see only their own applications and loans.
- Only Policy Managers can publish policy versions. Only Admins can override. Every Underwriter and Admin action is audited.

---

## 6. Scope

### 6.1 In scope (v1)

| Area | Capability | ACs |
|---|---|---|
| Product catalogue | Three products (Personal, Vehicle, Education) loaded from a versioned policy file, each with its own rule set | AC-01 |
| Application intake | Apply for a product; generate a per-product document checklist; reject below-minimum income | AC-02, AC-05 |
| Credit scoring (stub) | Deterministic score from age, income and credit-history flags | AC-03 |
| Underwriting | AUTO_APPROVE / AUTO_REJECT / MANUAL_REVIEW with reason codes from the active policy version | AC-04 |
| Document verification | Underwriter queue; mark each document VERIFIED / REJECTED with reason | AC-06 |
| Repayment schedule | EMI schedule generated on approval; append-only | AC-07 |
| Disbursement (stub) | Record released amount and funding source | AC-08 |
| Repayment & delinquency | Post repayments, reduce outstanding principal, recalculate bucket; end-of-day bucket job | AC-09 |
| Admin | List and filter applications; audited override of AUTO_REJECT; portfolio dashboard | AC-10 |
| Policy Editor | Edit thresholds per product; publishing creates a new immutable policy version | AC-01, NFR-02 |

### 6.2 Scoping decisions (answers to the brainstorm questions)

**What "no code changes" covers.** In v1 the following are configuration, held in the versioned policy file and editable without code:
- Per-product **thresholds and parameters**: minimum income, age range, score cut-offs, tenure range, interest rate, loan amount limits.
- The **required-document checklist** per product.
- **Reason codes** and their descriptions.
- **Adding a new product** that reuses the existing rule types (a new entry in the policy file).

The following are **not** configurable in v1 and need code: new application **form fields**, new **workflow steps or states**, and new **rule types** (logic the rule engine does not already support).

**Who writes rules.** Business users (Policy Managers) use a **form-based Policy Editor** with typed, validated fields per product. They do not write JSON, and there is no visual drag-and-drop Rule Builder in v1. Each publish produces a new versioned policy file. Engineers change policy-file *structure* only through specs and PRs, using an append-only policy migration.

**Repayment scope.** v1 goes beyond generating the schedule:
- Generate the EMI schedule on approval.
- **Record repayments** and reduce outstanding principal.
- **Recalculate delinquency buckets** (on each posting and in the end-of-day job).
- **Close the loan** automatically when outstanding principal and interest reach zero (assumption A-05).

**Late fees, penal interest, prepayment/foreclosure charges and collections workflows are out of scope.**

### 6.3 Out of scope

- Real credit bureau integration (CIBIL etc.); a deterministic stub is used.
- Real document OCR or extraction; upload is a stub.
- Real disbursement rails (NEFT/RTGS/IMPS); the response is stubbed.
- Collections and recovery workflow, late fees, penal interest.
- Multi-currency and FX.
- Production deployment, secret management, multi-region, distributed locking.
- Loan-officer assisted channel, co-applicants and guarantors, top-up loans, restructuring.

---

## 7. Business Process

### 7.1 End-to-end lifecycle

```mermaid
flowchart LR
    A[Applicant selects product] --> B[Checklist generated from policy]
    B --> C[Upload documents - stub]
    C --> D{Income >= product minimum?}
    D -- No --> X[PolicyViolationException<br/>application not accepted]
    D -- Yes --> E[Credit score stub]
    E --> F{Underwriting rules<br/>active policy version}
    F -- AUTO_APPROVE --> G[Document verification]
    F -- MANUAL_REVIEW --> H[Underwriter review]
    F -- AUTO_REJECT --> R[Rejected + reason codes]
    R -. Admin override with comment + reason, audited .-> G
    H -- Approve --> G
    H -- Reject --> R
    G -- All VERIFIED --> I[Approved: EMI schedule generated]
    G -- Any REJECTED --> H
    I --> J[Disbursement - stub funding source]
    J --> K[Active loan: repayments posted]
    K --> L[EOD bucket recalculation]
    L --> K
    K -- Outstanding = 0 --> M[Closed]
```

### 7.2 Application states

`SUBMITTED → SCORED → AUTO_APPROVED | AUTO_REJECTED | MANUAL_REVIEW → DOCS_VERIFIED → APPROVED → DISBURSED → ACTIVE → CLOSED`, with `REJECTED` reachable from review or verification. `OVERRIDDEN` is recorded as an audited transition from `AUTO_REJECTED`; it is not a separate end state.

> Assumption A-01: on AUTO_APPROVE, document verification still runs before final approval and schedule generation. Automatic approval covers the *credit* decision only.

---

## 8. Business Rules

All thresholds below are **illustrative seed values** held in policy version `v1`. They are not hard-coded.

### 8.1 Product catalogue (seed policy v1)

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

### 8.2 Rules

| ID | Rule | AC/NFR |
|---|---|---|
| BR-01 | Every product's rules come from a **versioned policy file**. Exactly one version is active; each decision records the version it used. | AC-01, AC-04 |
| BR-02 | Published policy versions are **immutable and append-only**. An edit always creates a new version and never updates or deletes an old one. | NFR-02, NFR-05 |
| BR-03 | The document checklist for an application is generated from the selected product's policy entry. | AC-02 |
| BR-04 | If declared monthly income < product minimum, intake fails with `PolicyViolationException`. No application or decision is created. | AC-05 |
| BR-05 | The credit score stub is **deterministic**: the same age, income and credit-history flags always give the same score (range 300–900). Illustrative formula: base 600 + income-band points + age-band points − penalties for adverse flags (prior default, recent delinquency, high existing EMI). | AC-03 |
| BR-06 | Decision: if any hard rule fails (age out of range, amount or tenure outside limits) or score < reject cut-off → **AUTO_REJECT**. If all hard rules pass and score ≥ approve cut-off → **AUTO_APPROVE**. Otherwise → **MANUAL_REVIEW**. | AC-04 |
| BR-07 | Every decision carries ≥1 **reason code** defined in the active policy version (e.g. `R-AGE-01` age out of range, `R-SCR-01` score below cut-off, `R-SCR-02` score in review band, `A-OK-01` all criteria met). | AC-04 |
| BR-08 | Each required document must be marked **VERIFIED** or **REJECTED** (rejection needs a reason) by an underwriter. Final approval needs all documents VERIFIED. | AC-06 |
| BR-09 | **EMI** = P × r × (1+r)^n / ((1+r)^n − 1), where P = principal, r = annual rate / 12, n = tenure in months. Monetary values are fixed-point decimal and rounded HALF_UP to 2 decimal places. The **final instalment absorbs rounding** so that Σ principal = P and Σ (principal + interest) = total payable. | AC-07, NFR-01, NFR-08 |
| BR-10 | Generated repayment schedules are **append-only**: never updated or deleted. | NFR-02 |
| BR-11 | Disbursement records released amount, funding source (stub), timestamp and operator. Released amount ≤ approved amount. | AC-08 |
| BR-12 | A repayment is applied first to interest due and then to principal (assumption A-04). It reduces outstanding principal and triggers bucket recalculation. | AC-09 |
| BR-13 | **Delinquency buckets** by days past due (DPD) of the oldest unpaid instalment: CURRENT = 0; DPD-30 = 1–30; DPD-60 = 31–60; DPD-90 = 61–90; **NPA > 90** (aligned with the 90-day NPA norm). Recalculated on each posting and by the end-of-day job. | AC-09 |
| BR-14 | An Admin may override **AUTO_REJECT only**, with a mandatory comment and reason code. The override is audited with user ID, timestamp, original decision and policy version. | AC-10, NFR-04 |
| BR-15 | PAN, Aadhaar and salary-document content are **never written to logs**. Identifiers are masked in any output. | NFR-03 |

---

## 9. Functional Requirements (mapped to acceptance criteria)

| AC | Requirement (testable) | Feature spec |
|---|---|---|
| AC-01 | **Given** policy file v1 with Personal, Vehicle and Education, **when** the catalogue is requested, **then** all three products are returned with distinct rule sets and the policy version. | `product-catalog_spec.md` |
| AC-02 | **Given** a selected product, **when** an application is started, **then** the required-document checklist matches that product's policy entry. | `application-intake_spec.md` |
| AC-03 | **Given** fixed age, income and credit flags, **when** scored repeatedly, **then** the same score is returned every time. | `underwriting_spec.md` |
| AC-04 | **Given** a scored application, **when** underwriting runs, **then** the outcome is AUTO_APPROVE, AUTO_REJECT or MANUAL_REVIEW with reason codes from the active policy version. | `underwriting_spec.md` |
| AC-05 | **Given** income below the product minimum, **when** the application is submitted, **then** `PolicyViolationException` is raised. | `application-intake_spec.md` |
| AC-06 | **Given** an application in the verification queue, **when** an underwriter marks a document, **then** it is VERIFIED or REJECTED (with reason) and audited. | `underwriting_spec.md` |
| AC-07 | **Given** an approved loan, **when** the schedule is generated, **then** EMI follows BR-09 and Σ principal + Σ interest = total payable. | `repayment_spec.md` |
| AC-08 | **Given** an approved loan, **when** disbursed, **then** the released amount and stubbed funding source are recorded. | `disbursement_spec.md` |
| AC-09 | **Given** an active loan, **when** a repayment is posted, **then** outstanding principal falls and the bucket is recalculated per BR-13. | `repayment_spec.md` |
| AC-10 | **Given** applications exist, **when** an Admin filters by status or product and overrides an AUTO_REJECT with comment and reason code, **then** the list filters correctly and the override is audited. | `admin_spec.md` |

### 9.1 Supporting functions

- **Policy Editor:** view the active version, edit thresholds per product, validate (e.g. min age < max age, cut-offs ordered), publish as a new version, view version history.
- **Repayment Scheduler:** end-of-day job recalculates buckets across all active loans.
- **Admin Dashboard:** portfolio totals by product, count and amount per bucket (incl. NPA), total overdue.
- **Applicant Track view:** status, missing documents, decision, reason codes (plain-language descriptions).

---

## 10. Non-Functional Requirements

| ID | Requirement |
|---|---|
| NFR-01 | Money is fixed-point (`BigDecimal`/`decimal`), never floating-point |
| NFR-02 | Policy versions and repayment schedules are append-only |
| NFR-03 | PAN, Aadhaar and salary documents never logged |
| NFR-04 | Auth boundary at the controller layer; underwriter and admin actions audited with user ID and timestamp |
| NFR-05 | DB and policy migrations are append-only |
| NFR-06 | Structured JSON logs with request correlation IDs |
| NFR-07 | Health endpoint returns 200 within 1 s of startup |
| NFR-08 | Architecture rules enforced as automated tests (policy immutability, EMI invariant, layering) |
| NFR-09 | At least one responsive frontend layout (applicant screens usable on mobile width) |
| NFR-10 | Single-command local start with seed data (3 products + sample applications) |

---

## 11. Assumptions, Dependencies and Risks

### 11.1 Assumptions (confirm in interview)

| ID | Assumption |
|---|---|
| A-01 | AUTO_APPROVE is a credit decision; document verification still precedes final approval. |
| A-02 | Applicants self-serve in v1; no loan-officer assisted channel. |
| A-03 | Interest is reducing-balance, monthly compounding; single currency INR. |
| A-04 | Repayments are allocated interest-first, then principal; overpayment beyond the due amount reduces principal. |
| A-05 | A loan auto-closes when total outstanding reaches zero. |
| A-06 | Seed thresholds in §8.1 are illustrative and can be changed via the Policy Editor. |
| A-07 | An in-flight application stays on the policy version it was scored under. New versions apply to new applications only. |

### 11.2 Dependencies

- Claude Harness Engine plugin (agent substrate, sprint loop).
- Playwright MCP (UI validation by the evaluator).
- GitHub Actions with Claude Code Action.

### 11.3 Risks

| Risk | Mitigation |
|---|---|
| EMI rounding drift breaks the invariant | Final-instalment adjustment (BR-09), invariant architecture test, precision hook blocking float arithmetic |
| A policy edit mutates history | Append-only store, immutability hook and architecture test |
| PII leaks into logs | Log-masking component, log-scan test, hook |
| Scope creep (late fees, collections, form builder) | Explicit out-of-scope list in §6.3 |
| 20-hour time box | Sprint order: catalogue → intake + underwriting → disbursement + repayment → admin + overrides |

---

## 12. Open Questions

1. Should Admins also be able to override **MANUAL_REVIEW** or **AUTO_APPROVE** outcomes, or only AUTO_REJECT as the brief says?
2. Is a second-level approval (maker–checker) needed for publishing a policy version, or is a single Policy Manager enough for the demo?
3. Should applicants see reason-code text as written, or a softened customer-facing wording?
4. Should partial disbursement (tranches, e.g. Education) be supported, or always a single full release?

---

## 13. Glossary

| Term | Meaning |
|---|---|
| EMI | Equated Monthly Instalment |
| DPD | Days Past Due |
| NPA | Non-Performing Asset (> 90 DPD) |
| Policy version | Immutable snapshot of all product rules; one is active at a time |
| Reason code | Policy-defined code explaining a decision outcome |
| PAN / Aadhaar | Indian tax ID / national ID (synthetic values only) |
