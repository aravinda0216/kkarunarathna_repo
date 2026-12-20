# TrueLend: API Contracts

Source: `specs/brd/brd.md` v1.0 §8.7, `specs/stories/*.md`. Produced by `/design` on 2026-12-12.
Machine-readable companion: `specs/design/api-contracts.schema.json` (OpenAPI 3.0.3). Entity storage: `data-models.md`.

Base URL (local): `http://localhost:8000`. All business endpoints live under `/api/v1`; `GET /health` is unversioned.

---

## 1. Shared conventions

### 1.1 Headers

| Header | Direction | Rule |
|---|---|---|
| `Authorization: Bearer <token>` | request | Required on every endpoint except `GET /health`, `GET /api/v1/auth/users`, `POST /api/v1/auth/sign-in`. Missing/unknown/revoked token -> 401 `UNAUTHENTICATED`. |
| `X-Correlation-ID` | request (optional), response (always) | If the request supplies a value (1..128 chars of `[A-Za-z0-9-_.]`) it is echoed; otherwise a new UUID4 is generated. Present on every response including errors and `/health` (E1-S4 AC2). Logged on every log line and stored on audit rows. |
| `Content-Type: application/json` | both | All bodies are JSON except the document upload (`multipart/form-data`). |

The Angular `authInterceptor` adds `Authorization`; `correlationIdInterceptor` adds a fresh `X-Correlation-ID` per request.

### 1.2 Field and value conventions

- JSON field names are `snake_case`. A resource's own identifier is `id`; references to other resources are `<entity>_id` (`application_id`, `loan_id`, `document_id`).
- Ids are strings (`APP-000021`, `LN-000003`, `u-applicant-1`). `policy_version` is an integer.
- **Money** is a JSON string. Responses always carry exactly 2 dp (`"1500000.00"`). Requests accept `^\d{1,12}(\.\d{1,2})?$` (e.g. `"8884.88"`, `"600"`). A JSON number for a money field -> 422 `VALIDATION_ERROR` (E5-S5 AC3, E8-S4 AC2).
- **Rates** are strings with 2 dp, annual percent (`"13.50"`).
- **Dates** `*_date` / `*_on` are ISO `YYYY-MM-DD` business dates. **Timestamps** `*_at` are ISO-8601 UTC (`2026-12-12T10:15:02Z`).
- Enum values are UPPER_SNAKE (see `data-models.md` §1.1). Funding sources keep their literal hyphenated values `NEFT-STUB`, `RTGS-STUB`, `IMPS-STUB`.
- PAN and Aadhaar are accepted raw only in `POST /applications` and are only ever returned masked as `pan_masked` (`XXXXX1234X`) and `aadhaar_masked` (`XXXX XXXX 9012`).
- Role-dependent redaction: for `APPLICANT` callers `score`, `bureau_flags`, `override` and every `internal_description` are `null`.

### 1.3 Pagination envelope

Every collection endpoint accepts `limit` (1..200, default 50) and `offset` (>= 0, default 0) and returns:

```json
{ "items": [ ... ], "total": 137, "limit": 50, "offset": 0 }
```

The schedule (`GET /loans/{id}/schedule`) and the catalogue are whole resources, not paginated collections.

### 1.4 Error envelope

```json
{ "code": "POLICY_VIOLATION", "message": "Application violates product policy", "details": { "reason_codes": ["R-INC-01"] } }
```

| HTTP | `code` | When | `details` |
|---|---|---|---|
| 401 | `UNAUTHENTICATED` | Missing/invalid/revoked bearer token | `{}` |
| 403 | `FORBIDDEN` | Signed in but role not allowed (`require_roles`) | `{"required_roles": ["ADMIN"]}` |
| 404 | `NOT_FOUND` | Resource missing **or** owned by another applicant (no existence leak) | `{"entity": "application", "id": "APP-000099"}` |
| 409 | `INVALID_STATE` | `InvalidStateTransitionError` (state machine, double disbursement, posting to CLOSED loan) | `{"from_state": "AUTO_APPROVED", "to_state": "APPROVED"}` or `{"entity_state": "ACTIVE"}` |
| 422 | `VALIDATION_ERROR` | Request schema errors (FastAPI `RequestValidationError`) and domain `ValidationError` | `{"errors": [{"field": "amount", "message": "Must be a decimal string"}]}`; policy validation uses `{"errors": [{"product_code": "PERSONAL", "field": "min_age", "message": "..."}]}` |
| 422 | `POLICY_VIOLATION` | `PolicyViolationError` (income below minimum, BR-04) | `{"reason_codes": ["R-INC-01"], "customer_messages": ["Your monthly income is below the minimum required for this product."]}` |
| 429 | `RATE_LIMITED` | Reserved; not emitted in v1 (see §1.6) | `{"retry_after_seconds": 30}` |
| 500 | `INTERNAL_ERROR` | Unhandled exception. Generic message, no stack trace or payload (E1-S4 AC4) | `{}` |

### 1.5 Roles

`APPLICANT`, `POLICY_MANAGER`, `UNDERWRITER`, `OPERATIONS`, `ADMIN`. "Any" below means any signed-in role. "Owner" means an `APPLICANT` may access only resources where `applicant_id` equals their user id (otherwise 404).

### 1.6 Rate limits (nominal)

TrueLend runs locally at demo scale, so v1 **does not enforce** rate limits; the groups below are the documented contract a production deployment would enforce (per token, or per client IP for unauthenticated calls). Exceeding them would return 429 `RATE_LIMITED` with `Retry-After`.

| Group | Limit | Endpoints |
|---|---|---|
| `PUBLIC` | 60 / min / IP | health, auth users, sign-in |
| `READ` | 300 / min / token | all GETs |
| `WRITE` | 60 / min / token | applications, documents, underwriting, repayments, disbursement, override, sign-out |
| `UPLOAD` | 30 / min / token | document upload |
| `ADMIN_BATCH` | 10 / min / token | policy validate/publish, business-date advance, EOD |

---

## 2. Shared response objects

Referenced by name in the endpoint sections. Full JSON Schema in `api-contracts.schema.json#/components/schemas`.

```text
UserView            { id, display_name, role }
ApplicantProfileView{ full_name, date_of_birth, declared_monthly_income, pan_masked, aadhaar_masked }
MeView              { id, display_name, role, profile: ApplicantProfileView | null }
BusinessDateView    { business_date, last_eod_business_date | null, last_eod_run_at | null }
RequiredDocument    { document_type, label }
PolicyProduct       { code, name, min_monthly_income, min_age, max_age, min_amount, max_amount,
                      min_tenure_months, max_tenure_months, annual_rate, auto_approve_score,
                      auto_reject_score, required_documents: RequiredDocument[] }
ReasonCode          { code, internal_description, customer_message }
PolicyDocument      { schema_version, products: PolicyProduct[], reason_codes: ReasonCode[] }
PolicyVersionSummary{ version, status, published_by, published_by_name, published_at, change_note, source }
PolicyVersionDetail { ...PolicyVersionSummary, document: PolicyDocument }
PolicyValidationError { product_code | null, field, message }
CatalogueProduct    { product_code, product_name, min_monthly_income, min_age, max_age, min_amount,
                      max_amount, min_tenure_months, max_tenure_months, annual_rate,
                      required_documents: RequiredDocument[] }
ReasonCodeView      { code, customer_message, internal_description | null }
DecisionView        { id, outcome, reason_codes: ReasonCodeView[], customer_messages: string[],
                      policy_version, decided_by, decided_by_role | null, comment | null,
                      decided_at, business_date }
BureauFlags         { prior_default, recent_delinquency, high_existing_emi }
DocumentView        { id, application_id, document_type, label, position, status, filename | null,
                      content_type | null, size_bytes | null, uploaded_at | null,
                      rejection_reason | null, reviewed_by | null, reviewed_at | null }
DocumentActionResult{ ...DocumentView, application_state }
DocumentCounts      { pending, uploaded, verified, rejected, total }
TimelineEntry       { from_state | null, to_state, business_date, changed_at }
OverrideView        { id, application_id, admin_id, original_outcome, reason_code, comment,
                      policy_version, created_at }
ApplicationSummary  { id, applicant_id, applicant_name, product_code, product_name, amount,
                      tenure_months, state, policy_version, latest_outcome, score | null,
                      document_counts: DocumentCounts, submitted_at, updated_at }
ApplicationDetail   { ...ApplicationSummary, annual_rate, declared_monthly_income, date_of_birth,
                      pan_masked, aadhaar_masked, submitted_business_date,
                      bureau_flags: BureauFlags | null, decision: DecisionView,
                      decisions: DecisionView[], documents: DocumentView[],
                      timeline: TimelineEntry[], loan_id | null, override: OverrideView | null }
ApplicationStateResult { id, state, loan_id | null }
LoanSummary         { id, application_id, applicant_id, applicant_name, product_code, product_name,
                      approved_amount, annual_rate, tenure_months, emi, outstanding_principal,
                      outstanding_interest, dpd, bucket, state, approved_on, disbursed_on | null,
                      next_due_date | null, total_overdue }
DisbursementView    { id, loan_id, released_amount, funding_source, reference, operator_id,
                      business_date, disbursed_at }
LoanDetail          { ...LoanSummary, policy_version, total_interest, total_payable, payoff_amount,
                      closed_on | null, disbursement: DisbursementView | null }
InstalmentView      { instalment_no, due_date, opening_balance, emi, principal, interest,
                      closing_balance, interest_paid, principal_paid, payment_status, overdue }
                      (payment_status / overdue derivation: see AMD-003 and data-models section 6)
ScheduleView        { loan_id, approved_amount, annual_rate, tenure_months, emi, total_principal,
                      total_interest, total_payable, instalments: InstalmentView[] }
RepaymentView       { id, loan_id, amount, interest_allocated, principal_allocated,
                      excess_to_principal, posted_by, posted_by_role, business_date, posted_at }
RepaymentResult     { repayment: RepaymentView, outstanding_principal, outstanding_interest, dpd,
                      bucket, loan_state, next_due_date | null, total_overdue }
DisbursementResult  { disbursement: DisbursementView, loan_state, application_state }
BucketChange        { loan_id, from_bucket, to_bucket, dpd }
BucketCounts        { CURRENT, DPD_30, DPD_60, DPD_90, NPA }   (keys are Bucket enum values)
EodResult           { business_date, loans_processed, bucket_changes, changes: BucketChange[],
                      counts_by_bucket: BucketCounts, last_eod_run_at }
ProductAggregate    { product_code, product_name, loan_count, outstanding_principal }
BucketAggregate     { bucket, loan_count, outstanding_principal }
PortfolioView       { business_date, active_loan_count, total_outstanding_principal, total_overdue,
                      by_product: ProductAggregate[], by_bucket: BucketAggregate[] (all 5 buckets, fixed order) }
AuditEntryView      { id, created_at, business_date, actor_id, actor_name | null, actor_role | null,
                      action, entity, entity_id, summary, changes | null, policy_version | null,
                      correlation_id | null }
```

---

## 3. Endpoints

Format per endpoint: **Auth** (roles), **Rate group**, **Request** (path / query / body), **200/201 response**, **Errors**, **Story**.

### 3.1 Platform

#### EP-01 `GET /health`

- **Auth:** none. **Rate group:** PUBLIC.
- **Response 200:** `{"status": "ok"}` within 1 s of startup completing (NFR-07). Always carries `X-Correlation-ID`.
- **Errors:** none (503 is never returned; the server only starts listening after migrations + seed).
- **Story:** E1-S4.

### 3.2 Identity (stub)

#### EP-02 `GET /api/v1/auth/users`

- **Auth:** none. **Rate group:** PUBLIC.
- **Query:** `limit`, `offset`.
- **Response 200:** `Page<UserView>`, ordered: applicants, policy manager, underwriter, operations, admin.

```json
{"items": [{"id": "u-applicant-1", "display_name": "Asha Verma", "role": "APPLICANT"},
           {"id": "u-applicant-2", "display_name": "Rohan Mehta", "role": "APPLICANT"},
           {"id": "u-policy-manager", "display_name": "Priya Nair", "role": "POLICY_MANAGER"},
           {"id": "u-underwriter", "display_name": "Vikram Rao", "role": "UNDERWRITER"},
           {"id": "u-operations", "display_name": "Meera Iyer", "role": "OPERATIONS"},
           {"id": "u-admin", "display_name": "Arjun Kapoor", "role": "ADMIN"}],
 "total": 6, "limit": 50, "offset": 0}
```

- **Story:** E2-S4 AC1.

#### EP-03 `POST /api/v1/auth/sign-in`

- **Auth:** none. **Rate group:** PUBLIC.
- **Body:** `{"user_id": "u-underwriter"}` (`user_id`: string, required).
- **Response 200:** `{"token": "<43-char url-safe>", "token_type": "Bearer", "user": UserView}`. Staff sign-ins write audit `SIGNED_IN`.
- **Errors:** 404 `NOT_FOUND` unknown user_id; 422 missing `user_id`.
- **Story:** E2-S4 AC2.

#### EP-04 `POST /api/v1/auth/sign-out`

- **Auth:** Any. **Rate group:** WRITE.
- **Body:** none. **Response 204** (token revoked server-side; UI also clears it).
- **Errors:** 401.
- **Story:** E2-S5 AC4.

#### EP-05 `GET /api/v1/auth/me`

- **Auth:** Any. **Rate group:** READ.
- **Response 200:** `MeView`. `profile` is non-null only for APPLICANT.

```json
{"id": "u-applicant-1", "display_name": "Asha Verma", "role": "APPLICANT",
 "profile": {"full_name": "Asha Verma", "date_of_birth": "1991-04-12", "declared_monthly_income": "85000.00",
             "pan_masked": "XXXXX0000X", "aadhaar_masked": "XXXX XXXX 0000"}}
```

- **Errors:** 401 `UNAUTHENTICATED`.
- **Story:** E2-S4 AC3.

### 3.3 Business date and end-of-day

#### EP-06 `GET /api/v1/business-date`

- **Auth:** Any. **Rate group:** READ.
- **Response 200:** `{"business_date": "2026-12-12", "last_eod_business_date": "2026-12-12", "last_eod_run_at": "2026-12-12T09:00:01Z"}`.
- **Story:** E2-S4 AC5.

#### EP-07 `POST /api/v1/business-date/advance`

- **Auth:** OPERATIONS, ADMIN. **Rate group:** ADMIN_BATCH.
- **Body:** `{"days": 30}` (`days`: integer 1..366).
- **Response 200:** `BusinessDateView` with the new date. Audit `BUSINESS_DATE_ADVANCED` (`changes.before/after.business_date`). Does **not** run EOD; buckets update on the next EOD or repayment.
- **Errors:** 422 `VALIDATION_ERROR` for 0, negative, > 366 or non-integer; 403 other roles.
- **Story:** E8-S4 AC3 (service E2-S3).

#### EP-08 `POST /api/v1/operations/eod`

- **Auth:** OPERATIONS. **Rate group:** ADMIN_BATCH.
- **Body:** none. Runs synchronously within the request (demo scale).
- **Response 200:** `EodResult`

```json
{"business_date": "2026-12-12", "loans_processed": 5, "bucket_changes": 1,
 "changes": [{"loan_id": "LN-000006", "from_bucket": "DPD_90", "to_bucket": "NPA", "dpd": 95}],
 "counts_by_bucket": {"CURRENT": 1, "DPD_30": 1, "DPD_60": 1, "DPD_90": 0, "NPA": 2},
 "last_eod_run_at": "2026-12-12T12:00:00Z"}
```

- Processes ACTIVE loans only; idempotent for the same business date (E8-S1 AC4). Audit `EOD_RUN`.
- **Errors:** 403 for APPLICANT, UNDERWRITER, POLICY_MANAGER, ADMIN.
- **Story:** E8-S4 AC4/AC5 (service E8-S1).

### 3.4 Catalogue

#### EP-09 `GET /api/v1/catalogue`

- **Auth:** Any. **Rate group:** READ.
- **Response 200:** built from the ACTIVE policy on every request (no caching), so a publish is visible immediately (E3-S4 AC4). Score cut-offs are deliberately omitted.

```json
{"policy_version": 1,
 "products": [{"product_code": "PERSONAL", "product_name": "Personal Loan", "min_monthly_income": "25000.00",
               "min_age": 21, "max_age": 58, "min_amount": "50000.00", "max_amount": "1500000.00",
               "min_tenure_months": 12, "max_tenure_months": 60, "annual_rate": "13.50",
               "required_documents": [{"document_type": "ID_PROOF", "label": "ID proof"},
                                      {"document_type": "ADDRESS_PROOF", "label": "Address proof"},
                                      {"document_type": "SALARY_SLIPS_3M", "label": "Salary slips (last 3 months)"},
                                      {"document_type": "BANK_STATEMENT_6M", "label": "Bank statement (last 6 months)"}]},
              "... VEHICLE, EDUCATION ..."]}
```

- **Errors:** 401 without token.
- **Story:** E3-S4.

### 3.5 Policy Editor

#### EP-10 `GET /api/v1/policies`

- **Auth:** POLICY_MANAGER, ADMIN, UNDERWRITER. **Rate group:** READ.
- **Query:** `limit`, `offset`.
- **Response 200:** `Page<PolicyVersionSummary>` newest first.

```json
{"items": [{"version": 2, "status": "ACTIVE", "published_by": "u-policy-manager", "published_by_name": "Priya Nair",
            "published_at": "2026-12-12T11:00:00Z", "change_note": "Raise PERSONAL minimum income to 30000", "source": "EDITOR"},
           {"version": 1, "status": "SUPERSEDED", "published_by": "system", "published_by_name": null,
            "published_at": "2026-12-12T09:00:00Z", "change_note": "Initial policy loaded from policy-v1.json", "source": "SEED"}],
 "total": 2, "limit": 50, "offset": 0}
```

- **Story:** E4-S1 AC1.

#### EP-11 `GET /api/v1/policies/active`

- **Auth:** POLICY_MANAGER, ADMIN, UNDERWRITER. **Rate group:** READ.
- **Response 200:** `PolicyVersionDetail` (summary fields + full `document`, see `data-models.md` §4.1).
- **Story:** E4-S1 AC1.

#### EP-36 `GET /api/v1/policies/editor-metadata` _(amendment AMD-001)_

- **Auth:** POLICY_MANAGER, ADMIN. **Rate group:** READ.
- **Response 200:** `PolicyEditorMetadata { required_reason_codes: string[], document_types: RequiredDocument[] }`. `required_reason_codes` comes from the backend `REQUIRED_REASON_CODES` constant (the Policy Editor disables delete for these). `document_types` is the backend `KNOWN_DOCUMENT_TYPES` catalogue merged with every `document_type`/`label` found in any published version, sorted by `document_type`.
- **Errors:** 401; 403 other roles.
- **Story:** E4-S1 AC5; consumed by E4-S2 and E4-S3.

#### EP-12 `GET /api/v1/policies/{version}`

- **Auth:** POLICY_MANAGER, ADMIN, UNDERWRITER. **Rate group:** READ.
- **Path:** `version` integer >= 1.
- **Response 200:** `PolicyVersionDetail`. Used read-only by history (E4-S4) and for reason-code pickers against the pinned version (E7-S5, E10-S4).
- **Errors:** 404 unknown version; 422 non-integer.
- **Story:** E4-S1 AC1.

#### EP-13 `POST /api/v1/policies/validate`

- **Auth:** POLICY_MANAGER. **Rate group:** ADMIN_BATCH.
- **Body:** `{"document": PolicyDocument}`.
- **Response 200 (always, for a structurally parseable body):** `{"valid": true, "errors": []}` or

```json
{"valid": false, "errors": [{"product_code": "PERSONAL", "field": "min_age", "message": "Minimum age must be less than maximum age"},
                            {"product_code": null, "field": "reason_codes", "message": "Required reason code missing: R-SCR-02"}]}
```

- Writes nothing. Type/shape errors in `document` (e.g. a money value sent as a number) are reported inside `errors` too, not as 422, so the editor can show them inline.
- **Errors:** 403 for UNDERWRITER, OPERATIONS, ADMIN, APPLICANT; 422 only if `document` is missing or not an object.
- **Story:** E4-S1 AC2/AC4.

#### EP-14 `POST /api/v1/policies`

- **Auth:** POLICY_MANAGER. **Rate group:** ADMIN_BATCH.
- **Body:** `{"document": PolicyDocument, "change_note": "Raise PERSONAL minimum income to 30000"}` (`change_note` 1..500 chars after trim).
- **Response 201:** `PolicyVersionSummary` of the new ACTIVE version (`Location: /api/v1/policies/{version}`). In one transaction: validate, mark N `SUPERSEDED`, insert N+1 `ACTIVE`, audit `POLICY_PUBLISHED` with change note.
- **Errors:** 422 `VALIDATION_ERROR` with `details.errors: PolicyValidationError[]` for an invalid document; 422 for empty `change_note` (`field: change_note`); 403 non-POLICY_MANAGER.
- **Story:** E4-S1 AC3/AC4 (service E3-S3).

### 3.6 Applications

#### EP-15 `POST /api/v1/applications`

- **Auth:** APPLICANT. **Rate group:** WRITE.
- **Body:**

| Field | Type | Rules |
|---|---|---|
| `product_code` | string | Must exist in the ACTIVE policy, else 422 `VALIDATION_ERROR` (`field: product_code`) |
| `amount` | money string | > 0 |
| `tenure_months` | integer | 1..600 (product range is a hard rule, not a 422) |
| `declared_monthly_income` | money string | > 0 |
| `date_of_birth` | date | Past date |
| `pan` | string | `^[A-Z]{5}[0-9]{4}[A-Z]$` (upper-cased before check) |
| `aadhaar` | string | 12 digits; spaces stripped before check |

```json
{"product_code": "PERSONAL", "amount": "500000.00", "tenure_months": 36, "declared_monthly_income": "120000.00",
 "date_of_birth": "1986-03-01", "pan": "TRLPA0002K", "aadhaar": "800000000101"}
```

- **Response 201:** `ApplicationDetail` (applicant redaction applied). `Location: /api/v1/applications/{id}`.

```json
{"id": "APP-000021", "applicant_id": "u-applicant-1", "applicant_name": "Asha Verma",
 "product_code": "PERSONAL", "product_name": "Personal Loan", "amount": "500000.00", "tenure_months": 36,
 "state": "AUTO_APPROVED", "policy_version": 1, "latest_outcome": "AUTO_APPROVE", "score": null,
 "document_counts": {"pending": 4, "uploaded": 0, "verified": 0, "rejected": 0, "total": 4},
 "submitted_at": "2026-12-12T10:15:02Z", "updated_at": "2026-12-12T10:15:02Z",
 "annual_rate": "13.50", "declared_monthly_income": "120000.00", "date_of_birth": "1986-03-01",
 "pan_masked": "XXXXX0002X", "aadhaar_masked": "XXXX XXXX 0101", "submitted_business_date": "2026-12-12",
 "bureau_flags": null,
 "decision": {"id": "DEC-000021", "outcome": "AUTO_APPROVE",
              "reason_codes": [{"code": "A-OK-01", "customer_message": "Good news: your application meets our lending criteria. Please upload the required documents so we can complete verification.", "internal_description": null}],
              "customer_messages": ["Good news: your application meets our lending criteria. Please upload the required documents so we can complete verification."],
              "policy_version": 1, "decided_by": "SYSTEM", "decided_by_role": null, "comment": null,
              "decided_at": "2026-12-12T10:15:02Z", "business_date": "2026-12-12"},
 "decisions": ["...same DecisionView..."],
 "documents": [{"id": "DOC-000081", "application_id": "APP-000021", "document_type": "ID_PROOF", "label": "ID proof",
                "position": 1, "status": "PENDING", "filename": null, "content_type": null, "size_bytes": null,
                "uploaded_at": null, "rejection_reason": null, "reviewed_by": null, "reviewed_at": null}],
 "timeline": [{"from_state": null, "to_state": "SUBMITTED", "business_date": "2026-12-12", "changed_at": "2026-12-12T10:15:02Z"},
              {"from_state": "SUBMITTED", "to_state": "SCORED", "business_date": "2026-12-12", "changed_at": "2026-12-12T10:15:02Z"},
              {"from_state": "SCORED", "to_state": "AUTO_APPROVED", "business_date": "2026-12-12", "changed_at": "2026-12-12T10:15:02Z"}],
 "loan_id": null, "override": null}
```

- AUTO_REJECT and MANUAL_REVIEW outcomes are also 201 (the application exists); only the income check is a 422.
- **Errors:** 422 `POLICY_VIOLATION` `{"reason_codes": ["R-INC-01"], "customer_messages": [...]}` and nothing persisted (AC-05); 422 `VALIDATION_ERROR` (unknown product, JSON-number money, malformed PAN/Aadhaar/date); 403 non-APPLICANT.
- **Story:** E5-S5 AC1-AC3, AC5 (service E5-S4).

#### EP-16 `GET /api/v1/applications`

- **Auth:** APPLICANT (own only), UNDERWRITER, ADMIN. **Rate group:** READ.
- **Query:** `status` (ApplicationState, repeatable), `product` (product code), `limit`, `offset`. Unknown `status` -> 422.
- **Response 200:** `Page<ApplicationSummary>` newest first.
- **Errors:** 403 POLICY_MANAGER, OPERATIONS.
- **Story:** E5-S5 AC4.

#### EP-17 `GET /api/v1/applications/{application_id}`

- **Auth:** APPLICANT (owner), UNDERWRITER, ADMIN. **Rate group:** READ.
- **Response 200:** `ApplicationDetail`. Staff see `score`, `bureau_flags`, `internal_description`, `override`; applicants get `null` for those.
- **Errors:** 404 missing or another applicant's; 403 POLICY_MANAGER, OPERATIONS.
- **Story:** E5-S5 AC4/AC5, E7-S5 AC2.

### 3.7 Documents

Path prefix `/api/v1/applications/{application_id}/documents/{document_id}`. A document id that does not belong to the application -> 404.

#### EP-18 `POST .../upload`

- **Auth:** APPLICANT (owner). **Rate group:** UPLOAD.
- **Body:** `multipart/form-data` with one part `file` (binary). Allowed content types `application/pdf`, `image/jpeg`, `image/png`; size 1 byte..10 MiB. Content is read only to measure size, then discarded (never stored or logged, G7).
- **Allowed when:** document status `PENDING` or `REJECTED`, and application state in `AUTO_APPROVED`, `MANUAL_REVIEW`, `OVERRIDDEN`, `DOCS_PENDING`.
- **Response 200:** `DocumentActionResult` with `status: "UPLOADED"`. If this re-upload clears the last REJECTED document of a `DOCS_PENDING` application, `application_state` is the restored `resume_state`. Audit `DOCUMENT_UPLOADED` (filename and size only).
- **Errors:** 404 other applicant / unknown; 409 `INVALID_STATE` (document already UPLOADED/VERIFIED, or application state not allowed); 422 missing file, bad content type, too large.
- **Story:** E6-S2 AC1 (service E6-S1).

#### EP-19 `POST .../verify`

- **Auth:** UNDERWRITER. **Rate group:** WRITE.
- **Body:** none.
- **Response 200:** `DocumentActionResult` with `status: "VERIFIED"`; `application_state` becomes `DOCS_VERIFIED` when every document is VERIFIED. Audit `DOCUMENT_VERIFIED` with policy version.
- **Errors:** 409 document not `UPLOADED`; 403 APPLICANT, OPERATIONS, POLICY_MANAGER, ADMIN.
- **Story:** E6-S2 AC3/AC5.

#### EP-20 `POST .../reject`

- **Auth:** UNDERWRITER. **Rate group:** WRITE.
- **Body:** `{"reason": "Address proof is blurred"}` (1..500 chars after trim).
- **Response 200:** `DocumentActionResult` with `status: "REJECTED"`, `rejection_reason` set. Audit `DOCUMENT_REJECTED`.
- **Errors:** 422 missing/blank reason; 409 not `UPLOADED`; 403 as EP-19.
- **Story:** E6-S2 AC3/AC5.

### 3.8 Underwriting

#### EP-21 `GET /api/v1/underwriting/queue`

- **Auth:** UNDERWRITER, ADMIN. **Rate group:** READ.
- **Query:** `limit`, `offset`, optional `status` (repeatable, restricted to queue states).
- **Response 200:** `Page<ApplicationSummary>` of applications in `MANUAL_REVIEW`, `AUTO_APPROVED`, `OVERRIDDEN`, `DOCS_VERIFIED`, **oldest first** (by `submitted_at`). `score` and `document_counts` populated.
- **Story:** E6-S2 AC2.

#### EP-22 `POST /api/v1/applications/{application_id}/request-reupload`

- **Auth:** UNDERWRITER. **Rate group:** WRITE.
- **Body:** none (optional `{"comment": "..."}` up to 500 chars, stored in the audit summary).
- **Response 200:** `ApplicationStateResult` `{"id": "APP-000009", "state": "DOCS_PENDING", "loan_id": null}`. Stores `resume_state`. Audit `REUPLOAD_REQUESTED`.
- **Errors:** 409 `INVALID_STATE` if no document is REJECTED or state not in `AUTO_APPROVED`/`MANUAL_REVIEW`/`OVERRIDDEN`; 403 non-UNDERWRITER.
- **Story:** E6-S2 AC4.

#### EP-23 `POST /api/v1/applications/{application_id}/reject`

- **Auth:** UNDERWRITER. **Rate group:** WRITE.
- **Body:** `{"reason_code": "R-DOC-01", "comment": "Two documents failed verification"}` (`reason_code` must exist in the pinned policy -> else 422; `comment` 1..1000 chars).
- **Response 200:** `ApplicationStateResult` with `state: "REJECTED"`. Stores Decision `REJECT`; audit `APPLICATION_REJECTED`.
- **Errors:** 409 if state not in `MANUAL_REVIEW`, `AUTO_APPROVED`, `OVERRIDDEN`, `DOCS_PENDING`, `DOCS_VERIFIED`; 422 unknown reason code or blank comment; 403.
- **Story:** E6-S2 AC4.

#### EP-24 `POST /api/v1/applications/{application_id}/approve`

- **Auth:** UNDERWRITER. **Rate group:** WRITE.
- **Body:** none.
- **Response 200:** `ApplicationStateResult` `{"id": "APP-000021", "state": "APPROVED", "loan_id": "LN-000008"}`. Creates the loan (rate from the pinned policy), Decision `APPROVE`, append-only schedule anchored on the business date; audit `LOAN_APPROVED`.
- **Errors:** 409 `INVALID_STATE` unless `DOCS_VERIFIED`; 403 other roles.
- **Story:** E7-S4 AC1 (service E7-S3).

### 3.9 Loans, schedule and repayments

#### EP-25 `GET /api/v1/loans`

- **Auth:** APPLICANT (own only), OPERATIONS, ADMIN. **Rate group:** READ.
- **Query:** `status` (LoanState, repeatable), `bucket` (Bucket, repeatable), `product`, `q` (case-insensitive match on loan id, application id or applicant name), `limit`, `offset`.
- **Response 200:** `Page<LoanSummary>` ordered by `approved_on` descending.

```json
{"items": [{"id": "LN-000003", "application_id": "APP-000012", "applicant_id": "u-applicant-2", "applicant_name": "Rohan Mehta",
            "product_code": "VEHICLE", "product_name": "Vehicle Loan", "approved_amount": "600000.00", "annual_rate": "9.50",
            "tenure_months": 48, "emi": "15073.88", "outstanding_principal": "600000.00", "outstanding_interest": "4750.00",
            "dpd": 45, "bucket": "DPD_60", "state": "ACTIVE", "approved_on": "2026-09-28", "disbursed_on": "2026-09-28",
            "next_due_date": "2026-10-28", "total_overdue": "15073.88"}],
 "total": 1, "limit": 50, "offset": 0}
```

- **Errors:** 403 UNDERWRITER, POLICY_MANAGER.
- **Story:** E7-S4 AC2.

#### EP-26 `GET /api/v1/loans/{loan_id}`

- **Auth:** APPLICANT (owner), OPERATIONS, ADMIN. **Rate group:** READ.
- **Response 200:** `LoanDetail` (adds `policy_version`, `total_interest`, `total_payable`, `payoff_amount`, `closed_on`, `disbursement`).
- **Errors:** 404 missing / not owner.
- **Story:** E7-S4 AC2/AC4.

#### EP-27 `GET /api/v1/loans/{loan_id}/schedule`

- **Auth:** APPLICANT (owner), OPERATIONS, ADMIN. **Rate group:** READ.
- **Response 200:** `ScheduleView`; `total_principal == approved_amount` exactly.

```json
{"loan_id": "LN-000009", "approved_amount": "100000.00", "annual_rate": "12.00", "tenure_months": 12, "emi": "8884.88",
 "total_principal": "100000.00", "total_interest": "6618.55", "total_payable": "106618.55",
 "instalments": [{"instalment_no": 1, "due_date": "2027-01-12", "opening_balance": "100000.00", "emi": "8884.88",
                  "principal": "7884.88", "interest": "1000.00", "closing_balance": "92115.12",
                  "interest_paid": "1000.00", "principal_paid": "7884.88", "payment_status": "PAID", "overdue": false}]}
```

(Totals illustrative; the builder's invariant test is authoritative.)

- **Errors:** 404.
- **Story:** E7-S4 AC3/AC4.

#### EP-28 `GET /api/v1/loans/{loan_id}/repayments`

- **Auth:** APPLICANT (owner), OPERATIONS, ADMIN. **Rate group:** READ.
- **Query:** `limit`, `offset`. **Response 200:** `Page<RepaymentView>` newest first.
- **Story:** E9-S3 (supporting read for the Repay screen; service E8-S3).

#### EP-29 `POST /api/v1/loans/{loan_id}/repayments`

- **Auth:** OPERATIONS (any loan), APPLICANT (owner). **Rate group:** WRITE.
- **Body:** `{"amount": "8884.88"}` (money string > 0, max 2 dp).
- **Response 201:** `RepaymentResult`

```json
{"repayment": {"id": "RPY-000011", "loan_id": "LN-000009", "amount": "8884.88", "interest_allocated": "1000.00",
               "principal_allocated": "7884.88", "excess_to_principal": "0.00", "posted_by": "u-applicant-1",
               "posted_by_role": "APPLICANT", "business_date": "2027-01-12", "posted_at": "2027-01-12T10:00:00Z"},
 "outstanding_principal": "92115.12", "outstanding_interest": "0.00", "dpd": 0, "bucket": "CURRENT",
 "loan_state": "ACTIVE", "next_due_date": "2027-02-12", "total_overdue": "0.00"}
```

- Allocation order per `data-models.md` §6. Bucket recalculated; audit `REPAYMENT_POSTED` (+ `LOAN_CLOSED` on closure, `loan_state: "CLOSED"`).
- **Errors:** 409 loan not `ACTIVE` (APPROVED or CLOSED); 422 JSON-number amount, <= 0, > 2 dp; 404 not owner; 403 UNDERWRITER, POLICY_MANAGER, ADMIN.
- **Story:** E8-S4 AC2 (service E8-S3).

### 3.10 Disbursement

#### EP-30 `GET /api/v1/disbursements/pending`

- **Auth:** OPERATIONS. **Rate group:** READ.
- **Query:** `limit`, `offset`. **Response 200:** `Page<LoanSummary>` of loans in `APPROVED`, oldest `approved_on` first.
- **Errors:** 403 other roles.
- **Story:** E8-S4 AC1.

#### EP-31 `POST /api/v1/loans/{loan_id}/disburse`

- **Auth:** OPERATIONS. **Rate group:** WRITE.
- **Body:** `{"funding_source": "NEFT-STUB"}`; optional `"amount": "250000.00"` which must equal `approved_amount` (single full release).
- **Response 201:** `DisbursementResult`

```json
{"disbursement": {"id": "DSB-000007", "loan_id": "LN-000006", "released_amount": "250000.00", "funding_source": "NEFT-STUB",
                  "reference": "NEFT-STUB-000007", "operator_id": "u-operations", "business_date": "2026-12-12",
                  "disbursed_at": "2026-12-12T12:30:00Z"},
 "loan_state": "ACTIVE", "application_state": "ACTIVE"}
```

- Application moves `APPROVED -> DISBURSED -> ACTIVE`; schedule unchanged; audit `LOAN_DISBURSED`.
- **Errors:** 409 `INVALID_STATE` loan not `APPROVED` (second call); 422 unknown funding source or `amount` different from approved; 403 APPLICANT, UNDERWRITER, POLICY_MANAGER, ADMIN.
- **Story:** E8-S4 AC1/AC5 (service E8-S2).

### 3.11 Admin

All `/api/v1/admin/*` endpoints: **ADMIN only**; 403 for every other role (E10-S3 AC5).

#### EP-32 `GET /api/v1/admin/applications`

- **Rate group:** READ.
- **Query:** `status` (ApplicationState, repeatable; unknown -> 422), `product`, `limit`, `offset`.
- **Response 200:** `Page<ApplicationSummary>` newest first, including `latest_outcome` and `policy_version`.
- **Story:** E10-S3 AC1 (service E10-S1).

#### EP-33 `POST /api/v1/admin/applications/{application_id}/override`

- **Rate group:** WRITE.
- **Body:** `{"reason_code": "O-OVR-01", "comment": "Salary credit history verified manually"}` (`reason_code` exists in the pinned policy; `comment` 10..1000 chars after trim).
- **Response 200:** `{"id": "APP-000005", "state": "OVERRIDDEN", "override": OverrideView}`. Stores Override + Decision `OVERRIDE`; audit `DECISION_OVERRIDDEN` (original decision, reason code, policy version). The application then appears in the underwriter queue.
- **Errors:** 409 `INVALID_STATE` if not `AUTO_REJECTED`; 422 missing/short comment or unknown reason code; 404.
- **Story:** E10-S3 AC2.

#### EP-34 `GET /api/v1/admin/portfolio`

- **Rate group:** READ.
- **Response 200:** `PortfolioView`. ACTIVE loans only in bucket and outstanding totals (CLOSED and undisbursed APPROVED excluded, E10-S2 AC3).

```json
{"business_date": "2026-12-12", "active_loan_count": 5, "total_outstanding_principal": "2493115.00", "total_overdue": "98114.25",
 "by_product": [{"product_code": "PERSONAL", "product_name": "Personal Loan", "loan_count": 2, "outstanding_principal": "740000.00"},
                {"product_code": "VEHICLE", "product_name": "Vehicle Loan", "loan_count": 2, "outstanding_principal": "1400000.00"},
                {"product_code": "EDUCATION", "product_name": "Education Loan", "loan_count": 1, "outstanding_principal": "400000.00"}],
 "by_bucket": [{"bucket": "CURRENT", "loan_count": 1, "outstanding_principal": "455000.00"},
               {"bucket": "DPD_30", "loan_count": 1, "outstanding_principal": "800000.00"},
               {"bucket": "DPD_60", "loan_count": 1, "outstanding_principal": "600000.00"},
               {"bucket": "DPD_90", "loan_count": 1, "outstanding_principal": "400000.00"},
               {"bucket": "NPA", "loan_count": 1, "outstanding_principal": "289000.00"}]}
```

(Amounts illustrative.)

- **Story:** E10-S3 AC3 (service E10-S2).

#### EP-35 `GET /api/v1/admin/audit-log`

- **Rate group:** READ.
- **Query:** `action` (AuditAction), `entity`, `entity_id`, `actor_id`, `from_date`, `to_date` (business dates, inclusive), `limit` (default 50), `offset`.
- **Response 200:** `Page<AuditEntryView>` newest first. `summary`/`changes` are already PII-masked at write time.
- **Errors:** 422 unknown action or bad date.
- **Story:** E10-S3 AC4 (service E10-S2).

---

## 4. Endpoint x role matrix

| EP | Method + path | APPLICANT | POLICY_MANAGER | UNDERWRITER | OPERATIONS | ADMIN |
|---|---|---|---|---|---|---|
| 01 | GET /health | public | public | public | public | public |
| 02 | GET /auth/users | public | public | public | public | public |
| 03 | POST /auth/sign-in | public | public | public | public | public |
| 04 | POST /auth/sign-out | Y | Y | Y | Y | Y |
| 05 | GET /auth/me | Y | Y | Y | Y | Y |
| 06 | GET /business-date | Y | Y | Y | Y | Y |
| 07 | POST /business-date/advance | - | - | - | Y | Y |
| 08 | POST /operations/eod | - | - | - | Y | - |
| 09 | GET /catalogue | Y | Y | Y | Y | Y |
| 10-12 | GET /policies, /active, /{version} | - | Y | Y | - | Y |
| 13-14 | POST /policies/validate, /policies | - | Y | - | - | - |
| 15 | POST /applications | Y | - | - | - | - |
| 16-17 | GET /applications, /{id} | own | - | Y | - | Y |
| 18 | POST .../upload | own | - | - | - | - |
| 19-20 | POST .../verify, .../reject | - | - | Y | - | - |
| 21 | GET /underwriting/queue | - | - | Y | - | Y |
| 22-24 | POST request-reupload, reject, approve | - | - | Y | - | - |
| 25-28 | GET /loans, /{id}, /schedule, /repayments | own | - | - | Y | Y |
| 29 | POST /loans/{id}/repayments | own | - | - | Y | - |
| 30-31 | GET /disbursements/pending, POST /disburse | - | - | - | Y | - |
| 32-35 | /admin/* | - | - | - | - | Y |

---

## 5. UI screen -> endpoints index

| UI story | Screen / route | Endpoints called |
|---|---|---|
| E1-S5 | App shell (`/`), interceptors, pipes | None directly. `authInterceptor` attaches the bearer token to every call and redirects to `/sign-in` on any 401; `correlationIdInterceptor` adds `X-Correlation-ID`. |
| E2-S5 | Sign in as... (`/sign-in`), toolbar, role guards | EP-02 `GET /api/v1/auth/users`; EP-03 `POST /api/v1/auth/sign-in`; EP-05 `GET /api/v1/auth/me` (rehydrate session on reload); EP-06 `GET /api/v1/business-date` (toolbar); EP-04 `POST /api/v1/auth/sign-out` |
| E4-S2 | Policy Editor product forms (`/policy`) | EP-11 `GET /api/v1/policies/active`; EP-36 `GET /api/v1/policies/editor-metadata` (document-type picker); EP-13 `POST /api/v1/policies/validate` (server check before enabling Publish) |
| E4-S3 | Reason codes + Add product (`/policy`, Reason codes tab) | EP-11 `GET /api/v1/policies/active`; EP-36 `GET /api/v1/policies/editor-metadata` (non-deletable codes, document-type picker); EP-13 `POST /api/v1/policies/validate`; EP-14 `POST /api/v1/policies`; EP-09 `GET /api/v1/catalogue` (GOLD visible on `/apply`) |
| E4-S4 | Publish dialog + History (`/policy`, `/policy/history`, `/policy/versions/:version`) | EP-14 `POST /api/v1/policies`; EP-10 `GET /api/v1/policies`; EP-12 `GET /api/v1/policies/{version}` |
| E6-S3 | Apply (`/apply`) | EP-09 `GET /api/v1/catalogue`; EP-05 `GET /api/v1/auth/me` (prefill name, DOB, income); EP-15 `POST /api/v1/applications`; EP-18 `POST /api/v1/applications/{application_id}/documents/{document_id}/upload` |
| E6-S4 | Track (`/track`, `/track/:applicationId`) | EP-16 `GET /api/v1/applications`; EP-17 `GET /api/v1/applications/{application_id}`; EP-18 `POST .../documents/{document_id}/upload` (re-upload) |
| E7-S5 | Underwriter Workbench (`/workbench`, `/workbench/:applicationId`) | EP-21 `GET /api/v1/underwriting/queue`; EP-17 `GET /api/v1/applications/{application_id}`; EP-12 `GET /api/v1/policies/{version}` (reason codes of the pinned version); EP-19 `POST .../verify`; EP-20 `POST .../reject`; EP-22 `POST .../request-reupload`; EP-23 `POST .../reject` (application); EP-24 `POST .../approve` |
| E9-S1 | Disbursements (`/operations/disbursements`) | EP-30 `GET /api/v1/disbursements/pending`; EP-31 `POST /api/v1/loans/{loan_id}/disburse` |
| E9-S2 | Operations home (`/operations`) | EP-06 `GET /api/v1/business-date`; EP-07 `POST /api/v1/business-date/advance`; EP-08 `POST /api/v1/operations/eod`; EP-25 `GET /api/v1/loans?status=ACTIVE&q=...`; EP-26 `GET /api/v1/loans/{loan_id}`; EP-29 `POST /api/v1/loans/{loan_id}/repayments` |
| E9-S3 | Repay (`/repay`) | EP-25 `GET /api/v1/loans`; EP-26 `GET /api/v1/loans/{loan_id}`; EP-27 `GET /api/v1/loans/{loan_id}/schedule`; EP-28 `GET /api/v1/loans/{loan_id}/repayments`; EP-29 `POST /api/v1/loans/{loan_id}/repayments` |
| E10-S4 | Admin applications (`/admin`) | EP-32 `GET /api/v1/admin/applications?status=&product=`; EP-09 `GET /api/v1/catalogue` (product filter options); EP-12 `GET /api/v1/policies/{version}` (reason codes of the pinned version); EP-33 `POST /api/v1/admin/applications/{application_id}/override` |
| E10-S5 | Admin portfolio + audit log (`/admin/portfolio`, `/admin/audit-log`) | EP-34 `GET /api/v1/admin/portfolio`; EP-35 `GET /api/v1/admin/audit-log?action=&limit=50&offset=` |
| E11-S4 | Playwright journeys 1-4 | Journey 1: EP-03, EP-11, EP-13, EP-14, EP-09, EP-15. Journey 2: EP-03, EP-15, EP-18, EP-21, EP-17, EP-19, EP-24, EP-30, EP-31, EP-25, EP-27, EP-29. Journey 3: EP-03, EP-32, EP-12, EP-33, EP-35, EP-21. Journey 4: EP-03, EP-07, EP-08, EP-34. All journeys: EP-02, EP-05, EP-06. |
