# Knowledge Deposits

Recurring mistakes from the TrueLend build, and where each lesson was encoded back into the
system so that it cannot silently recur. Sources:
[.claude/state/failures.md](../.claude/state/failures.md),
[.claude/state/learned-rules.md](../.claude/state/learned-rules.md),
[.claude/state/iteration-log.md](../.claude/state/iteration-log.md) and
[specs/reviews/](../specs/reviews/).

"Encoded in" is either **enforced** (a test, hook or CI job fails when the mistake recurs) or
**guidance** (text an agent reads; nothing fails automatically).

| # | Recurring mistake | Occurrences (evidence) | Encoded in | Kind |
|---|-------------------|------------------------|------------|------|
| 1 | PII redaction that allowlists "safe" types or scans a different text than the serializer emits | Group B failure #2 (2 self-heal attempts), Group B follow-up hardening, and five later redaction findings (labelled VULN-001, -004, -006, -007, -008 in the docstrings of the tests that fix them; the IDs are numbered per review, so they do not match `security-review-final.md`) | Learned **rule 1**; default-deny `backend/src/config/masking.py`; `SecretStr` PAN/Aadhaar (`6346a41`); tests `backend/tests/security/test_pii_logs.py`, `unit/types/test_identifier_serialisation.py`, `api/test_free_text_redaction.py`, `api/test_policies_validate_redaction.py`, `api/test_upload_filename_safety.py`, `api/test_validation_error_field_redaction.py` | enforced |
| 2 | A low-level shortcut silently bypasses a framework or database guarantee while every contract check stays green | Group C failure #3 ([PM-001](post-mortems/PM-001-replace-bypassed-append-only.md)), Group E failure #4 ([PM-002](post-mortems/PM-002-dependency-overrides-ignored.md)) | Learned **rule 2**; `backend/tests/architecture/test_append_only.py` (every write path), `test_no_pragma_outside_database.py`, `unit/repository/test_migrated_schema.py` (REPLACE), `api/test_dependency_overrides.py` (every route × dependency); FastAPI cap `641cc99` | enforced |
| 3 | Sprint-contract probes with hand-typed counts or untested spec anchors | T-A04 (25 vs 23 pairs), T-D31 (10 vs 9 rows), T-E19..T-E22 (`**Bureau flag penalties**` anchor), and again T-H02 (25 vs 27, group H evaluation) | Learned **rule 3**, injected verbatim into every teammate prompt by `.claude/skills/implement/SKILL.md` step 4 | guidance only: no automated check; T-H02 shows it recurred |
| 4 | Contract checks and ratchets go stale across groups (a later group legitimately changes what an earlier check pinned) | [FL-001](fix-loops/FL-001-group-g-reevaluation.md): A-G06, A-G07, T-G10 at `cdcb8c4` | Contract amendments `cf821b6`; real breach fixed by the split in `db67367`; coverage restored `d9e2c20`. The CI `quality-gate` keeps the absolute 80 % floor | partly enforced: the per-group ratchet is not carried automatically |
| 5 | E2E screen specs share backend state and flake at the default 6 workers | Group H regression (E10-S4 F213 row count 33 vs 31) in the group J evaluation; P-G01 autocomplete race | `c550860` (wait for the option panel); `e2e/CLAUDE.md` (journeys alone, fresh seeded backend); `claude-progress.txt` notes (run screen specs with `--workers=1`) | guidance only: the cross-spec data isolation debt remains |
| 6 | Accessibility checked only in the signed-out state | Group A failure #1 (design score 4.23, sign-out contrast 2.66:1) | Signed-in axe scan added to the E2E suite; `expectNoSeriousA11yViolations` in `e2e/fixtures/axe.ts` used per screen; `e2e/CLAUDE.md` | enforced (per spec that calls it) |
| 7 | Float arithmetic in money code (EMI rounding drift) | BRD §11.6 risk. No recorded failure: prevented from the start | `backend/tests/architecture/test_no_float_money.py`, `test_calculator_no_float.py`; **`interest-precision-check` hook** (gap-closure Phase 1) blocks `float(`, float literals and `math.pow` in money code at write time; [repayment-schedule-builder skill](../.claude/skills/repayment-schedule-builder/SKILL.md) | enforced |
| 8 | Editing a published policy version or migration in place | NFR-02/NFR-05 risk, related to PM-001 | `test_append_only.py`, `test_migration_manifest.py`; **`policy-immutability-check` hook** (gap-closure Phase 1) blocks edits to existing `policy-v*.json`, `migrations/versions/*.py` and `migrations/policy/p*.py`; [policy-validator-agent](../.claude/agents/policy-validator-agent.md), [migration-coherence-agent](../.claude/agents/migration-coherence-agent.md) | enforced |

## Hooks added from these lessons

Both run as `PreToolUse` hooks on `Write|Edit` (registered in `.claude/settings.json`) and are
tested by `node --test .claude/hooks/__tests__/*.test.js` in the `hooks:test` CI job.

- [`interest-precision-check.js`](../.claude/hooks/interest-precision-check.js) (row 7):
  exit 2 with a fix message on float usage in `backend/src/{service,types,domain}` money files;
  test files allowed. It produced no false positives on the 24 existing in-scope files when
  added.
- [`policy-immutability-check.js`](../.claude/hooks/policy-immutability-check.js) (row 8):
  exit 2 on any edit to an existing published policy version or migration file; new files allowed.

## Open items

- Row 3 has no enforcement. A contract-lint step that rejects literal counts in probe
  assertions would turn the rule into a check.
- Row 4: the coverage ratchet is per-group text in each contract, not a stored baseline that
  CI compares against.
- Row 5: screen specs still rely on `--workers=1` instead of isolated test data.
- `.claude/agents/generator.md` step 1 says to read `docs/learned-rules.md`, but the file is
  `.claude/state/learned-rules.md` (line 31 of the same file has the right path).
