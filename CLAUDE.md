# loan-origination-platform

A configurable loan-origination platform for banks that lets the business launch new loan
products without code changes. It covers the full application → disbursement → repayment
lifecycle, with policy-driven underwriting rules that are configured, not coded.

## Quick Reference

**Run locally:** `./init.sh` (backend on :8000, Angular on :4200)
**Database:** SQLite **in-memory** via SQLAlchemy. Data resets on every restart, so seed data loads at startup.
**Presubmit:** `bash scripts/presubmit-check.sh` · **Hook tests:** `node --test .claude/hooks/__tests__/*.test.js`

## Folder Rules (read the one for the folder you are changing)

| Folder | Rules |
|--------|-------|
| `backend/` | [backend/CLAUDE.md](backend/CLAUDE.md): commands, seed and migration immutability |
| `backend/src/` | [backend/src/CLAUDE.md](backend/src/CLAUDE.md): layers, money, clock, PII |
| `backend/src/domain/` | [backend/src/domain/CLAUDE.md](backend/src/domain/CLAUDE.md): pure rules, no I/O |
| `backend/src/service/` | [backend/src/service/CLAUDE.md](backend/src/service/CLAUDE.md): data-driven rules, Decimal-only money |
| `backend/src/repository/` | [backend/src/repository/CLAUDE.md](backend/src/repository/CLAUDE.md): append-only, SQL-side filtering |
| `backend/tests/` | [backend/tests/CLAUDE.md](backend/tests/CLAUDE.md): test layout, AC tagging |
| `frontend/` | [frontend/CLAUDE.md](frontend/CLAUDE.md): commands, strict TS, coverage |
| `frontend/src/` | [frontend/src/CLAUDE.md](frontend/src/CLAUDE.md): Angular layers, money strings, masking |
| `e2e/` | [e2e/CLAUDE.md](e2e/CLAUDE.md): Playwright projects and tags |

Full index of agents, skills, commands, hooks, specs and docs: [AGENTS.md](AGENTS.md).

## Architecture

Strict layered architecture: Types → Domain → Config → Repository → Service → API → UI.
One-way dependencies only (import-linter: `cd backend && uv run lint-imports`). Pure business
rules live in `backend/src/domain/`. See `.claude/architecture.md` for full rules.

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

## Lending Substrate

| Kind | Name | Use for |
|------|------|---------|
| Agent | `underwriting-agent` | scoring, decision matrix, reason codes (AC-03..AC-06) |
| Agent | `repayment-schedule-agent` | EMI, schedule, allocation, DPD buckets (AC-07, AC-09) |
| Agent | `policy-validator-agent` | any policy JSON / validation / policy migration change |
| Agent | `migration-coherence-agent` | alembic + policy migrations, `manifest.sha256` |
| Skill | `loan-policy-evaluator`, `repayment-schedule-builder`, `spec-to-test-generator` | procedures |
| Command | `/new-product`, `/check-emi-invariant`, `/presubmit` | workflows |
| Hook | `interest-precision-check`, `policy-immutability-check` | block floats in money code; block edits to published versions |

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
Changes reach `main` only through a PR merged with a merge commit after CI is green. Never
push to `main`, force-push or rewrite published history.
