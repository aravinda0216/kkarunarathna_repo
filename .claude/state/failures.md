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
