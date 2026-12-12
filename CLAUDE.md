# loan-origination-platform

A configurable loan-origination platform for banks that lets the business launch new loan
products without code changes. It covers the full application → disbursement → repayment
lifecycle, with policy-driven underwriting rules that are configured, not coded.

## Quick Reference

**Backend (FastAPI, Python 3.12):** `cd backend && uv run pytest -x -q` | `uv run ruff check --fix .` | `uv run mypy src/`
**Frontend (Angular):** `cd frontend && npx ng test` | `npm run lint` | `npx tsc --noEmit -p tsconfig.app.json`
**Run locally:** `./init.sh` (backend on :8000, Angular on :4200)
**Database:** SQLite **in-memory** via SQLAlchemy. Data resets on every restart, so seed data loads at startup.

## Architecture

Strict layered architecture: Types → Config → Repository → Service → API → UI.
One-way dependencies only. See `.claude/architecture.md` for full rules.

Product, eligibility, underwriting and pricing logic is **data, not code**: rule definitions
(JSON) are stored in the DB and evaluated by the rules-engine service. Never hard-code a
product-specific `if` in a service. Add a rule or a product config instead.

## Where to Find Things

| What | Where |
|------|-------|
| Project manifest | `project-manifest.json` |
| Architecture rules | `.claude/architecture.md` |
| Quality principles | `.claude/skills/code-gen/SKILL.md` |
| Testing patterns | `.claude/skills/testing/SKILL.md` |
| Evaluation rubric | `.claude/skills/evaluation/SKILL.md` |
| Sprint contract format | `.claude/skills/evaluation/references/contract-schema.json` |
| Playwright patterns | `.claude/skills/evaluation/references/playwright-patterns.md` |
| Human control knobs | `.claude/program.md` |
| Session recovery | `claude-progress.txt` |
| Feature tracking | `features.json` |
| Learned rules | `.claude/state/learned-rules.md` |

## Pipeline Commands

| Command | Purpose |
|---------|---------|
| `/brd` | Socratic interview → BRD |
| `/spec` | BRD → stories + features.json |
| `/design` | Architecture + schemas + mockups |
| `/build` | Full 8-phase pipeline |
| `/auto` | Autonomous ratcheting loop |
| `/implement` | Code gen with agent teams |
| `/evaluate` | Run app, verify contract |
| `/review` | Evaluator + security review |
| `/test` | Test plan + Playwright E2E |
| `/deploy` | Docker Compose + init.sh |

## Code Style

- TDD mandatory: test first, then implement
- 100% meaningful coverage target, 80% floor
- Functions < 50 lines, files < 300 lines
- Static typing everywhere (zero `any`; mypy strict, TS `strict: true`)
- Money as `Decimal` (backend) / string-encoded decimals in the API, never floats
- See `.claude/skills/code-gen/SKILL.md` for full rules

## Git

Branch: `<type>/<description>` (e.g., `feat/product-config`)
Commits: conventional format (`feat:`, `fix:`, `refactor:`, `test:`, `docs:`)
