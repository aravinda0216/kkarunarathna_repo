# Security review - feat/truelend-v1 vs main (final, 2026-12-20)

Source: security-reviewer subagent (read-only review plus `npm audit`; nothing exploited against a running server). Verdict: **BLOCK for any non-local deployment**; acceptable as a local demo with stub authentication.

## BLOCK
- **VULN-001 Unauthenticated sign-in as any user.** `backend/src/api/routers/auth.py:32` (`sign_in`), `:25` (`list_users`); `backend/src/service/identity_service.py:41-58`. `POST /api/v1/auth/sign-in` takes only a `user_id`; `GET /auth/users` is unauthenticated and the seed ids are public. Fix: real authentication; gate the stub behind `AUTH_MODE=demo` that refuses to start outside dev; authenticate or drop `/auth/users` outside demo.
- **VULN-002 Demo seeding on by default.** `backend/src/config/settings.py:26-27`, `backend/.env.example:5`; only CI sets it false. Fix: default false, opt in from `init.sh`; add `APP_ENV` and fail startup if seeding or stub auth is on outside dev.
- **VULN-003 Session tokens never expire.** `backend/src/repository/session_token_repository.py:25-70`, `models/identity.py:30`. Fix: `expires_at` plus idle timeout enforced in `resolve()`.

## WARN
- VULN-004 `init.sh:52` and `project-manifest.json:65` bind uvicorn to `0.0.0.0`. Fix: default 127.0.0.1, parameterise as `BACKEND_HOST`.
- VULN-005 No rate limiting (`backend/src/api/app.py`); `RATE_LIMITED` exists in `error_handlers.py:44` but is never raised. Throttle `/auth/sign-in`.
- VULN-006 No security headers (`app.py:70-86`): nosniff, frame protection, `Cache-Control: no-store`, HSTS, and a CSP for the SPA.
- VULN-007 `application_service.py:79` stores an unsalted SHA-256 of the PAN (`pan_sha256`, `models/application.py:57`). Use HMAC with an env key or encrypt.
- VULN-008 `repository/models/identity.py:45-46` stores raw PAN and Aadhaar in plaintext (seed data is synthetic; responses use masked views, verified). Do not persist raw identifiers, or encrypt per field.
- VULN-009 Upload: type, extension and magic bytes are checked and the content is discarded, but no explicit body limit on the route (`document_service.py:123-131`, `routers/documents.py:49-52`). Set one; add scanning when real storage arrives.
- VULN-010 `loan_query_service.py:92-98`, `application_query_service.py:182-186` load all rows and filter in Python (O(N) per request). Push filters into SQL.

## INFO
- 011 CORS is an env allowlist without credentials; never put `*` in production `CORS_ORIGINS` (`app.py:77-84`).
- 012 Token is in `sessionStorage` (`frontend/src/app/core/auth/session.service.ts:30`); no `innerHTML`, `bypassSecurityTrust` or `eval` in `frontend/src`.
- 013 PII handling is sound: access log records route templates, `SecretStr` with `hide_input_in_errors`, audit log stores masked values only.
- 014 Business-date and EOD endpoints are role-gated at router and service and audited; advance allows OPERATIONS or ADMIN (restrict further if separation of duties is required).
- 015 Backend deps pinned via `uv.lock`; `npm audit`: 19 findings (1 high `tar`, 18 moderate), all in dev tooling, none in the browser bundle. Backend not CVE-audited.
- 016 ORM and bound parameters only; no shell execution; no SSRF; uploads never written to disk; no hardcoded credentials.

## Commit e2f65ce (E2E journeys)
Nothing blocking. Notes: the suite depends on VULN-001's stub sign-in (`withApiSession` in `e2e/fixtures/auth.fixture.ts`); the journeys mutate global state on whatever `E2E_BASE_URL` points to, so add a guard refusing non-localhost URLs without an explicit override; `e2e/package.json` uses caret ranges and no lockfile appears in the diff - commit `package-lock.json`.

## Authorization matrix verified (router dependency plus service re-check)
Applications and loans: APPLICANT own-only (other applicant's resources return 404), staff by role. Documents: upload by owner, verify/reject by UNDERWRITER. Disburse: OPERATIONS. Repayments: owner APPLICANT or OPERATIONS. Policy publish/validate: POLICY_MANAGER. Admin routes: ADMIN. All of this depends on the token, which VULN-001 makes trivial to obtain.
