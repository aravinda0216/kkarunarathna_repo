# Security Review - TrueLend (loan-origination-platform) - Group H - 2026-12-20

Scope: files changed by the group H commits (1fcb429, 1e32a8a, ec8185f, 99becd1, a0bbdf6, a616a4e, ec3ed5c) at HEAD 96f708d, covering stories E4-S4, E6-S3, E6-S4, E7-S4, E9-S1, E10-S4, E10-S5 and E11-S1. That is the loans and underwriting routers, loan query and figures services, demo seed, the Angular features (apply, track, disbursements, admin, policy editor) and shared utilities, plus backend, frontend and e2e tests. Read-only static review. Nothing was run against a live server and no source was modified.

## Summary
- BLOCK findings: 0 (new in group H)
- WARN findings: 3
- INFO findings: 6
- Overall verdict: WARN

The group H code adds no exploitable vulnerability. The earlier BLOCK items (stub sign-in, default seeding, non-expiring tokens) were addressed in 95db7a9 (see INFO-005).

## BLOCK Findings
None.

## WARN Findings

### [VULN-H01] Unbounded free-text filter on the loan list
File: backend/src/api/routers/loans.py lines 28-29 (`product`, `q`); backend/src/service/loan_query_service.py lines 89-93, 160-168
Severity: WARN
Description: `q` and `product` have no `max_length`. List loans loads every matching row, then `_matching` filters in Python and fetches display names for all applicants. Any APPLICANT, OPERATIONS or ADMIN user can force a full-table scan per request with an arbitrarily long needle. This is a minor DoS and cost amplifier, and it overlaps with earlier VULN-010 and VULN-005 (no rate limiting). The query is not injectable: it uses ORM bound parameters and an in-memory substring match.
Fix: Add `Query(max_length=64)` to `q` and `product`. Push the id, application id and name match into SQL with a bounded LIKE and escaped wildcards. Throttle the endpoint.

### [VULN-H02] Applicant-visible loan list filters after load (authorization by post-filter)
File: backend/src/service/loan_query_service.py lines 89-92
Severity: WARN
Description: Ownership is enforced by filtering the full loan list in Python after loading it. The outcome is correct: `read_loan` and `read_schedule` use `get_visible_loan`, which returns 404 for another applicant's loan, and the list only returns the actor's own loans. The pattern is fragile, though. A later change that reorders the steps, or a new code path that calls `_loans.list` without the filter, would expose other applicants' loans. It also loads other users' data into the request's memory.
Fix: Pass `applicant_id` into the repository query for APPLICANT actors, so scoping happens at the data layer.

### [VULN-H03] Server-side query-param validation relies on the frontend for status and bucket sets
File: backend/src/api/routers/loans.py lines 26-27; backend/src/api/routers/underwriting.py line 62
Severity: WARN
Description: `status` and `bucket` are enum-typed lists, so invalid values return 422. That is good. The lists have no size cap, so a very long repeated-parameter query string is parsed and used in the IN filter. Impact is low.
Fix: Cap the list length, or rely on the server's request-line limit and document it.

## INFO Findings

### [INFO-001] Authorization on group H endpoints verified
Files: backend/src/api/routers/loans.py lines 14-15, 49-51; backend/src/api/routers/underwriting.py lines 29-30, 68, 78-83, 88-93
Every route carries a `require_roles` dependency. Loan reads: APPLICANT, OPERATIONS, ADMIN. Queue: UNDERWRITER, ADMIN. Reject, approve and re-upload: UNDERWRITER only. Approve checks for DOCS_VERIFIED in `LoanService.approve` (loan_service.py line 82). `application_id` and `loan_id` are path strings resolved through the repository (ORM bound parameters), with no path or file access. Another applicant's loan returns 404, the same as a missing one, so existence is not leaked.

### [INFO-002] Demo seed is safe from injection, path traversal and deserialization
Files: backend/src/service/startup/s90_demo_seed.py lines 14-23; backend/src/service/seed/scenario_models.py lines 55-80; backend/src/service/seed/seed_runner.py
The seed file path is `settings.resolved_seed_dir() / "scenarios.json"`. The seed directory comes from the `SEED_DIR` environment variable, which is operator-controlled and not request-reachable. Parsing uses `json.loads` into a Pydantic model with `extra="forbid"`, `frozen=True` and `hide_input_in_errors=True`, so there is no pickle, yaml or eval. The seed runs through the real services and does not use raw SQL. It is also skipped when applications already exist. There is no randomness or wall-clock use, so it is deterministic.

### [INFO-003] Seed and test identifiers are synthetic
Files: backend/seed/scenarios.json lines 6-13 and following; e2e/tests/stories/E4-S4.spec.ts line 257; E6-S3.spec.ts line 18; E6-S4.spec.ts line 29; E9-S1.spec.ts line 51
The PANs (TRLPS, TRLPA prefix) and Aadhaar values (8000000002xx) are clearly fake and not valid real identifiers. No real credentials, API keys or tokens were found in any group H file, including tests, fixtures and e2e specs. The frontend spec token constants are placeholders.

### [INFO-004] Insecure randomness in tests is non-security use
File: e2e/tests/stories/E6-S4.spec.ts line 47
`Math.random` generates a unique numeric suffix for test data only. It is not used for tokens or secrets. No action is needed.

### [INFO-005] Previously reported auth findings are remediated at HEAD
Files: backend/src/config/settings.py lines 41-72; backend/src/config/settings.py line 78
`APP_ENV` gating now refuses startup with `SEED_DEMO_DATA` or `AUTH_MODE=demo` outside dev. Session TTL and idle timeouts are configurable (480 and 60 minutes). Stub sign-in remains passwordless by design in dev (frontend sign-in.page.html line 24), so it still must not be deployed outside demo. The e2e fixtures refuse non-local `E2E_BASE_URL` unless `E2E_ALLOW_REMOTE=1` (e2e/fixtures/journey.fixture.ts lines 25-29).

### [INFO-006] Frontend: no XSS sinks, redaction is default-deny, dependencies
Files: frontend/src/app/features/**, frontend/src/app/shared/util/redact-text.ts
A grep of the group H frontend found no `innerHTML`, `bypassSecurityTrust*`, `eval`, `document.write`, `window.open`, `location.href` assignment, `[href]` or `[src]` bindings built from data, or `localStorage`. Angular's template interpolation escapes output. The applicant-facing `redact-text.ts` masks PAN and Aadhaar-shaped tokens before display (learned rule 1), and staff decision comments are hidden from applicants (cdcb8c4). The token lives in `sessionStorage` via session.service.ts, outside group H, which is acceptable for the demo.
Dependencies: no manifest changed in group H. A live `npm audit` could not be completed in this environment (no parseable output, likely offline). The last recorded audit (security-review-final.md, INFO 015) lists 19 dev-tooling findings (1 high `tar`, 18 moderate), none in the browser bundle. The backend is pinned by `uv.lock` and has not been CVE-audited. Run `npm audit` and `pip-audit` (or `uv pip audit`) in CI.

## Not applicable or checked clean
- SQL and command injection: no raw SQL, no shell execution in group H files.
- SSRF: no server-side URL fetching.
- Path traversal: the only file read is the operator-configured seed path.
- Unsafe deserialization: JSON into Pydantic only.
- Open redirects: none.
- Secrets: none hardcoded.
- Carry-over items still open from the earlier review and not re-reported here: rate limiting (VULN-005), security headers (VULN-006), plaintext PAN and Aadhaar storage (VULN-007 and VULN-008).
