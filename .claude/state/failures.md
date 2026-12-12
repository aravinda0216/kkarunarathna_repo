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
