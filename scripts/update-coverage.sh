#!/usr/bin/env bash
# Regenerate the two committed coverage reports:
#   backend/coverage.xml          (Cobertura XML, full backend suite incl. integration tests)
#   frontend/coverage/lcov.info   (LCOV, every Vitest spec)
# Paths inside both are relative to their package, so no machine path is committed.
set -euo pipefail

root="$(cd "$(dirname "$0")/.." && pwd)"

(cd "$root/backend" && uv run pytest -q --cov=src --cov-branch --cov-report=xml --cov-report=term)
(cd "$root/frontend" && npx vitest run --coverage)

if grep -q "$HOME" "$root/backend/coverage.xml" "$root/frontend/coverage/lcov.info"; then
  echo "coverage report contains an absolute home path; not safe to commit" >&2
  exit 1
fi
echo "Updated backend/coverage.xml and frontend/coverage/lcov.info"
