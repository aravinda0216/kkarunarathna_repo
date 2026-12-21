# backend/ (FastAPI, Python 3.12, uv)

- Commands (run here): `uv run pytest -x -q` · `uv run ruff check --fix . && uv run ruff format .` ·
  `uv run mypy --strict src tests` · `uv run alembic heads` (must print one head).
- Layout: `src/` app code (see `src/CLAUDE.md`), `tests/` (see `tests/CLAUDE.md`),
  `seed/` synthetic seed data, `migrations/` alembic + policy migrations.
- `seed/policy-v*.json` and every committed file under `migrations/versions/` and
  `migrations/policy/` are **append-only**: add a new file, never edit one (hook:
  `policy-immutability-check`). New migration files go into `migrations/manifest.sha256`.
- Seed and fixture data are synthetic: no real PAN, Aadhaar, names or phone numbers.
- New dependencies go through `uv add` (or `uv add --dev`) so `uv.lock` stays in sync; CI runs
  `uv sync --frozen`.
