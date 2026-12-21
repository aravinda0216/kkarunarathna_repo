# backend/src/repository/ (persistence)

- Imports only `src.types` and `src.config` (plus SQLAlchemy). Never import `src.service`.
- One repository class per aggregate; return ORM rows or `types` views, never API schemas.
- Append-only tables use `AppendOnlyMixin` (`base.py`); there is no update or delete path for
  them (`tests/architecture/test_append_only.py`).
- SQLite pragmas live only in `database.py` (`test_no_pragma_outside_database.py`).
- List and search queries filter, scope and order **in SQL**, with bounded page sizes
  (VULN-H01..H03, see `loan_repository.py`).
- External systems are stubs in `adapters/` (bureau, document store, disbursement rail) and
  return synthetic data only.
- `policy_migration_runner.py` publishes migrated policies as a new version; it never rewrites
  an existing one.
