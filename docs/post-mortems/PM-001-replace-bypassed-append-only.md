# PM-001: `INSERT OR REPLACE` bypassed the append-only tables

| Field | Value |
|-------|-------|
| Severity | High: audit and policy history could be forged or deleted (NFR-02 broken) |
| Group / story | Group C, E1-S3 (append-only Alembic migrations) |
| Detected by | Evaluator independent probe `EVAL-AO-01` (not by any contract check) |
| Evidence | [`specs/reviews/eval-failures-005.json`](../../specs/reviews/eval-failures-005.json); [`.claude/state/failures.md`](../../.claude/state/failures.md) failure #3; [`.claude/state/iteration-log.md`](../../.claude/state/iteration-log.md) group C |
| Fix commit | `89f02ab feat: implement group C` (the fix landed inside the group commit; there is no separate fix commit) |
| Learned rule | Rule 2 in [`.claude/state/learned-rules.md`](../../.claude/state/learned-rules.md) |

## Symptom

Raw SQL could rewrite or delete rows in all six append-only tables (`policy_versions`,
`application_state_history`, `decisions`, `instalments`, `instalment_payments`, `audit_log`)
by using `INSERT OR REPLACE` or `REPLACE INTO`. In the evaluator's probes on the shared
engine:

- an `audit_log` row's summary was overwritten;
- a SUPERSEDED policy snapshot's document was replaced;
- inserting a new ACTIVE policy version with `OR REPLACE` **silently deleted** ACTIVE
  version 1 through the `uq_policy_versions_one_active` conflict.

`UPDATE`, `DELETE` and `ON CONFLICT DO UPDATE` were correctly blocked. All 31 contract files
and checks A-C01..A-C14, S-C01..S-C03, T-C01..T-C22 passed.

## Timeline (UTC)

| Time | Event |
|------|-------|
| 2026-12-12 19:50:16 | Group C evaluation, iteration 1: verdict FAIL on `EVAL-AO-01` (blocking), file `backend/src/repository/database.py:17` |
| (same session) | Self-heal attempt 1: connect listener sets `recursive_triggers=ON`; REPLACE regression tests added and "verified red without the pragma: 14 failures" |
| 2026-12-12 20:18:47 | Group C passes; committed as `89f02ab` (backend 100 % line and branch, 444 tests) |
| 2026-12-12 23:39:54 | Group D adds `test_no_pragma_outside_database.py` (in `83f0b5b`), closing the residual risk noted in the failure log |

## Environment-first diagnosis

The defect was a property of the runtime environment (the SQLite connection settings), not
of the trigger SQL, so the environment is where the diagnosis had to start.

**What the record shows was checked** (`eval-failures-005.json`):

| Environment factor | Finding |
|--------------------|---------|
| DB engine and pool | Probes ran on the **shared** engine (in-memory SQLite, `StaticPool`), with foreign keys and CHECK constraints on, i.e. the real runtime configuration, not a test double |
| Connection pragmas | The connect listener (`_enable_foreign_keys`, `database.py:17-20`) set only `foreign_keys=ON`; `recursive_triggers` was `0` |
| Control environment | A control engine with `PRAGMA recursive_triggers=ON` made the same `REPLACE` abort with `append-only`. Changing only the environment flipped the result, which isolated the cause |
| DB state | The probe used the seeded state (policy v1 ACTIVE), which is how the one-active unique index produced the silent delete |

**Re-checked on 2026-12-20** (this document):

| Check | Result |
|-------|--------|
| `sqlite3.sqlite_version` in the backend venv | 3.53.1 |
| SQLAlchemy / FastAPI from `uv.lock` | 2.1.10 / 0.168.0 |
| `backend/src/repository/database.py` | `_configure_connection` runs `PRAGMA foreign_keys=ON` and `PRAGMA recursive_triggers=ON` |
| `uv run pytest -q tests/unit/repository/test_database.py tests/unit/repository/test_migrated_schema.py tests/architecture/test_append_only.py tests/architecture/test_no_pragma_outside_database.py tests/api/test_dependency_overrides.py` | 354 passed |

## Root cause

SQLite performs `REPLACE` conflict resolution as an implicit **delete plus insert**. DELETE
triggers fire on that implicit delete **only when `PRAGMA recursive_triggers=ON`**. Append-only
enforcement relied on `BEFORE UPDATE/DELETE … RAISE(ABORT)` triggers, but the connection never
enabled recursive triggers, so `REPLACE` slipped past every `trg_*_no_delete` trigger.

## Fix

`backend/src/repository/database.py`:

```python
def _configure_connection(dbapi_connection: Any, _record: Any) -> None:
    """Enforce FKs and fire DELETE triggers on REPLACE conflict resolution (append-only)."""
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA recursive_triggers=ON")
    cursor.close()
```

## Prevention added

| Layer | Prevention |
|-------|------------|
| Tests | `test_replace_on_primary_key_conflict_is_rejected` (every append-only table × `INSERT OR REPLACE` / `REPLACE INTO`) and `test_replace_cannot_displace_the_active_policy` in `backend/tests/unit/repository/test_migrated_schema.py`; `test_database.py` asserts `PRAGMA recursive_triggers` is `1` |
| Architecture test | `backend/tests/architecture/test_no_pragma_outside_database.py`: pragmas may only be set in `database.py` |
| Architecture test | `backend/tests/architecture/test_append_only.py`: every write path (repository API, ORM update/delete, bulk, raw SQL, REPLACE, upsert) leaves stored rows unchanged |
| Rule | Learned rule 2: prove a guarantee holds through **every** path, and confirm the test is red without the fix |
| Hook | `policy-immutability-check.js` (gap-closure Phase 1) also blocks edits to published policy and migration files at write time |
