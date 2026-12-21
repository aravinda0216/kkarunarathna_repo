# backend/tests/

| Folder | What | Naming |
|--------|------|--------|
| `unit/` | one module in isolation, mirrors `src/` | `unit/<layer>/test_<module>.py` |
| `api/` | FastAPI TestClient per router | `test_<router>[_<aspect>].py` |
| `integration/` | seeded stack (`-m integration`) | |
| `acceptance/` | one file per AC | `test_acNN_<slug>.py`, docstring starts `AC-NN` |
| `architecture/` | structural rules (layering, no float, append-only, manifest) | |
| `security/`, `performance/` | hardening and latency (`-m performance`) | |

- Write the failing test first and commit it as `test: … (red)`.
- Acceptance tests name their AC ID literally (docstring + `@pytest.mark.ac("AC-NN")`); see
  the `spec-to-test-generator` skill.
- Build data with `factories/` and derive limits from `seed/`; never hand-type thresholds.
- `Decimal("…")` for money in assertions; compare exact values, never `pytest.approx`.
- Synthetic identities only.
