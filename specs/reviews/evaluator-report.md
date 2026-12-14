# Evaluator Report — Group E (re-evaluation after self-heal attempt 1)

- **Contract:** sprint-contracts/group-E.json (final)
- **Branch:** feat/truelend-v1, evaluated working tree
- **Mode:** local. The backend at http://localhost:8000 is orchestrator-managed (`SEED_DEMO_DATA=false`) and was left running. API-E05 and API-E06 used their own :8012 and :8013 servers and released them.
- **Evaluated:** 2026-12-13T15:10:00Z
- **Prior failure:** EVAL-E-ROUTE-01 (specs/reviews/eval-failures-008.json). With flat route mounting, `app.dependency_overrides` was ignored.
- **Fix under test:** backend/src/api/app.py `_bind_to_app` makes a per-app `copy.copy` of each APIRoute, sets `dependency_overrides_provider = app`, and rebuilds `.app` with `wrap_app_with_body_limit(request_response(...), max_body_size)`.
- **Verdict:** PASS (30/30 features)

## Gate 4: architecture and schema

Before the run, the stored check scripts were diffed against the contract commands: 85 of 85 are identical.

| Check | Result |
|---|---|
| files_must_exist (104 unique) | 104/104 present |
| A-E01..A-E28 | all exit 0 |
| S-E01..S-E04 | all exit 0. S-E04 still lists the 5 flat routes. |

## Gate 5: API and test checks

| Check | Result |
|---|---|
| API-E01..API-E07 | all exit 0 |
| API-E06 (DEBUG server log is strict JSON, no tokens or PII) | exit 0. 76 lines, 43 responses clean. |
| T-E01..T-E18, T-E23..T-E46 | all exit 0 |
| T-E42 | 707 passed |
| T-E44 | 1031 passed, coverage 100.00%, every file >= 80% |
| T-E19..T-E22 | exit 1 as written (IndexError). **PASS under orchestrator ruling:** they exit 0 from temp copies where only the split literal is corrected to `**Bureau flag penalties:**` (data-models.md:623). |

## Independent probes

1. **EVAL-E-ROUTE-01 is resolved.**
   - probe_ovr: `dependency_overrides_provider` is the app on all 6 routes. The `current_actor` override is now invoked on /business-date and gives the same result as the include_router control.
   - probe_app: the `current_actor` override is invoked on /me and /business-date. The raising clock override is invoked on /business-date and returns 500 with a correlation ID.
   - probe_every: every dependency on every route was overridden with a raising fake. 17 of 18 overrides were invoked. The 18th, `get_clock_service`, was not reached because auth rejected the probe's bogus token first (401). With a valid token, probe_app shows it is invoked. /health has no dependencies.
   - probe_min is a pure-FastAPI repro and still shows plain `routes.extend` ignoring overrides. That is expected: the app no longer uses that path.
2. **Binding regressions (probe_bind, 18 checks): no regressions.**
   - **Route attributes:** the same 6 unique_ids. 22 attributes are identical: path, methods, name, status_code, response_class, response_model, tags, operation_id, responses, dependencies, response_model_* options, max_body_size, body_field, response_field, dependant, endpoint and strict_content_type.
   - **Copies, not mutation:** bound routes and their `.app` are distinct objects. The module-level router routes keep provider None.
   - **OpenAPI:** the document is byte-identical (sorted JSON) to an include_router control app, and the operationIds are unchanged.
   - **Responses:** a 14-request matrix gives identical status, content type and body to the control. It covers:
     - /users with valid and invalid `limit` (422)
     - sign-in with malformed JSON, `{}`, a wrong type and text/plain (all 422 envelopes), and an unknown user (404)
     - /me (keys exactly display_name, id, profile, role) and /business-date
     - /health, PUT /health (405) and an unknown path (404)
     - sign-out: 204, empty body, no content-type
   - **Body limits:**
     - A synthetic route with `max_body_size=20` still enforces it after rebinding (200, then 413).
     - An app-level `max_body_size` applies to create_app routes (413).
     - A 3 MB body behaves the same as the control.
   - **Two create_app() instances:** no route objects are shared, and each app is its own provider. An override set on app1 gives 500 there, while app2 returns 200.
   - **Middleware and handlers:**
     - User middleware order (outer to inner): CorrelationId, CORS, UnhandledError. The exception-handler keys match the control.
     - A 500 from an overridden dependency returns the INTERNAL_ERROR envelope with the supplied X-Correlation-ID, and no exception text leaks.
     - With the configured origin (http://localhost:4200), CORS Allow-Origin is present on the 500 and on the preflight.
   - **Lifespan:** the call order is startup, then the request (200), then `engine.dispose`.
3. **Private import `fastapi._body_limit`: ADVISORY, not a defect.**
   - FastAPI's own `APIRoute.__init__` builds `self.app` with this exact expression in 0.168.0 (routing.py:1324), and `_bind_to_app` reproduces it exactly.
   - uv.lock pins fastapi 0.168.0, and T-E44 (uv lock) is clean.
   - The tests in tests/api/test_dependency_overrides.py and the 100% coverage gate exercise this path.
   - If a future FastAPI moves the module, the failure would be a loud ImportError at app import, not a silent behaviour change.
   - Residual risk: pyproject declares `fastapi>=0.168.0`, so `uv lock --upgrade` could pull a version without the module. Recommendations:
     - add an upper bound (`<0.169`), or
     - fall back to `route.app`'s construction through a public path, or
     - add a comment linking to routing.py.
4. **Rule 1 on the live server log: PASS.**
   - .claude/state/process-backend.log has 144 lines. 142 are strict JSON, with NaN and Infinity rejected. The other 2 are uvicorn's pre-logging-config banners, the same as in earlier groups.
   - There are 0 raw PAN or Aadhaar matches (all separator and case variants).
   - There are no Bearer, Authorization or token fields. The only long tokens are correlation UUIDs.
   - Keys present: timestamp, level, logger, message, correlation_id, method, path, status, duration_ms, color_message.

## Advisories (carried and new)

- **Contract text:**
  - T-E19..T-E22 split on `**Bureau flag penalties**`, but the source has a trailing colon. The contract should be amended.
  - A-E20 and A-E22 print false-positive matches but exit 0. One is a bureau_stub.py docstring, the other a .pyc file. They should use `--include='*.py'`.
- **Private import:** `fastapi._body_limit` is pinned but private. See probe 3.
- **Shared database across app instances:** two create_app() instances share the process-global in-memory engine (StaticPool). If both lifespans are open at the same time, the second startup re-seeds and raises UNIQUE users.id. This predates the change and is not caused by the binding; sequential lifespans work.
- **Carried from earlier evaluations:**
  - A 405 response uses code VALIDATION_ERROR (E1-S4).
  - bearer_token accepts extra whitespace.
  - EOD re-run on the same date writes a second audit row.
  - EodResult.last_eod_run_at is naive.
  - DisbursementService calls the rail before the application state transition.

## Probe scripts

/private/tmp/claude-501/s/200846268331/scratchpad/ev/: probe_app.py, probe_ovr.py, probe_min.py, probe_bind.py, probe_every.py, probe_cors.py. Outputs are in run2/.

## Features

All PASS: F044 F045 F046 F047 F048 F049 F063 F064 F065 F066 F067 F068 F097 F098 F099 F100 F101 F102 F167 F168 F169 F170 F171 F172 F173 F174 F202 F203 F204 F205.
