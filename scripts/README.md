# scripts/

| Script | What it does | Needs |
|--------|--------------|-------|
| `presubmit-check.sh` | BC-AINE-003 rubric check over committed files (PASS / FAIL / REVIEW lines) | bash, git |
| `update-coverage.sh` | regenerates `backend/coverage.xml` and `frontend/coverage/lcov.info` | uv, npm |
| `ac_traceability_audit.py` | AC → test traceability audit with the Claude Agent SDK; writes `specs/reviews/ac-traceability.md` | `pip install -r scripts/requirements.txt`, `ANTHROPIC_API_KEY` |

## ac_traceability_audit.py

1. Reads AC-01..AC-10 and their criterion text from the table in `specs/app_spec.md`, and
   which feature specs (`specs/*_spec.md`) mention each one.
2. Scans for tagged tests: the pytest marker `pytest.mark.ac("AC-NN")` under `backend/tests`
   and the Playwright title tag `@AC-NN` under `e2e/tests`.
3. For each AC calls `claude_agent_sdk.query()` with `ClaudeAgentOptions(tools=["Read", "Grep",
   "Glob"], setting_sources=[], max_budget_usd=…, output_format=<JSON schema>)`. Claude reads the
   tests, looks for untagged ones, and returns COVERED / PARTIAL / MISSING with the gaps.
4. Writes the table and per-AC notes to `specs/reviews/ac-traceability.md`.

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r scripts/requirements.txt
python scripts/ac_traceability_audit.py --dry-run          # tag scan only, free
export ANTHROPIC_API_KEY=...                                # sends repo files to the Claude API
python scripts/ac_traceability_audit.py [--only AC-04] [--model <id>] [--budget 1.0]
```

The verdicts are a model's reading of the tests; check them before relying on them. The
script exits 1 if any AC audit errored.
