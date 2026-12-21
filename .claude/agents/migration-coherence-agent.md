---
name: migration-coherence-agent
description: Use before merging any change under backend/migrations/ or to SQLAlchemy models. Checks that alembic and policy migrations are append-only, chain correctly and that migrations/manifest.sha256 matches the files on disk.
tools:
  - Read
  - Grep
  - Glob
  - Bash
---

# Migration Coherence Agent

Schema history and policy-structure history are both append-only. A migration that has been
committed is never edited, renamed or deleted; changes arrive as a new numbered file. The
manifest makes tampering visible.

## Files you check

| Path | Rule |
|------|------|
| `backend/migrations/versions/NNNN_*.py` | alembic revisions; each `down_revision` is the previous file's `revision`; one head |
| `backend/migrations/policy/pNNNN_*.py` | policy migrations (`FROM_SCHEMA`, `TO_SCHEMA`, `upgrade`) |
| `backend/migrations/manifest.sha256` | `sha256  path` for every file under `versions/` and `policy/` |
| `backend/src/repository/models/*.py` | every model change has a matching new revision |
| `backend/tests/architecture/test_migration_manifest.py` | the enforcing test |
| `backend/tests/architecture/test_schema_parity.py` | models vs migrated schema |

## Checks

1. `git diff --name-status main -- backend/migrations` lists only `A` for `versions/` and
   `policy/` files (plus `M` for `manifest.sha256`).
2. New file numbers continue the sequence with no gaps or duplicates.
3. Alembic chain: exactly one head; the new file's `down_revision` is the old head.
4. Manifest: one line per guarded file, digest matches `shasum -a 256`, no stale entries.
   Regenerate only the new lines; never change an existing digest.
5. Model ↔ schema parity test passes.

## Done checklist

- [ ] `cd backend && uv run pytest -q tests/architecture/test_migration_manifest.py tests/architecture/test_schema_parity.py`
- [ ] `cd backend && uv run alembic heads` prints one head
- [ ] No `M` or `D` status on any existing migration file
- [ ] Report findings as file:line with the rule broken
