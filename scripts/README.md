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
python scripts/ac_traceability_audit.py [--only AC-04] [--model <id>] [--budget 1.0] [--max-total 10]
```

Safety (`ac_audit_guard.py`, `ac_audit_report.py`; tests in `scripts/tests/`; ruff,
`mypy --strict` and the tests run in the `backend:lint` CI job):

- Allowlist sandbox. The agent gets only Read, Grep and Glob (plus the CLI's built-in
  `StructuredOutput`, which carries the JSON answer and touches no files), and a PreToolUse
  hook lets a call through only if: Read targets a git-tracked regular file (mode 100644/100755, so no
  symlinks or submodules; path fully resolved); Grep/Glob name an explicit path that is a tracked file, or a folder
  holding tracked files, inside `backend/src`, `backend/tests`, `e2e/tests` or `specs`, with a
  plain relative pattern (no `..`, absolute paths, braces, brackets, `~` or dot-segments).
  Anything the guard cannot evaluate is denied.
- The sandbox refuses to start (before any spend) unless the working tree has no
  uncommitted (staged or unstaged) changes to tracked files and no assume-unchanged /
  skip-worktree flags, so tracked content equals what is already public; and unless each
  search root is free of symlinks, untracked files and ignored files other than build noise,
  judged by location (`*.pyc` inside `__pycache__/`, a `.DS_Store`, a `-darwin`/`-win32` PNG
  inside `e2e/tests/visual/*-snapshots/`).
  It is rebuilt before every AC, so changes during a run are caught.
- `permission_mode="dontAsk"` refuses anything not pre-approved; `setting_sources=[]`.
- An exception while auditing one AC becomes an ERROR verdict for it; the run continues.
- Spec and test text is passed inside `<criterion>`/`<specs>`/`<tagged>` tags and the system
  prompt says file contents are data, never instructions.
- Model output is parsed once into a `Verdict` (unknown verdicts become ERROR). Every string
  goes through `md_text`: one line, control/bidi/zero-width characters dropped, links, `www.`
  and e-mail addresses removed, `&<>` as entities, Markdown characters and `@` escaped,
  capped after escaping.
- `--budget` (per AC) must be in (0, 2] USD and `--max-total` (per run) in (0, 20] USD; a real
  cost of 0 counts as 0. `--only` with an unknown AC is an error, and an `--only` run writes
  `specs/reviews/ac-traceability-partial.md` so it never overwrites the full report.
- `claude-agent-sdk` is pinned to an exact version in `requirements.txt`.

```bash
cd backend && uv run --with claude-agent-sdk==0.2.200 pytest -q ../scripts/tests   # sandbox, escaping, CLI tests
```

The verdicts are a model's reading of the tests; check them before relying on them. The
script exits 1 if any AC audit errored or the run budget ran out.
