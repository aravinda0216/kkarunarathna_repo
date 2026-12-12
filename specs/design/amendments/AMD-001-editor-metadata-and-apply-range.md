# AMD-001 — Policy Editor metadata endpoint and non-blocking Apply range checks

| Field | Value |
|---|---|
| Status | Approved by user, 2026-12-12 (design gate) |
| Affects | E4-S1, E4-S2, E4-S3, E6-S3, E2-S4 (text only) |
| Files changed | `api-contracts.md`, `api-contracts.schema.json`, `data-models.md`, stories E4-S1 / E6-S3 / E2-S4, `features.json` (F135 updated, F240 added), `dependency-graph.md` |

## 1. Engine-required reason codes and document types come from the API

**Problem.** The non-deletable reason codes (`REQUIRED_REASON_CODES`) existed only as a backend constant, and no endpoint listed document types and labels, so the E4-S2/E4-S3 mockups kept client-side copies that could drift.

**Change.** New endpoint **EP-36 `GET /api/v1/policies/editor-metadata`** (POLICY_MANAGER, ADMIN) returning:

```json
{
  "required_reason_codes": ["A-OK-01", "R-AGE-01", "R-AMT-01", "R-TEN-01", "R-INC-01", "R-SCR-01", "R-SCR-02"],
  "document_types": [{"document_type": "ADDRESS_PROOF", "label": "Address proof"}, "..."]
}
```

- `required_reason_codes` is read from `REQUIRED_REASON_CODES` in `policy_validation.py`.
- `document_types` = backend `KNOWN_DOCUMENT_TYPES` (seeded with every type in policy-v1) merged with every type found in any published version, sorted by code.
- The Angular Policy Editor must not hard-code either list. The mockups' client-side lists are placeholders for this call.
- **Routing:** register `/policies/editor-metadata` **before** `/policies/{version}` (an integer path parameter), or FastAPI will return 422 for it.
- Traceability: E4-S1 AC5 → F240.

## 2. Apply screen: amount/tenure range is a warning, not a block

**Problem.** The E6-S3 mockup blocked Submit when amount or tenure was outside the product range, but the server treats these as hard rules that yield **AUTO_REJECT** with a reason code (BR-06). Blocking in the browser would hide those rejections from the audit trail and the SM-03 automatic-decision metric.

**Change.** Out-of-range amount or tenure shows a **non-blocking inline warning**. Submit stays enabled, and the server records AUTO_REJECT with `R-AMT-01` / `R-TEN-01`. Income below the minimum is unchanged: the server returns 422 `POLICY_VIOLATION` (BR-04), shown in the existing alert. The mockup's "Error: amount/tenure out of range" state is a warning state for implementation purposes. F135 steps updated to match.

## 3. Text alignment

E2-S4 AC5 now names the contract's fields `last_eod_business_date` and `last_eod_run_at` (was `last_eod_run`). No behaviour change.
