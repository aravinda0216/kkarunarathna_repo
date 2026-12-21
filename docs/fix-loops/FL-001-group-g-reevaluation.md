# FL-001: Group G re-evaluation loop (stale checks, coverage ratchet, flaky autocomplete)

An autonomous fix loop run before the v1 work merged: **failure detected → reproduced and
classified → fixed → validated → PR**. Every step below cites a committed artefact.

| Field | Value |
|-------|-------|
| Trigger | Re-evaluation of groups G, H and I at `cdcb8c4`, after the post-group-J fixes (`93d9b76`, `95db7a9`, `cdcb8c4`) |
| Detection artefact | [`specs/reviews/eval-failures-012.json`](../../specs/reviews/eval-failures-012.json) (`head: cdcb8c4`, verdict `FAIL_AS_WRITTEN_PASS_ON_SUBSTANCE`) |
| Validation artefact | [`specs/reviews/evaluator-report.md`](../../specs/reviews/evaluator-report.md), section "Group G re-evaluation at 1340f5f" (PASS) |
| Landed in | PR #2, merge `96f708d` (2026-12-20) |

## 1. Detected

The evaluator re-ran group G's sprint contract (`sprint-contracts/group-G.json`) at `cdcb8c4`.
Four checks failed (`eval-failures-012.json`):

| Check | Observed | Classification (by the evaluator) |
|-------|----------|-----------------------------------|
| A-G06 files < 300 lines | `policy-editor.page.spec.ts` 320, `policy-editor.store.spec.ts` 393 | STALE_PROBE: files grew in later groups (`ec8185f` E4-S4, `ec1ac68` group I) |
| A-G07 protected files unchanged | `app.py`, `dependencies.py` (`95db7a9`), `tests/conftest.py` (`1fcb429`) changed | STALE_PROBE: intended later changes |
| T-G10 frontend coverage ≥ 99.40 % | 98.21 % statements, 98.5 % lines | STALE_THRESHOLD: ratchet not carried through groups H and I (still above the 80 % floor) |
| P-G01 E4-S2 autocomplete | `toHaveCount(4)` received 3 after ArrowDown + Enter | FLAKY: race between ArrowDown and the panel opening; passed on 3 fresh-backend reruns |

## 2. Reproduced and classified

The evaluator reran the failing checks before calling them failures, as the record shows:

- P-G01 passed on 3 consecutive fresh-backend reruns, so it was classed as a timing flake.
- A-G06 and A-G07 diffs were traced to the specific later commits named above, so they were
  classed as stale probes. "Product OK" (evaluator report, "Findings").
- T-G10 coverage was measured at HEAD (98.21 %). The evaluator noted the frontend diff since
  `4b9687f` was only `repayment-form` plus one test, so the drop was not attributed to the
  three fix commits. The record marks this "inferred, not measured at `4b9687f`".

## 3. Fixed

| Commit | Change | Addresses |
|--------|--------|-----------|
| `cf821b6` | `chore: amend stale group G/I contract checks (A-G06, A-G07, T-I05, T-I06)`: edits `sprint-contracts/group-G.json` and `group-I.json` | A-G06, A-G07 |
| `c550860` | `test: E4-S2 keyboard autocomplete waits for the option panel and highlighted option before Enter` (`e2e/tests/stories/E4-S2.spec.ts`, +6 lines) | P-G01 |
| `d9e2c20` | `test: restore frontend coverage to 99.70% statements` (13 spec files, +405 lines) | T-G10 |
| `db67367` | `test: split policy editor page and store specs below 300 lines` | the real 300-line breach behind A-G06 |

## 4. Validated

- `1340f5f` recorded the re-evaluation at `cdcb8c4` (`eval-failures-012.json`) and the final
  security review.
- Group G was then re-evaluated at `1340f5f`: **PASS** for every non-design check. Frontend
  T-G10 passed at 99.72 % statements and 99.87 % lines (613 tests); backend T-G08 passed with
  2287 tests at 100 % line and branch; P-G01 passed 3 of 3 runs with `--workers=1` ("the
  earlier flake did not recur").
- The evaluator also checked that the amended contract checks were still meaningful.
  A-G07 was "not weakened to always pass". A-G06 was flagged as only partly meaningful
  because it no longer sees later growth, which is why `db67367` split the two oversized
  spec files.

## 5. PR

All of the above was on `feat/truelend-v1` and merged to `main` in
`96f708d Merge pull request #2 from aravinda0216/feat/truelend-v1`. All 8 CI checks on PR #2
pass (`gh pr checks 2`: backend lint, typecheck and test; frontend lint, typecheck, test and
build; quality-gate).

## What the loop got right, and what it did not

- **Right:** it separated a product defect from a stale check before changing anything, and
  it did not weaken A-G07 to make it pass.
- **Not right:** amending a contract check (A-G06) hid a real rule breach until the split in
  `db67367`. The coverage ratchet was not carried between groups. Both are recorded as
  knowledge deposits ([knowledge-deposits.md](../knowledge-deposits.md)).
