# TrueLend: Deployment

Produced by `/design` on 2026-12-12. Source: BRD §8.1, §10, §11.5, NFR-07, NFR-10, NFR-13; `project-manifest.json` (`deployment.method = local`); stories E11-S2, E11-S3, E11-S4.

TrueLend is a capstone demo. The only deployment target the BRD requires is **local, single command** (`./init.sh`). Production deployment, secrets management and multi-region are explicitly out of scope (BRD §5.2). This document defines what exists in v1 and keeps the staging/prod sections as clearly-labelled forward-looking guidance so nobody builds them by accident.

---

## 1. The in-memory SQLite constraint (read first)

| Fact | Consequence |
|---|---|
| The database is `sqlite:///:memory:` held by one `StaticPool` connection inside the backend process | **All data lives and dies with the process.** Restarting the backend (crash, `Ctrl+C`, redeploy, `uvicorn --reload` restart, container restart) wipes every application, loan, audit row and every policy version published at runtime. Seed data (policy v1, 6 users, 20 applications, 7 loans) reloads on start (NFR-10). Accepted for v1 (BRD §11.5). |
| Each process has its own memory | **Exactly one backend process and one uvicorn worker.** Never use `--workers N`, gunicorn with multiple workers, or more than one container replica; each would have a different, diverging database. Horizontal scaling is impossible by design. |
| Tokens are rows in that DB | A restart signs everyone out. The SPA receives 401 and redirects to `/sign-in` (E1-S5 AC4). |
| Schema is built by Alembic on every start | Startup cost is migrations + seed replay (target < 3 s). `/health` is only served after startup completes, then answers within 1 s (NFR-07). |
| No persistence means no backups, no data migrations at deploy time, no DB rollback | Rollback is purely a code rollback (§6). |
| `--reload` restarts the process on file change | Fine for development (data resets on each save). `init.sh` does **not** use `--reload`, so a demo is not wiped by an editor save. |

---

## 2. Environments

| Environment | Status in v1 | How it runs | Data | Who uses it |
|---|---|---|---|---|
| **dev (local)** | **Required, the only real target** | `./init.sh` on a developer laptop: `SEED_DEMO_DATA=true uv run uvicorn src.main:app --host ${BACKEND_HOST:-127.0.0.1} --port 8000` (loopback by default; single worker, no reload) + `npx ng serve --port 4200` with `proxy.conf.json` | Seeded at every backend start | Developers, evaluator agents, reviewers, demo |
| **ci (ephemeral)** | Required | GitHub Actions jobs; the e2e job starts the same two processes inside the job container and tears them down at job end | Seeded per job | Pull-request workflow runs |
| **staging (demo container)** | Optional, provided for convenience | `docker compose up --build` with `docker-compose.yml`: `backend` (python:3.12-slim, one uvicorn worker, port 8000) and `frontend` (nginx serving the production Angular build, reverse-proxying `/api` and `/health` to `backend`, port 8080). No DB service. | Seeded at container start; lost on restart | Reviewers who prefer containers |
| **prod** | **Out of scope (BRD §5.2)** | Not built. §7 lists what would have to change first. | - | - |

### 2.1 Configuration (12-factor, `backend/src/config/settings.py`)

| Variable | Default | dev | ci | staging |
|---|---|---|---|---|
| `APP_ENV` | `dev` | `dev` | `dev` | `dev` (demo container only; startup fails if `APP_ENV` is not `dev` while `SEED_DEMO_DATA` or `AUTH_MODE=demo` is on) |
| `AUTH_MODE` | `demo` | `demo` | `demo` | `demo` (`disabled` removes the passwordless stub sign-in and `GET /auth/users`) |
| `SESSION_TTL_MINUTES` / `SESSION_IDLE_MINUTES` | `480` / `60` | default | default | default |
| `BACKEND_HOST` (`init.sh` only) | `127.0.0.1` | default | n/a | n/a |
| `LOG_LEVEL` | `INFO` | `INFO` (or `DEBUG`) | `INFO` | `INFO` |
| `CORS_ORIGINS` | `http://localhost:4200` | default | `http://localhost:4200` | `http://localhost:8080` |
| `SEED_DEMO_DATA` | `false` | `true` (set by `init.sh`) | `false` for unit/API tests, `true` for integration/e2e | `true` |
| `SEED_DIR` | `backend/seed` | default | default | `/app/seed` |

Frontend: `environment.ts` sets `apiBaseUrl: ''` (same origin). In dev the Angular proxy forwards `/api` and `/health`; in staging nginx does.

`backend/.env.example` documents these variables. It contains no secrets (there are none in v1). `.env` is git-ignored and protected by the `protect-env` hook.

---

## 3. CI/CD pipeline (GitHub Actions, `.github/workflows/ci.yml`)

Merges to `main` happen only through pull requests (no direct commits; capstone rule). Every PR runs the pipeline below; `main` runs it again after merge. The Claude Code Action runs on PRs as a review job.

```mermaid
flowchart LR
  subgraph lint
    BL[backend:lint<br/>ruff check + ruff format --check]
    FL[frontend:lint<br/>eslint]
  end
  subgraph typecheck
    BT[backend:typecheck<br/>mypy --strict src tests]
    FT[frontend:typecheck<br/>tsc --noEmit -p tsconfig.app.json]
  end
  subgraph test
    BU[backend:test<br/>pytest unit+api+acceptance+architecture<br/>coverage xml]
    BI[backend:integration<br/>seed, startup health, PII scan, p95]
    FU[frontend:test<br/>vitest --coverage]
  end
  subgraph quality
    QG[quality-gate<br/>scripts/ci/quality_gate.py]
  end
  subgraph build
    FB[frontend:build<br/>ng build --configuration production]
    DI[docker:build<br/>optional, main only]
  end
  subgraph e2e
    E2E[e2e:playwright<br/>start stack, journeys + story specs, axe]
  end
  subgraph review
    CC[claude-code-review<br/>PR only]
  end
  lint --> typecheck --> test --> quality --> build --> e2e
  review
```

### 3.1 Stages and jobs

| Stage | Job | Runner / setup | Script (summary) | Fails the pipeline when | Story |
|---|---|---|---|---|---|
| lint | `backend:lint` | `ubuntu-latest` + `astral-sh/setup-uv` (Python 3.12) | `cd backend && uv sync --frozen && uv run ruff check . && uv run ruff format --check .` | any lint/format error | E1-S1 |
| lint | `frontend:lint` | `ubuntu-latest` + `actions/setup-node` (Node 22) | `cd frontend && npm ci && npm run lint` | any eslint error (incl. `no-explicit-any`, no float parsing of money) | E1-S1 (job), E1-S5 (config) |
| typecheck | `backend:typecheck` | uv setup | `uv run mypy --strict src tests` | any type error in source or tests | E1-S1 |
| typecheck | `frontend:typecheck` | node setup | `npx tsc --noEmit -p tsconfig.app.json` | any TS error | E1-S1 |
| test | `backend:test` | uv setup | `uv run pytest -q -m "not integration and not performance" --cov=src --cov-report=xml:coverage.xml --junitxml=report.xml` (`SEED_DEMO_DATA=false`) | any failure; includes AC-01..AC-10 tagged tests and `tests/architecture/*` (layering, no float money, append-only, migration manifest, schema parity, no wall clock, rules-engine literals, calculator floats) | all backend stories |
| test | `backend:integration` | uv setup | `uv run pytest -q -m "integration or performance"` (`SEED_DEMO_DATA=true`) | seed outcome/bucket/determinism, startup health < 1 s, PII log scan (SM-08), p95 < 500 ms | E11-S1, E11-S2, E11-S3 |
| test | `frontend:test` | node setup | `npx vitest run --coverage` | any failure | UI stories |
| quality | `quality-gate` | uv setup | `python scripts/ci/quality_gate.py --backend-cov backend/coverage.xml --frontend-cov frontend/coverage/coverage-summary.json` | line coverage < 80% (either side); `mypy` not invoked with `--strict` in `pyproject.toml`/CI; `tsconfig*.json` lacks `"strict": true`; any function > 50 lines or source file > 300 lines | E11-S3 AC6 |
| e2e | `e2e:visual` | uv + node setup, Playwright Chromium | fresh backend (`SEED_DEMO_DATA=true`) -> `npx playwright test --project=visual-360px --project=visual-1280px` | a screen differs from its committed Linux baseline | Phase 4 |
| review | `presubmit` | `ubuntu-latest`, full history | `MAIN_BRANCH=origin/main bash scripts/presubmit-check.sh` | never (non-blocking, `continue-on-error`); prints FAIL/REVIEW lines | Phase 5 |
| review | `claude-review` | `anthropics/claude-code-action@v1`, in its own workflow `.github/workflows/claude-review.yml` (once per PR: when a non-draft PR is opened or a draft is marked ready; later pushes do not re-run it or cancel it) | Claude reviews the diff against the specs, CLAUDE.md rules and NFRs and posts inline + summary comments | the `ANTHROPIC_API_KEY` secret is missing or the action fails | Phase 5 |
| build | `frontend:build` | node setup | `npx ng build --configuration production` | build or budget failure | E1-S5 |
| build | `docker:build` | `ubuntu-latest` (Docker preinstalled) | `docker compose build` | image build failure (runs on `main` and tags only) | E11-S2 |
| e2e | `e2e:playwright` | `mcr.microsoft.com/playwright:v1.x-noble` job container with uv + node installed in setup steps | `./init.sh` (background) -> `scripts/ci/wait_for_health.sh` -> `cd e2e && npx playwright test` -> stop stack | any journey/story spec fails or axe reports serious/critical violations | E11-S4, UI stories |
| review | `claude-code-review` | per Claude Code Action docs | Claude Code Action reviews the PR diff against `CLAUDE.md`, specs and the evaluation rubric | configured with `continue-on-error: true` (advisory) | - |

Rules:

- Triggers: `on: pull_request` and `on: push` to `main`; `docker:build` runs only on `main` and tags. Stage order is expressed with `needs:`; job ids use dashes (`backend-lint`) and the job `name:` keeps the `stage:job` label (`backend:lint`).
- Frontend jobs start with a gate step that checks for `frontend/package.json`; later steps run only when it exists, so the pipeline is green before E1-S5 lands.
- Caches: the uv cache keyed on `backend/uv.lock` (`setup-uv` `enable-cache`); the npm cache keyed on `frontend/package-lock.json` (`setup-node` `cache: npm`); Playwright browsers come with the container image.
- Artifacts (`actions/upload-artifact`, kept 7 days): `coverage.xml`, `report.xml` (JUnit), `frontend/coverage/`, `e2e/playwright-report/` and traces on failure.
- Branch protection on `main`: pull request required with at least one approval, and the CI status checks required to pass before merge.

### 3.2 Continuous delivery

There is no automatic deployment target. "Delivery" = a green `main` pipeline; the demo is run from a fresh clone with `./init.sh` (or `docker compose up --build`). Releases are git tags `v1.0.0`, `v1.0.1`, ... on `main`; the `docker:build` job tags images with the commit SHA and the tag (images are built for verification and are not pushed anywhere in v1).

---

## 4. Infrastructure as code

| Artefact | Purpose | Owner story |
|---|---|---|
| `init.sh` | Local dev/demo orchestration: install deps if missing (`uv sync`, `npm ci`), fail fast with a clear message if port 8000 or 4200 is in use, start backend (single worker, no reload) and frontend, wait for `/health` and `:4200`, `trap` SIGINT/SIGTERM to kill both children so neither port stays bound | E11-S2 |
| `backend/Dockerfile` | `python:3.12-slim`; copy `uv` binary; `uv sync --frozen --no-dev`; `CMD ["uv","run","uvicorn","src.main:app","--host","0.0.0.0","--port","8000"]` (no `--workers`); `HEALTHCHECK curl -f http://localhost:8000/health` | E11-S2 |
| `frontend/Dockerfile` | Multi-stage: `node:22` builds `ng build --configuration production`; `nginx:alpine` serves `dist/` with `nginx.conf` | E11-S2 |
| `frontend/nginx.conf` | SPA fallback (`try_files $uri /index.html`), `location /api/` and `location = /health` proxied to `http://backend:8000` | E11-S2 |
| `docker-compose.yml` | Two services only (`backend`, `frontend`), no DB service, no volumes for data (in-memory), `frontend` depends on `backend` healthy; `deploy.replicas: 1` documented for backend | E11-S2 |
| `.github/workflows/ci.yml` | Pipeline as code (§3) | E1-S1, E11-S3, E11-S4 |
| `backend/migrations/` | Schema as code (Alembic, append-only, hash manifest) | E1-S3 |
| `backend/seed/` | Demo data as code (policy v1, users, scenarios) | E2-S1, E3-S2, E11-S1 |

The `.claude/templates/docker-compose.template.yml` template includes a `db` service; TrueLend **drops it** because SQLite runs in-memory inside the backend process.

No cloud IaC (Terraform/Helm) exists or is needed in v1.

---

## 5. Secrets management

| Secret | Exists in v1? | Where it lives |
|---|---|---|
| Database credentials | No (in-memory SQLite) | - |
| Auth signing keys / passwords | No (stub identity, opaque random tokens generated at runtime) | - |
| External API keys (bureau, rails, OCR) | No (all stubbed) | - |
| `ANTHROPIC_API_KEY` for the Claude Code Action | Yes, CI only | GitHub repository Actions secret (masked in logs), never in the repo; referenced only by the `claude-code-review` job |

Controls: `.env*` git-ignored; `detect-secrets` and `protect-env` hooks; `backend/.env.example` holds only non-secret defaults; logs never contain tokens (the auth dependency logs user id and role, never the bearer value) or PII (NFR-03).

---

## 6. Rollback procedure

Because there is no persistent state, rollback is a code-only operation and is always safe.

**Local / demo:**

1. Stop the stack (`Ctrl+C` on `init.sh`; both processes exit).
2. `git checkout <last-good-tag-or-sha>` (or `git revert <bad-merge-sha>` on a branch -> PR).
3. `./init.sh`. Startup rebuilds the schema and reseeds; the demo is back to a known state in seconds.

**`main` branch (GitHub):**

1. Open a revert PR for the offending merge (`git revert -m 1 <merge-sha>` or the GitHub "Revert" button). Direct pushes to `main` stay forbidden even for rollbacks.
2. The pipeline must pass; merge.
3. Tag the result (`v1.0.n+1`).

**Staging container:** `docker compose down && git checkout <good> && docker compose up --build` (or re-run with an image tagged at the good SHA).

**Migrations:** never edited and never downgraded. Reverting code that added migration `000N` also removes that file from `versions/` and its manifest line in the same revert commit; because the DB is rebuilt from scratch on every start, no `alembic downgrade` is ever run. Policy versions published at runtime are lost on restart by design.

---

## 7. What production would require (not in v1)

Listed so the constraint is explicit; none of this is to be built now.

- Replace in-memory SQLite with a persistent RDBMS (PostgreSQL), keep Alembic as is, add backups and a migration step in the deploy job; then allow multiple workers/replicas.
- Real identity provider (OIDC), TLS termination, secret manager, enforced rate limits (`api-contracts.md` §1.6).
- Real bureau, document storage (encrypted object store) and payment-rail integrations behind the existing `types/ports.py` protocols.
- A scheduler for EOD, policy export/import, maker-checker on publish (BRD Future Considerations).
