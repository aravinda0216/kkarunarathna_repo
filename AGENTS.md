# AGENTS.md

Table of contents for agents and humans. Rules live in the linked files, not here.

## CLAUDE.md files

- [CLAUDE.md](CLAUDE.md)
- [backend/CLAUDE.md](backend/CLAUDE.md)
- [backend/src/CLAUDE.md](backend/src/CLAUDE.md)
- [backend/src/domain/CLAUDE.md](backend/src/domain/CLAUDE.md)
- [backend/src/service/CLAUDE.md](backend/src/service/CLAUDE.md)
- [backend/src/repository/CLAUDE.md](backend/src/repository/CLAUDE.md)
- [backend/tests/CLAUDE.md](backend/tests/CLAUDE.md)
- [frontend/CLAUDE.md](frontend/CLAUDE.md)
- [frontend/src/CLAUDE.md](frontend/src/CLAUDE.md)
- [e2e/CLAUDE.md](e2e/CLAUDE.md)
- [.claude/architecture.md](.claude/architecture.md)

## Agents (project)

- [underwriting-agent](.claude/agents/underwriting-agent.md): Use when changing scoring, hard rules, the decision matrix, reason codes, document verification or the …
- [repayment-schedule-agent](.claude/agents/repayment-schedule-agent.md): Use when changing the EMI formula, schedule generation, repayment allocation, instalment payment status, days …
- [policy-validator-agent](.claude/agents/policy-validator-agent.md): Use to review any change to the policy JSON (backend/seed/policy-v*.json), policy_validation …
- [migration-coherence-agent](.claude/agents/migration-coherence-agent.md): Use before merging any change under backend/migrations/ or to SQLAlchemy models

## Agents (Harness)

- [design-critic](.claude/agents/design-critic.md): GAN counterpart for frontend quality
- [evaluator](.claude/agents/evaluator.md): Skeptical verifier that runs the application and checks sprint contract criteria via API tests, Playwright …
- [generator](.claude/agents/generator.md): Implements code and tests from user stories
- [planner](.claude/agents/planner.md): Expands user prompts into BRD, decomposes into stories with dependency graph, designs system architecture …
- [security-reviewer](.claude/agents/security-reviewer.md): Scans for injection, auth bypass, hardcoded secrets, SSRF, path traversal, and other OWASP top 10 …
- [test-engineer](.claude/agents/test-engineer.md): Generates test plans, test cases mapped to acceptance criteria, Playwright E2E test files, and test data …
- [ui-designer](.claude/agents/ui-designer.md): Creates self-contained React+Tailwind HTML mockups from stories and API contracts during the design phase

## Skills (project)

- [loan-policy-evaluator](.claude/skills/loan-policy-evaluator/SKILL.md): Step-by-step procedure for evaluating an applicant against a TrueLend policy version (income gate, score …
- [repayment-schedule-builder](.claude/skills/repayment-schedule-builder/SKILL.md): EMI and amortisation schedule procedure for TrueLend (Decimal formula, half-up rounding, last-instalment …
- [spec-to-test-generator](.claude/skills/spec-to-test-generator/SKILL.md): Turn a spec's AC-NN / Given-When-Then acceptance criteria into tagged pytest and Playwright tests that follow …

## Skills (Harness)

- [architecture](.claude/skills/architecture/SKILL.md): Layered architecture rules — one-way imports, module boundaries, file organization
- [auto](.claude/skills/auto/SKILL.md): Autonomous build loop with Karpathy ratcheting, GAN evaluator, and session chaining
- [brd](.claude/skills/brd/SKILL.md): Socratic interview to create a Business Requirements Document
- [build](.claude/skills/build/SKILL.md): Full SDLC pipeline
- [code-gen](.claude/skills/code-gen/SKILL.md): Code generation quality principles — TDD, typing, error handling, logging, API integration, LLM integration
- [deploy](.claude/skills/deploy/SKILL.md): Generate Docker Compose stack, Dockerfiles, environment config, and init.sh bootstrap script
- [design](.claude/skills/design/SKILL.md): Generate system architecture, machine-readable schemas, and UI mockups
- [evaluate](.claude/skills/evaluate/SKILL.md): Run the application and verify sprint contract criteria via API tests, Playwright interaction, and schema …
- [evaluation](.claude/skills/evaluation/SKILL.md): Evaluation patterns — sprint contract format, three-layer verification, scoring rubric references
- [fix-issue](.claude/skills/fix-issue/SKILL.md): Standard GitHub issue workflow
- [implement](.claude/skills/implement/SKILL.md): Generate production code and tests for a story group using agent teams for parallel execution
- [improve](.claude/skills/improve/SKILL.md): Enhance existing features through story-driven development with full verification
- [lint-drift](.claude/skills/lint-drift/SKILL.md): Scan codebase for pattern drift and generate targeted cleanup PRs
- [refactor](.claude/skills/refactor/SKILL.md): Refactor existing code for quality, performance, or maintainability
- [review](.claude/skills/review/SKILL.md): Run evaluator and security reviewer concurrently for comprehensive quality gate
- [spec](.claude/skills/spec/SKILL.md): Decompose BRD into epics, stories, dependency graph, and feature list for agent team execution
- [test](.claude/skills/test/SKILL.md): Generate test plan, test cases, test data fixtures, and Playwright E2E tests mapped to acceptance criteria
- [testing](.claude/skills/testing/SKILL.md): Testing patterns — Playwright E2E, test structure, fixture management, mock boundaries

## Commands

- [/check-emi-invariant](.claude/commands/check-emi-invariant.md): Run the EMI, schedule, repayment and no-float architecture tests and report whether the money invariants hold
- [/close-capstone-gaps](.claude/commands/close-capstone-gaps.md): Close every BC-AINE-003 rubric gap (Section 7 + 8.1) through PR-driven changes, then verify with the …
- [/new-product](.claude/commands/new-product.md): Add a new loan product through the policy (data only, no code change), publish it as a new policy version …
- [/presubmit](.claude/commands/presubmit.md): Run the BC-AINE-003 presubmit check and explain how to fix every FAIL and REVIEW line

## Hooks

- [.claude/settings.json](.claude/settings.json): hook registration
- [check-architecture.js](.claude/hooks/check-architecture.js)
- [check-file-length.js](.claude/hooks/check-file-length.js)
- [check-function-length.js](.claude/hooks/check-function-length.js)
- [detect-secrets.js](.claude/hooks/detect-secrets.js)
- [enforce-length-pre.js](.claude/hooks/enforce-length-pre.js)
- [interest-precision-check.js](.claude/hooks/interest-precision-check.js)
- [lint-on-save.js](.claude/hooks/lint-on-save.js)
- [policy-immutability-check.js](.claude/hooks/policy-immutability-check.js)
- [pre-commit-gate.js](.claude/hooks/pre-commit-gate.js)
- [protect-env.js](.claude/hooks/protect-env.js)
- [require-review.js](.claude/hooks/require-review.js)
- [scope-directory.js](.claude/hooks/scope-directory.js)
- [sprint-contract-gate.js](.claude/hooks/sprint-contract-gate.js)
- [task-completed.js](.claude/hooks/task-completed.js)
- [teammate-idle-check.js](.claude/hooks/teammate-idle-check.js)
- [track-writes.js](.claude/hooks/track-writes.js)
- [typecheck.js](.claude/hooks/typecheck.js)
- [.claude/hooks/__tests__/](.claude/hooks/__tests__/): hook tests (`node --test`)

## Plugin and MCP

- [plugin.json](plugin.json): plugin manifest (copy in [.claude-plugin/plugin.json](.claude-plugin/plugin.json))
- [.mcp.json](.mcp.json): Playwright MCP server

## Specs

- [specs/app_spec.md](specs/app_spec.md): root spec (purpose, scope, feature map, NFRs, AC-01..AC-10)
- [specs/product-catalog_spec.md](specs/product-catalog_spec.md): catalogue and policy versioning (AC-01)
- [specs/application-intake_spec.md](specs/application-intake_spec.md): intake, checklist, income gate (AC-02, AC-05)
- [specs/underwriting_spec.md](specs/underwriting_spec.md): scoring, decisions, document verification (AC-03, AC-04, AC-06)
- [specs/disbursement_spec.md](specs/disbursement_spec.md): approval and disbursement (AC-08)
- [specs/repayment_spec.md](specs/repayment_spec.md): schedule, repayments, delinquency (AC-07, AC-09)
- [specs/admin_spec.md](specs/admin_spec.md): filters, override, portfolio, audit log (AC-10)
- [specs/brd/brd.md](specs/brd/brd.md): TrueLend — Business Requirements Document (BRD)
- [specs/design/api-contracts.md](specs/design/api-contracts.md): TrueLend: API Contracts
- [specs/design/component-map.md](specs/design/component-map.md): TrueLend: Component Map
- [specs/design/data-models.md](specs/design/data-models.md): TrueLend: Data Models
- [specs/design/deployment.md](specs/design/deployment.md): TrueLend: Deployment
- [specs/design/folder-structure.md](specs/design/folder-structure.md): TrueLend: Folder Structure
- [specs/design/system-design.md](specs/design/system-design.md): TrueLend: System Design
- [specs/design/amendments/AMD-001-editor-metadata-and-apply-range.md](specs/design/amendments/AMD-001-editor-metadata-and-apply-range.md): AMD-001 — Policy Editor metadata endpoint and non-blocking Apply range checks
- [specs/design/amendments/AMD-002-unpaid-instalment-component-wise.md](specs/design/amendments/AMD-002-unpaid-instalment-component-wise.md): AMD-002 — E7-S2 AC3: "unpaid" is component-wise, matching data-models 3.16
- [specs/design/amendments/AMD-003-instalment-payment-status.md](specs/design/amendments/AMD-003-instalment-payment-status.md): AMD-003 - E7-S4 AC3 / EP-27: derivation of `payment_status` and `overdue` on InstalmentView
- [specs/stories/dependency-graph.md](specs/stories/dependency-graph.md): TrueLend: Story Dependency Graph
- [specs/stories/](specs/stories/): user stories E1-S1 … E11-S4
- [specs/reviews/](specs/reviews/): evaluator and security review output
- [sprint-contracts/](sprint-contracts/): sprint contracts per story group

## Docs

- [README.md](README.md): what TrueLend is, quick start, tests, repository map
- [docs/architecture.md](docs/architecture.md): C4 context, underwriting sequence, layered structure
- [docs/tdd.md](docs/tdd.md): red-green-refactor approach, AC tags, AC-04 worked example
- [docs/post-mortems/PM-001-replace-bypassed-append-only.md](docs/post-mortems/PM-001-replace-bypassed-append-only.md): REPLACE bypassed append-only tables
- [docs/post-mortems/PM-002-dependency-overrides-ignored.md](docs/post-mortems/PM-002-dependency-overrides-ignored.md): dependency overrides ignored on every route
- [docs/fix-loops/FL-001-group-g-reevaluation.md](docs/fix-loops/FL-001-group-g-reevaluation.md): group G re-evaluation fix loop
- [docs/knowledge-deposits.md](docs/knowledge-deposits.md): recurring mistakes and where each was encoded
- [docs/business-case.md](docs/business-case.md): business case
- [docs/capstone-report.html](docs/capstone-report.html): final report of the capstone gap-closure plan (PRs #1-#13)

## State and scripts

- [claude-progress.txt](claude-progress.txt): session recovery and progress
- [.claude/state/learned-rules.md](.claude/state/learned-rules.md): learned rules
- [.claude/state/failures.md](.claude/state/failures.md): failure log
- [.claude/state/iteration-log.md](.claude/state/iteration-log.md): iteration log
- [scripts/presubmit-check.sh](scripts/presubmit-check.sh): rubric presubmit check
- [features.json](features.json): feature tracking
