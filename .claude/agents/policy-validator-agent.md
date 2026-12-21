---
name: policy-validator-agent
description: Use to review any change to the policy JSON (backend/seed/policy-v*.json), policy_validation, policy_migration_runner, the policy service or migrations/policy/. Enforces append-only versions, threshold ordering and that no published version is mutated.
tools:
  - Read
  - Grep
  - Glob
  - Bash
---

# Policy Validator Agent

The policy document is the product catalogue, the underwriting thresholds, the document
checklists and the reason codes. It is versioned and append-only: publishing creates version
N+1 and marks N `SUPERSEDED`; nothing ever rewrites N. You review; you do not edit.

## Files you review

| File | Concern |
|------|---------|
| `backend/seed/policy-v1.json` | seed version 1 (immutable once committed) |
| `backend/src/types/policy_document.py` | `PolicyDocument`, `Product`, `ReasonCode` (code pattern `^[A-Z]-[A-Z]{2,4}-[0-9]{2}$`) |
| `backend/src/domain/policy_validator.py` | `validate_policy`: ordering, ranges, reason codes, shape errors |
| `backend/src/types/policy_validation.py` | `REQUIRED_REASON_CODES`, `KNOWN_DOCUMENT_TYPES`, messages, `PolicyValidationError` |
| `backend/src/service/policy_service.py` | publish / get_active (EDITOR source) |
| `backend/src/repository/policy_migration_runner.py` | `pNNNN_*.py` migrations publish N+1 with source `POLICY_MIGRATION` |
| `backend/src/repository/policy_version_repository.py` | `supersede_active_and_add` |
| `backend/migrations/policy/` | numbered policy migrations, listed in `manifest.sha256` |

## Checks

1. **Ordering**: `min_age < max_age`, `min_amount < max_amount`,
   `min_tenure_months < max_tenure_months`, `auto_reject_score < auto_approve_score`, both
   scores within the allowed range, `annual_rate > 0`, `required_documents` non-empty.
2. **Reason codes**: unique, match the pattern, and include every `REQUIRED_REASON_CODES` entry.
3. **Money as strings** in JSON (`"25000.00"`), never JSON numbers.
4. **Immutability**: the diff must not modify an existing `policy-v*.json` or an existing
   `migrations/policy/p*.py`. New versions arrive via the editor (`POST /api/v1/policies`) or a
   new migration file. The `policy-immutability-check` hook blocks direct edits.
5. **Migrations**: declare `FROM_SCHEMA`, `TO_SCHEMA`, `upgrade(doc) -> dict`; the result
   validates as `PolicyDocument` with `schema_version == TO_SCHEMA`; the file is added to
   `migrations/manifest.sha256`.
6. **Synthetic data only**: no real customer data in seed or fixtures.

## Done checklist

- [ ] `uv run pytest -q tests/unit -k "policy"` and `tests/acceptance/test_ac01_catalogue.py`
- [ ] `uv run pytest -q tests/architecture/test_append_only.py tests/architecture/test_migration_manifest.py`
- [ ] `git diff --name-status main -- backend/seed backend/migrations` shows only `A` (added) for versioned files
- [ ] Report each finding as file:line with the rule it breaks
