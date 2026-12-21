# TrueLend

TrueLend is a configurable loan-origination platform for a fictional bank. Business users
launch and change loan products by editing a **versioned, append-only policy document**, with
no code changes. The platform covers the whole lifecycle: apply → score → underwrite → verify
documents → approve → disburse → repay → track delinquency → close. Every automated decision
records its reason codes and the policy version that produced it, and every staff action is
audited.

- Backend: FastAPI (Python 3.12), in-memory SQLite via SQLAlchemy, Alembic migrations
- Frontend: Angular 21 with Angular Material
- E2E: Playwright · CI: GitHub Actions
- Demo only: synthetic data, stubbed bureau, document store, payment rails and sign-in

Specs: [specs/app_spec.md](specs/app_spec.md) · Architecture: [docs/architecture.md](docs/architecture.md)
· Index of everything: [AGENTS.md](AGENTS.md)

## Quick start

Prerequisites: [uv](https://docs.astral.sh/uv/) (Python 3.12), Node.js 22 and npm, and free
ports 8000 and 4200.

```bash
./init.sh
```

One command installs dependencies on first run (`uv sync`, `npm ci`), starts the backend with
the demo seed, starts the Angular dev server, and waits until both are healthy.

| Service | URL |
|---------|-----|
| App (Angular) | http://localhost:4200 |
| API | http://127.0.0.1:8000/api/v1 |
| Health | http://127.0.0.1:8000/health |
| OpenAPI docs | http://127.0.0.1:8000/docs |

Ports can be changed with `BACKEND_PORT` / `FRONTEND_PORT`. The backend binds to loopback
(`BACKEND_HOST=127.0.0.1`) because the demo sign-in has no password. Stop with Ctrl+C.
The database is in memory, so every restart resets to the seed.

### Seeded sign-ins

Open the app and use **Sign in as…** (stub identity, `APP_ENV=dev`, from
[`backend/seed/users.json`](backend/seed/users.json)):

| User | Role | Screens |
|------|------|---------|
| Asha Verma (`u-applicant-1`) | Applicant | Apply, Track, Repay |
| Rohan Mehta (`u-applicant-2`) | Applicant | Apply, Track, Repay |
| Priya Nair (`u-policy-manager`) | Policy Manager | Policy Editor |
| Vikram Rao (`u-underwriter`) | Underwriter | Underwriter Workbench |
| Meera Iyer (`u-operations`) | Operations | Disbursements, Operations |
| Arjun Kapoor (`u-admin`) | Admin | Applications, Portfolio, Audit log |

### Seeded data

- **Policy v1** ([`backend/seed/policy-v1.json`](backend/seed/policy-v1.json)) with three
  products:

  | Product | Min income | Age | Amount (₹) | Tenure | Rate | Approve ≥ / reject < |
  |---------|-----------|-----|------------|--------|------|----------------------|
  | Personal | 25,000 | 21–58 | 50,000 – 15,00,000 | 12–60 m | 13.50 % | 750 / 600 |
  | Vehicle | 20,000 | 21–65 | 1,00,000 – 25,00,000 | 12–84 m | 9.50 % | 720 / 580 |
  | Education | 15,000 | 18–35 | 50,000 – 20,00,000 | 12–120 m | 10.50 % | 700 / 560 |

- **20 sample applications** ([`backend/seed/scenarios.json`](backend/seed/scenarios.json)):
  7 Personal, 7 Vehicle, 6 Education, decided 9 AUTO_APPROVE, 6 MANUAL_REVIEW,
  5 AUTO_REJECT. **7 backdated loans** cover every delinquency bucket: CURRENT, DPD_30, DPD_60,
  DPD_90 and NPA. All identities are synthetic.

## Running the tests

```bash
# Backend: lint, types, unit + API + acceptance + architecture tests
cd backend
uv run ruff check . && uv run ruff format --check .
uv run mypy --strict src tests
uv run pytest -q -m "not integration and not performance"

# Frontend
cd frontend
npm run lint
npx tsc --noEmit -p tsconfig.app.json
npx vitest run

# Project hooks
node --test .claude/hooks/__tests__/*.test.js
```

### End-to-end (Playwright)

Start the stack first (`./init.sh`), then:

```bash
cd e2e
npm ci && npx playwright install chromium
npm test                   # every story spec at 360 px (applicant) and 1280 px (staff)
npm run test:journeys      # cross-role lifecycle journeys; run alone on a fresh backend
npx playwright test tests/stories/E9-S3.spec.ts --workers=1   # one story
npx playwright test --grep @AC-09 --workers=1                 # every UI test for one AC
```

Screen specs share backend state; use `--workers=1` if a run flakes.

### Coverage

```bash
cd backend && uv run pytest -q -m "not integration and not performance" --cov=src --cov-report=xml:coverage.xml
cd frontend && npm run test:coverage
```

CI fails below 80 % on either side (`scripts/ci/quality_gate.py`).

### Presubmit check

```bash
bash scripts/presubmit-check.sh
```

This scores the committed repository against the capstone rubric and lists every FAIL and
REVIEW item. `/presubmit` in Claude Code explains how to fix each one.

## Repository map

| Path | What |
|------|------|
| `backend/src/api` | controllers: FastAPI routers, schemas, auth dependencies, middleware |
| `backend/src/service` | business logic: intake, scoring, rules engine, documents, loans, EMI, repayments, delinquency, admin |
| `backend/src/repository` | persistence: SQLAlchemy models, repositories, stub adapters, policy migration runner |
| `backend/src/config` | settings, JSON logging, PII masking, scoring bands |
| `backend/src/types` | domain types: enums, `Money`, errors, state machine, policy document and validation |
| `backend/seed`, `backend/migrations` | seed data; append-only Alembic and policy migrations |
| `backend/tests` | unit, API, acceptance (`test_acNN_*`), architecture, security, performance |
| `frontend/src/app` | Angular `core` (models, API, state), `features`, `layout`, `shared` |
| `e2e/` | Playwright story specs, journeys and fixtures |
| `specs/` | BRD, root and feature specs, stories, design, amendments, reviews |
| `sprint-contracts/` | per-group sprint contracts |
| `docs/` | architecture, TDD, post-mortems, fix loops, knowledge deposits, business case, capstone report |
| `.claude/` | agents, skills, commands, hooks, settings and state for Claude Code |
| `scripts/` | presubmit check and CI helpers |

Rules for each folder are in its `CLAUDE.md`; [CLAUDE.md](CLAUDE.md) links them all.
