---
description: Close every BC-AINE-003 rubric gap (Section 7 + 8.1) through PR-driven changes, then verify with the presubmit check
---

# Close TrueLend capstone gaps (target: rubric ≥ 90)

You are working in the TrueLend repo (BC-AINE-003). The application is functionally complete on
`feat/truelend-v1`: about 41k LOC, 1,564 tests and 240/240 features passing. What is missing is
the AI-native substrate, a set of named documents, and a PR-driven history on `main`. Close every
gap below.

## Ground rules (do not break these)

1. **PR-only.** Never commit or push to `main` directly. Never force-push, rebase or rewrite
   published history. Every change goes on a branch, then `gh pr create`, then CI green, then
   `gh pr merge --merge --delete-branch`. `--merge` creates a merge commit, which is what keeps
   the `--no-ff` PR history.
2. **Spec is truth.** If a spec and the code disagree, update the spec deliberately first, then
   regenerate the code.
3. **Honest evidence only.** Post-mortems, fix loops, knowledge deposits and TDD examples must
   cite real commits, real files and real entries from `.claude/state/failures.md`,
   `.claude/state/learned-rules.md`, `.claude/state/iteration-log.md`, `specs/reviews/` and
   `git log`. Never invent incidents, numbers or commit hashes.
4. **Synthetic data only.** No real PAN, Aadhaar or customer data, including in snapshots and
   fixtures.
5. **Keep the build green.** Run backend `uv run ruff check . && uv run mypy --strict src tests &&
   uv run pytest -q`, frontend `npm run lint && npx vitest run`, and e2e where relevant before
   every PR. Respect the existing hooks (file and function length, architecture, secrets).
6. **Red-green-refactor for new code.** For each new behaviour, commit the failing test first
   (`test: … (red)`), then the implementation (`feat: … (green)`), then any cleanup
   (`refactor: …`).
7. **Track progress** in `claude-progress.txt` under a `## Capstone gap closure` heading, ticking
   phases as each PR merges. If you are resumed, read it first and continue where it stopped.
8. Before starting, check `gh auth status`. If gh is not authenticated, stop and ask me.

Stack facts: the backend is Python 3.12 + FastAPI with uv, pytest and alembic. Its layers are
`backend/src/{types,config,repository,service,api}`, enforced by
`backend/tests/architecture/test_layering.py`. The frontend is React + Vite + Vitest in
`frontend/`. E2E is Playwright in `e2e/`. CI is `.github/workflows/ci.yml`. The seed policy is
`backend/seed/policy-v1.json`.

---

## Phase 0: Land the existing work on main as at least 3 PR merges

`main` currently has only PR #1. `origin/feat/truelend-v1` is 55 commits ahead.

1. `git fetch origin`. Confirm that `d1ee380` ("group H passes evaluation") and `5adea49`
   ("group I passes evaluation") are ancestors of `origin/feat/truelend-v1`
   (`git merge-base --is-ancestor`).
2. `git push origin d1ee380:refs/heads/pr/group-h`, then open a PR to `main` titled
   "Sprint group H: …". Summarise the commits and link the sprint contract and evaluator report.
   Wait for `gh pr checks --watch`, then `gh pr merge --merge --delete-branch`.
3. Repeat with `5adea49` as `pr/group-i`.
4. Open a PR from `feat/truelend-v1` itself (group J + security review) and merge it the same way.
5. If CI fails at a split point, move that split point to the nearest later green commit whose
   message says "passes evaluation". Do not push fixes onto old commits.
6. Verify the result: `git log main --first-parent --merges --oneline` shows at least 4 merges.

All later phases branch from the updated `main`.

---

## Phase 1: Project-specific Claude substrate (branch `feat/lending-substrate`)

The current agents, skills and hooks are all Harness defaults, and there is no
`.claude/commands/`. Add lending-specific ones. Read the existing Harness files first and match
their frontmatter format and style.

### 1a. Agents in `.claude/agents/` (at least 4; names must not clash with Harness agents)

- `underwriting-agent.md`: owns AC-03/AC-04/AC-05/AC-06. It knows the decision matrix, reason
  codes and the policy-version pin, and checks every decision path has a reason code from the
  active policy.
- `repayment-schedule-agent.md`: owns AC-07/AC-09. It covers the EMI formula, last-instalment
  rounding, interest-first allocation, the PAID/PARTIALLY_PAID/UNPAID rules from
  `specs/design/amendments/AMD-003-*` and the DPD buckets. It must use `Decimal` only.
- `policy-validator-agent.md`: reviews any change to policy JSON, `policy_validation`,
  `policy_migration_runner` or `migrations/policy/`. It enforces append-only behaviour,
  threshold ordering and that no existing version is mutated.
- `migration-coherence-agent.md`: checks that alembic migrations and policy migrations are
  append-only and that `migrations/manifest.sha256` is consistent.

Give each agent: a description saying when to use it, a tool list, the files it owns, its
invariants, and a "done" checklist. Reference them from `CLAUDE.md` and `AGENTS.md`.

### 1b. Skills in `.claude/skills/<name>/SKILL.md` (at least 3)

- `loan-policy-evaluator`: how to evaluate an applicant against a policy version, step by step.
  It names the reason codes and points to the real modules.
- `repayment-schedule-builder`: the EMI build procedure, the rounding rule and the invariant
  checks (Σ principal = P; Σ principal + Σ interest = total payable), with a worked example
  taken from a real test.
- `spec-to-test-generator`: turns a spec's AC-NN / Given-When-Then entries into tagged pytest
  and Playwright tests that follow the repo's naming and marker conventions.

### 1c. Commands in `.claude/commands/` (at least 3)

- `new-product.md`: adds a loan product through the policy file and editor flow only (no code
  change), then runs AC-01/AC-02 tests.
- `check-emi-invariant.md`: runs the EMI and schedule tests plus the no-float architecture tests
  and reports the results.
- `presubmit.md`: runs `bash scripts/presubmit-check.sh` and summarises any FAIL or REVIEW lines
  with a fix for each.
- (Optional) `close-capstone-gaps.md`: this prompt itself.

### 1d. Hooks in `.claude/hooks/` (at least 2), written in Node to match the existing hooks

- `interest-precision-check.js`: a PreToolUse hook on Write/Edit for `backend/src/**/*.py`. It
  blocks (exit 2 with a clear message) any `float(`, float literal arithmetic or `math.pow` in
  files under service, types or domain that handle money, rate, EMI, interest or principal.
  It allows test files.
- `policy-immutability-check.js`: a PreToolUse hook that blocks edits to an existing
  `backend/seed/policy-v*.json`, an existing `backend/migrations/versions/*.py` or an existing
  `backend/migrations/policy/p*.py`. New files are allowed.
- Register both in `.claude/settings.json` next to the Harness hooks. Add a small test for each
  hook (e.g. `.claude/hooks/__tests__/` run by node, or a pytest that spawns node) showing one
  allowed case and one blocked case.

### 1e. Playwright MCP: `.mcp.json` at the repo root

```json
{ "mcpServers": { "playwright": { "command": "npx", "args": ["@playwright/mcp@latest"] } } }
```

Update `.claude/agents/evaluator.md` so it uses the `mcp__playwright__*` tools for UI validation
and saves screenshots and notes under `specs/reviews/`. Add the needed permission entries to
`.claude/settings.json`.

### 1f. `plugin.json` at the repo root

Look at the Harness plugin's own `plugin.json` (find it in the installed plugin cache or the
Harness repo) and mirror its schema. The manifest packages this repo's lending substrate: name
`truelend-lending-substrate`, a version, a description and an author, and it points at the
project agents, skills, commands, hooks and `.mcp.json`. If the schema expects
`.claude-plugin/plugin.json`, put a copy there as well, but the root `plugin.json` is required.

### 1g. Layered CLAUDE.md and AGENTS.md

- Add `CLAUDE.md` to `backend/`, `backend/src/`, `backend/src/service/`,
  `backend/src/repository/`, `backend/src/domain/` (created in Phase 4; add this file in
  Phase 4), `backend/tests/`, `frontend/`, `frontend/src/` and `e2e/`. Each one has short,
  specific rules for that folder: its layer, what it may import, money rules, test naming and
  AC tagging. Do not repeat the root file.
- Trim the root `CLAUDE.md` to project-wide rules plus links to the child files.
- Create `AGENTS.md` at the root as a **table of contents only**: links to every CLAUDE.md,
  agent, skill, command, hook, spec and doc, one line each, with no rules in it.

Commit `scripts/presubmit-check.sh` (the provided file) in this PR too. PR, CI green, merge.

---

## Phase 2: Named specs (branch `docs/feature-specs`)

The reviewer looks for these file names. Build them from `specs/brd/brd.md`, `specs/stories/*`
and `docs/business-case.md`. Link to the stories; do not contradict them.

- `specs/app_spec.md`: the root spec covering purpose, users, scope, out-of-scope, a feature map
  linking each feature spec, NFR-01 to NFR-08, and an **`## Acceptance Criteria`** section that
  lists AC-01 to AC-10, each pointing to its feature spec and its test file.
- Feature specs, each with an **`## Acceptance Criteria`** section using AC-NN IDs plus
  Given / When / Then wording, the business rules it relies on, the stories it covers
  (E*-S* links) and the tests that verify it:
  - `specs/product-catalog_spec.md`: AC-01 (plus policy-editor versioning)
  - `specs/application-intake_spec.md`: AC-02, AC-05
  - `specs/underwriting_spec.md`: AC-03, AC-04, AC-06
  - `specs/disbursement_spec.md`: AC-08
  - `specs/repayment_spec.md`: AC-07, AC-09 (include the instalment-status and allocation rules
    from AMD-002/AMD-003)
  - `specs/admin_spec.md`: AC-10, the portfolio dashboard and the audited override
- Regenerate `specs/features.json` from the specs if any Harness tooling reads it (grep
  `.claude/` first). If nothing reads it, leave it alone.

PR, merge.

---

## Phase 3: Named docs (branch `docs/architecture-tdd-evidence`)

- `docs/architecture.md`: based on `specs/design/system-design.md`. It must contain:
  - a Mermaid **C4 context** diagram
  - a Mermaid **sequence diagram for the underwriting flow** (apply → score → decide → verify
    docs → approve → schedule)
  - an explicit layered-structure section mapping **controllers = `src/api/routers`, services =
    `src/service`, repositories = `src/repository`, domain = `src/domain` (+ `src/types`)**,
    with the allowed import directions, and naming the tests and import-linter contracts that
    enforce them
- `docs/tdd.md`: the red-green-refactor approach used here, how AC tags work, and **one worked
  example: the AC-04 reason-code matrix**. Show the real failing test, the implementation and
  the refactor, citing real commit hashes from `git log --follow` on the relevant test and
  source files.
- `docs/post-mortems/PM-001-<slug>.md` (at least one; two is better): built from a real entry
  in `.claude/state/failures.md` or `iteration-log.md`. Include symptom, timeline,
  **environment-first diagnosis** (what was checked in the environment before the code: env
  vars, `APP_ENV`, ports, DB state, the clock, dependency versions), root cause, fix commit,
  and the prevention added (rule, hook or test).
- `docs/fix-loops/FL-001-<slug>.md`: one real autonomous loop (failure detected → reproduced →
  fixed → validated → PR), e.g. around `93d9b76` (EOD outstanding interest) or a rounding or
  coverage fix. Use real evidence only.
- `docs/knowledge-deposits.md`: recurring mistakes from `.claude/state/learned-rules.md` and
  where each was encoded back (hook, rule, skill or test). Include the new
  `interest-precision-check` and `policy-immutability-check` hooks.
- `README.md` at the root: what TrueLend is, a **`## Quick start`** section (single command
  `./init.sh`, ports, the seeded logins from `backend/seed/users.json`, the 3 seeded products and
  sample applications), how to run the tests, e2e, coverage and the presubmit check, and the
  repository map.

PR, merge.

---

## Phase 4: Code and test gaps (branch `feat/domain-layer-and-gates`), red-green-refactor

1. **`backend/src/domain/` with at least 4 rule/validator modules.** Move the pure business-rule
   logic there, out of `src/service/rules_engine.py`, `src/types/policy_validation.py` and the
   schedule/bucket calculators, keeping behaviour identical. Use these file names exactly (the
   presubmit check matches on them):
   - `eligibility_rules.py` (age, income, amount, tenure limits; PolicyViolation)
   - `underwriting_rules.py` (score bands → AUTO_APPROVE / AUTO_REJECT / MANUAL_REVIEW +
     reason codes)
   - `policy_validator.py` (threshold ordering, required fields, version immutability rules)
   - `repayment_rules.py` (EMI, last-instalment rounding, interest-first allocation, instalment
     status)
   - `delinquency_rules.py` (DPD → CURRENT / DPD-30 / DPD-60 / DPD-90 / NPA)

   The domain layer is pure: it may import only `src.types` and the standard library (no
   FastAPI, SQLAlchemy or config). Services call the domain. Update `test_layering.py` with
   `domain` between `types` and `config`, and add `backend/src/domain/CLAUDE.md`. Keep existing
   import paths working only if needed for a short transition, then remove them. Run the whole
   suite; all tests must stay green, with no lost coverage.
2. **import-linter.** Add `import-linter` to the backend dev dependencies and a
   `[tool.importlinter]` section to `backend/pyproject.toml`. Include a `layers` contract
   (`src.api` > `src.service` > `src.repository` > `src.config` > `src.domain` > `src.types`,
   adjusted to the real allowed direction) and a `forbidden` contract stopping `src.domain`
   from importing fastapi or sqlalchemy. Add `uv run lint-imports` to the `backend-lint` CI job.
3. **AC tagging.** Every acceptance test must contain its AC ID literally. Add `AC-01` to
   `backend/tests/acceptance/test_ac01_catalogue.py` (docstring and a
   `@pytest.mark.ac("AC-01")` marker; register the `ac` marker in pytest config). Apply the
   same marker to all of `test_ac01`…`test_ac10`, and tag the matching Playwright specs (e.g.
   `test('AC-04 … @AC-04', …)`).
4. **Playwright visual snapshots.** Add `e2e/tests/visual/visual.spec.ts` with
   `toHaveScreenshot()` for at least the catalogue, apply form, underwriter workbench and
   repayment screen, at 360px and 1280px, using seeded synthetic data and masking any
   dynamic dates or IDs. Generate the baselines and **commit the
   `e2e/tests/visual/visual.spec.ts-snapshots/` folder**. Make sure the platform suffix matches
   CI (Linux), or generate the baselines inside the Playwright Docker image.
5. **Committed coverage files.** Configure the reporters (pytest `--cov-report=xml`, vitest
   `coverage.reporter` including `lcov`), generate them, and commit `backend/coverage.xml` and
   `frontend/coverage/lcov.info`. Add `.gitignore` exceptions for just those two files.
6. **Claude Agent SDK script.** Add `scripts/ac_traceability_audit.py` using
   `claude_agent_sdk` (`query()` with `ClaudeAgentOptions`, read-only tools). It reads every
   `specs/*_spec.md`, extracts the AC-NN IDs, asks Claude to find the tests tagged with each ID
   and judge whether each test really checks the criterion, and writes
   `specs/reviews/ac-traceability.md`. Add a `scripts/README.md` and declare
   `claude-agent-sdk` as a dependency (e.g. `scripts/requirements.txt` or a dependency group).
   Run it once and commit the report.

PR, merge.

---

## Phase 5: Claude in CI (branch `ci/claude-code-action`)

- Add a `claude-review` job to `.github/workflows/ci.yml`, running on `pull_request`, with
  `uses: anthropics/claude-code-action@v1`. Give it `permissions: { contents: read,
  pull-requests: write, id-token: write }`, the API key from the `ANTHROPIC_API_KEY` secret, and
  a prompt telling it to review the PR against `specs/app_spec.md`, the feature specs, CLAUDE.md
  rules and the NFRs (Decimal money, append-only, PII never logged) and post findings. Check the
  action's current README for the exact input names.
- Add a `presubmit` job running `bash scripts/presubmit-check.sh` (non-blocking at first is fine).
- Tell me if the `ANTHROPIC_API_KEY` repo secret is missing; I will add it.

PR, wait for the Claude review comment to appear on the PR, merge.

---

## Phase 6: Prove it with a harness sprint, then verify

1. Run at least one more harness sprint cycle (generator → evaluator → PR) on Phase 4's work
   or another small item. Commit its contract under `sprint-contracts/` and the evaluator
   output under `specs/reviews/`, with the evaluator using Playwright MCP.
2. On an up-to-date `main`: `bash scripts/presubmit-check.sh`. Expected result: **0 FAIL**.
   For each REVIEW line, check it by hand and note the outcome in `claude-progress.txt`.
3. Final report to me:
   - a table of every Section 7 item with its file path or evidence and status
   - the list of merged PRs (`git log main --first-parent --merges --oneline`)
   - anything you could not complete and why

Do not claim a phase is done until its PR is merged and CI on `main` is green.
