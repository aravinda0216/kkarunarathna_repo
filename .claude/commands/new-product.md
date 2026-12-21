---
description: Add a new loan product through the policy (data only, no code change), publish it as a new policy version, then run the AC-01/AC-02 tests
argument-hint: <PRODUCT_CODE> <short description of limits, rate and documents>
---

# Add a loan product: $ARGUMENTS

A loan product is **data**. You must not change any Python or TypeScript to add one. If you
think a code change is needed, stop and tell the user why.

## Steps

1. Read the active policy: `GET /api/v1/policies/active` (sign in as the seeded
   POLICY_MANAGER from `backend/seed/users.json`) or, offline, `backend/seed/policy-v1.json`
   for the field list. Read `backend/src/types/policy_document.py` for the `Product` schema.
2. Draft the product from the arguments: `code`, `name`, `min_monthly_income`, `min_age`,
   `max_age`, `min_amount`, `max_amount`, `min_tenure_months`, `max_tenure_months`,
   `annual_rate`, `auto_approve_score`, `auto_reject_score`, `required_documents`.
   Money and rates are **strings** with two decimals. Ask the user for any missing value;
   never guess a threshold.
3. Validate before publishing: `POST /api/v1/policies/validate` with the whole document
   (active document + new product). Fix every error it returns (ordering, ranges, reason codes).
4. Publish through the editor flow: the Policy Editor screen (`/policy`, Angular
   feature `frontend/src/app/features/policy-editor/`) or `POST /api/v1/policies` with a
   change note. This creates version N+1 and supersedes N. **Never edit
   `backend/seed/policy-v*.json`** (the `policy-immutability-check` hook blocks it).
5. If the product must exist in seed data for every fresh start, add it through a new policy
   migration `backend/migrations/policy/pNNNN_add_<code>.py` and append its digest to
   `backend/migrations/manifest.sha256`. Ask the `policy-validator-agent` and
   `migration-coherence-agent` to review it.
6. Verify:
   ```bash
   cd backend && uv run pytest -q tests/acceptance/test_ac01_catalogue.py tests/acceptance/test_ac02_checklist.py
   curl -s localhost:8000/api/v1/catalogue | python3 -m json.tool
   ```
   The new product appears in the catalogue with its checklist; existing applications keep
   their pinned version.
7. Report: the new policy version, the product JSON, and the test results.
