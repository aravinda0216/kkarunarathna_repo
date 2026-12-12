# Evaluator Report: Group C (E1-S3, E5-S3), re-evaluation after self-heal attempt 1

- Date: 2026-12-12T20:18:02Z
- Branch: feat/truelend-v1
- Verification mode: backend-only group. No API or Playwright checks are in the contract, so every check is a contract command or a probe.
- Prior failure: EVAL-AO-01 (specs/reviews/eval-failures-005.json). INSERT OR REPLACE and REPLACE INTO got past the append-only triggers because PRAGMA recursive_triggers was off.
- Fix under test: `_configure_connection` connect listener in backend/src/repository/database.py sets `foreign_keys=ON` and `recursive_triggers=ON`.

## Verdict: PASS

## 1. Contract commands (sprint-contracts/group-C.json, run exactly as written)

| Check | Result |
|---|---|
| files_must_exist | all present |
| T-C01..T-C18 | all RC 0 |
| T-C19 | RC 0, 333 passed |
| T-C20 | RC 0, 444 passed, 100.00% line+branch (703 stmts, 132 branches), all 7 new modules measured |
| T-C21 | RC 0, mypy: no issues in 33 source files |
| T-C22 | RC 0, Rule 1: 25 strict-JSON lines, no raw PAN/Aadhaar |
| A-C01..A-C14 | all RC 0 |
| S-C01 | RC 0, 19 tables, 23 named indexes match data-models section 3 |
| S-C02 | RC 0, append-only triggers and policy transition rules enforced |
| S-C03 | RC 0, fixture equals data-models 4.1 |

## 2. Append-only adversarial probes

I ran these on the shared engine through both its raw DBAPI connection and SessionLocal. Foreign keys and CHECK constraints were deliberately switched off, so only the triggers stood in the way. Pragmas on the shared connection were fk=1 and recursive_triggers=1.

For each of the 6 tables (policy_versions, application_state_history, decisions, instalments, instalment_payments, audit_log):

- **Aborted with `append-only`, existing rows unchanged:**
  - UPDATE, DELETE, DELETE ... RETURNING
  - UPSERT ON CONFLICT DO UPDATE
  - INSERT OR REPLACE, REPLACE INTO
  - UPDATE OR REPLACE that collides on the PK
  - UPDATE OR IGNORE, UPDATE OR FAIL, UPDATE OR ROLLBACK
- **Secondary unique indexes** (uq_policy_versions_one_active, uq_instalments_loan_no): INSERT OR REPLACE with a new PK and UPDATE OR REPLACE both aborted with `append-only`.
- **INSERT OR IGNORE / ON CONFLICT DO NOTHING on a duplicate:** silently does nothing and the existing row is unchanged. This is not a breach because nothing appended is changed or removed.
- **INSERT OR FAIL on a duplicate:** fails with a UNIQUE constraint error.
- **Existing rows changed in any case: 0.**

policy_versions transitions:
- Blocked: SUPERSEDED->ACTIVE, a second ACTIVE insert (unique index), supersede plus a field edit, ACTIVE->ACTIVE no-op update, REPLACE of v1, and REPLACE of v2 back to ACTIVE.
- Allowed, as specified: ACTIVE->SUPERSEDED.

The replace_probe.py and replace2.py cases from failure 005 now abort with `append-only`.

Other connection paths:
- A plain `sqlite3.connect(':memory:')` gets a separate private database and cannot see the app tables.
- A fresh `create_shared_engine()` connection has fk=1 and recursive_triggers=1.
- Nothing in src/ runs PRAGMA, uses raw_connection or OR REPLACE, or creates another engine. The only `on_conflict_do_update` is in ids.py, on id_sequences, which is not an append-only table.

Residual risk, not treated as a defect: code that can run arbitrary SQL can still issue `PRAGMA recursive_triggers=OFF` on the StaticPool connection, and the setting would last for the whole process. The listener only runs on connect. This needs the same level of access as DROP TRIGGER, and no application code does it. A possible hardening step is to re-assert the pragma on checkout, or have an architecture test ban PRAGMA in src/.

Connection-leak probe: 1 sqlite connection after 270 session cycles. Only the shared connection is still open at interpreter exit.

## 3. Rule 1 sanity check

`bootstrap.startup()` ran at LOG_LEVEL=DEBUG, once with SEED_DEMO_DATA=true and once with false, plus an adversarial DEBUG record:
- PAN in upper and lower case
- Aadhaar with spaces
- an int Aadhaar in `extra`
- a PAN used as a dict key with a set value

Results: 13/13 lines parse as strict JSON (NaN/Infinity rejected), all records were kept, and there are 0 raw PAN/Aadhaar occurrences. Every value is masked as XXXXX1234X / XXXX XXXX 0123.

## Per-feature verdict

| Feature | Verdict |
|---|---|
| F011, F012, F013, F014, F015 (E1-S3) | PASS |
| F103, F104, F105, F106, F107, F108, F109 (E5-S3) | PASS |
