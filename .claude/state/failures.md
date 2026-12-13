# Failure Log
<!-- Append-only. Used for pattern detection → learned rules extraction. -->
<!-- When 2+ entries share the same Category, extract a Learned Rule to .claude/state/learned-rules.md -->

<!-- ENTRY FORMAT (copy this for each new failure):

## Group {ID} — Failure #{N}
- **Date:** {ISO 8601}
- **Category:** {lint_format | type_error | test_failure | import_error | coverage_drop | api_check_fail | playwright_fail | design_score_low | docker_fail | architecture_drift}
- **Story:** {story ID}
- **Attempt 1:**
  - Error: {error message with file:line if available}
  - Fix: {what was tried}
  - Result: FAIL — {why it failed}
- **Attempt 2:**
  - Error: {error message}
  - Fix: {what was tried}
  - Result: FAIL — {why it failed}
- **Attempt 3:**
  - Error: {error message}
  - Fix: {what was tried}
  - Result: FAIL — 3 attempts exhausted
- **Escalation:** User notified. Marked BLOCKED. Skipped to next group.
- **Pattern:** {describe the recurring pattern if visible}

-->

## Group A — Failure #1 (RESOLVED on self-heal attempt 1)
- **Date:** 2026-12-12T15:10:23Z
- **Category:** design_score_low
- **Story:** E1-S5
- **Attempt 1:**
  - Error: Design critic weighted 4.23 < 6. Sign out button contrast 2.66:1 (Material toolbar button override of --mat-button-text-label-text-color); no visible focus ring on primary toolbar; stock M3 azure theme instead of mockup navy #1f4b7a.
  - Fix: Set --mat-toolbar-container-background/text-color tokens; amber focus ring in toolbar; custom navy M3 palette; brand mark + 600 wordmark; signed-in axe scan added to E2E.
  - Result: PASS — weighted 7.15.
- **Pattern:** Signed-out-only axe scans missed a signed-in contrast bug. Watch for recurrence; extract a rule on 2nd occurrence.

## Group B — Failure #2 (RESOLVED on self-heal attempt 2)
- **Date:** 2026-12-12T18:43:47Z
- **Category:** test_failure (assertion_error — PII leak, F009 / E1-S2 AC4)
- **Story:** E1-S2
- **Attempt 1:**
  - Error: PAN/Aadhaar logged in clear via set, bytes, object str(), 12-digit int and dict-key extras (mask_pii returned unhandled types unchanged; formatter json.dumps(default=str) stringified them after the filter ran).
  - Fix: Per-type handling in mask_pii + second mask_pii pass over the parsed payload in JsonFormatter.format.
  - Result: FAIL — floats were allowlisted as passthrough, so 123456789012.0 leaked; self-referencing extra raised RecursionError out of the filter.
- **Attempt 2:**
  - Fix: Inverted the default: only None/bool pass through; every other scalar is str()-scanned and replaced only if it contained PII; containers recurse with cycle guard ("<recursive>"); str() failures become "<unprintable>".
  - Result: PASS — 60 adversarial probe cases, zero raw PII, valid JSON, numbers stay numeric.
- **Pattern:** Allowlisting types as "safe" for redaction is the weak point; redaction must be default-deny. First test_failure entry — extract a rule if this category recurs.

## Group B — Follow-up hardening (user-requested, not a gate failure)
- **Date:** 2026-12-12T19:06:10Z
- **Category:** test_failure (PII / log safety advisories from Group B evaluation)
- **Story:** E1-S2
- **Issues closed:** hyphenated/spaced Aadhaar and lower/mixed-case PAN not masked; NaN/Infinity emitted as non-RFC JSON; non-JSON-encodable dict keys dropped the record; key whose str() raises made the log call raise; int subclass with misleading __str__ leaked a raw Aadhaar as a JSON number (found by probe).
- **Fix:** Separator-tolerant Aadhaar regex with digit-run boundaries; case-insensitive PAN match; NaN/Infinity -> strings with json.dumps(allow_nan=False); non-str keys coerced to masked strings; stringify() fallback "<unprintable>"; int/float scanned via their repr (what json emits); last-resort fallback line in JsonFormatter.
- **Result:** 333 tests, 100% coverage; 74 probe lines strict-JSON valid, zero raw PII, no "Logging error".
- **Pattern:** Second PII/log-safety issue in E1-S2 masking. Lesson reinforced: scan exactly what the serializer emits (repr for numbers, rendered keys), default-deny.

## Group C — Failure #3 (RESOLVED on self-heal attempt 1)
- **Date:** 2026-12-12T20:18:47Z
- **Category:** architecture_drift (append-only guarantee bypass)
- **Story:** E1-S3
- **Attempt 1:**
  - Error: EVAL-AO-01 — INSERT OR REPLACE / REPLACE INTO rewrote or deleted rows in all 6 append-only tables (audit_log summary forged, SUPERSEDED policy replaced, ACTIVE v1 silently deleted via one-active unique index). SQLite fires DELETE triggers on REPLACE's implicit delete only with PRAGMA recursive_triggers=ON; connect listener set only foreign_keys (backend/src/repository/database.py:17).
  - Fix: Connect listener _configure_connection sets foreign_keys=ON and recursive_triggers=ON; regression tests for REPLACE on PK and secondary-unique conflicts on every append-only table (verified red without the pragma: 14 failures).
  - Result: PASS — 0 rows changed across all conflict-resolution bypass probes.
- **Pattern:** First architecture_drift entry. Residual risk: pragma applied only on connect; consider re-applying on checkout or banning PRAGMA in src/ via architecture test.

## Group E — Failure #4 (RESOLVED on self-heal attempt 1)
- **Date:** 2026-12-13T15:06:58Z
- **Category:** architecture_drift (framework guarantee silently bypassed)
- **Story:** E2-S4
- **Attempt 1:**
  - Error: EVAL-E-ROUTE-01 — src/api/app.py mounted routers with app.router.routes.extend(router.routes) to keep a flat route inventory; each APIRoute kept dependency_overrides_provider=None, so app.dependency_overrides was silently ignored on every route (overridden current_actor still 401; clock override never called). All 85 contract checks passed — found only by independent probe.
  - Fix: _bind_to_app copies each APIRoute per app, sets dependency_overrides_provider=app and rebuilds the handler exactly as FastAPI's APIRoute.__init__ does; 29 regression tests parametrized over every route x dependency (22 red before fix).
  - Result: PASS — OpenAPI byte-identical to include_router control; 14-request response matrix identical; body limits, middleware, lifespan intact.
- **Pattern:** Second architecture_drift (after Group C REPLACE bypassing append-only triggers): a low-level shortcut silently bypassed a framework/database guarantee while all contract checks stayed green. Rule 2 extracted.
