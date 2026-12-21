# PM-002: `app.dependency_overrides` silently ignored on every route

| Field | Value |
|-------|-------|
| Severity | High for test integrity: overrides of auth, session or clock would silently hit real dependencies |
| Group / story | Group E, E2-S4 (stub sign-in and role enforcement at the API layer) |
| Detected by | Evaluator independent probe 4, `EVAL-E-ROUTE-01` (all contract checks were green) |
| Evidence | [`specs/reviews/eval-failures-008.json`](../../specs/reviews/eval-failures-008.json); [`.claude/state/failures.md`](../../.claude/state/failures.md) failure #4; [`.claude/state/iteration-log.md`](../../.claude/state/iteration-log.md) group E |
| Fix commit | `3852c23 feat: implement group E` (the fix landed inside the group commit) |
| Learned rule | Rule 2 in [`.claude/state/learned-rules.md`](../../.claude/state/learned-rules.md) |

## Symptom

After group E, overriding `current_actor` still returned 401, and an overridden clock was never
called. The live-app probe showed every route with `dependency_overrides_provider = None`:
`/api/v1/auth/users`, `/sign-in`, `/sign-out`, `/me`, `/api/v1/business-date` and `/health`.
Exception handlers, correlation IDs, CORS, the 404/405 envelopes and OpenAPI all still worked.
Only the override seam was broken. All 85 contract checks passed.

## Timeline (UTC)

| Time | Event |
|------|-------|
| 2026-12-13 (group E build) | To satisfy contract check S-E04, which lists app routes flat, `src/api/app.py` replaced `app.include_router(router)` with `app.router.routes.extend(router.routes)` (iteration log: "FastAPI 0.168 include_router hides paths from app.routes") |
| 2026-12-13 14:58:00 | Group E evaluation, iteration 1: FAIL on `EVAL-E-ROUTE-01` (blocking), `backend/src/api/app.py:48` |
| (same session) | Self-heal attempt 1: `_bind_to_app` added; 29 regression tests parametrised over every route × dependency, "22 red before fix" |
| 2026-12-13 15:06:58 | Group E passes and is committed as `3852c23`. OpenAPI byte-identical to an `include_router` control; 14-request response matrix identical |
| 2026-12-13 19:16:30 | `641cc99 chore: cap fastapi below 0.169`, pinning the private FastAPI internals the fix replicates |

## Environment-first diagnosis

**What the record shows was checked** (`eval-failures-008.json`, iteration log):

| Environment factor | Finding |
|--------------------|---------|
| Dependency version | FastAPI **0.168.0** (`uv.lock`). In this version `include_router` recreates each route with `provider=app`; routes built by a standalone `APIRouter` carry `provider=None`, and the handler captures the provider **when it is built** |
| Live app state | `create_app()` was built in a fresh process and the provider of every route read directly. All six were `None`. This ruled out test fixtures as the cause |
| Unaffected surfaces | Middleware, exception handlers, OpenAPI and `/docs` were checked and unaffected, narrowing the fault to route construction |

**Re-checked on 2026-12-20** (this document):

| Check | Result |
|-------|--------|
| FastAPI version in the backend venv | 0.168.0; `backend/pyproject.toml` pins `fastapi>=0.168.0,<0.169` |
| `backend/src/api/app.py` | `_bind_to_app` copies each route, sets `dependency_overrides_provider = app` and rebuilds the handler |
| `uv run pytest -q tests/api/test_dependency_overrides.py` (with the PM-001 suites) | 354 passed |

## Root cause

A low-level shortcut (`app.router.routes.extend(router.routes)`) was used to satisfy a check,
and it went under the framework's supported API. FastAPI binds the dependency-override
provider in the route handler at construction time. Copied routes were never rebuilt for the
app, so `app.dependency_overrides` was never consulted.

## Fix

`backend/src/api/app.py`:

```python
def _bind_to_app(route: APIRoute, app: FastAPI) -> APIRoute:
    bound = copy.copy(route)
    bound.dependency_overrides_provider = app
    bound.app = wrap_app_with_body_limit(
        request_response(bound.get_route_handler()), bound.max_body_size
    )
    return bound
```

This keeps the flat route listing S-E04 needs and replicates exactly what `APIRoute.__init__`
does.

## Prevention added

| Layer | Prevention |
|-------|------------|
| Tests | `backend/tests/api/test_dependency_overrides.py`: `test_every_route_uses_the_app_as_dependency_overrides_provider`, `test_routes_are_not_shared_between_apps`, `test_override_of_any_route_dependency_takes_effect` (parametrised over every route × dependency) |
| Dependency pin | `641cc99` caps FastAPI below 0.169, because the fix depends on private internals (`wrap_app_with_body_limit`) |
| Rule | Learned rule 2: prefer the framework API; if going lower, replicate it exactly and enumerate every path in a test |
| Process | Rule 2 is listed as applied in every later group (F onwards, iteration log "Learned Rules Applied: [1, 2, 3]") |
