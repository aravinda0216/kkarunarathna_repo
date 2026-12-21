#!/usr/bin/env bash
# TrueLend pre-submission check against BC-AINE-003, Section 7 (+ 8.1 mandatory items).
# Usage (from repo root):  bash scripts/presubmit-check.sh
# Optional: MAIN_BRANCH=master bash scripts/presubmit-check.sh
# Checks COMMITTED files (git ls-files) because the reviewer scores the pushed repo.
set -u
PASS=0; FAIL=0; MANUAL=0
ok(){ echo "  [PASS]   $1"; PASS=$((PASS+1)); }
no(){ echo "  [FAIL]   $1"; FAIL=$((FAIL+1)); }
mn(){ echo "  [REVIEW] $1"; MANUAL=$((MANUAL+1)); }
need(){ # label count min
  if [ "$2" -ge "$3" ]; then ok "$1 ($2, need >= $3)"; else no "$1 ($2, need >= $3)"; fi; }
has(){ # label grep-pattern-on-tracked-paths
  if FILES | grep -Eq "$2"; then ok "$1"; else no "$1"; fi; }

git rev-parse --is-inside-work-tree >/dev/null 2>&1 || { echo "Run inside the git repo."; exit 2; }
FILES(){ git ls-files | grep -Ev '(^|/)(node_modules|target|build|dist|\.venv)/'; }
CODE(){ FILES | grep -E '\.(java|kt|cs|py|ts|tsx|js|jsx|vue)$'; }
TESTS(){ CODE | grep -Ei '(^|/)(tests?|__tests__|e2e)/|[._-](test|spec)\.|Tests?\.(java|kt|cs)$|^test_|/test_'; }
grepf(){ # pattern files... -> list matching files (quiet on errors)
  local p="$1"; shift; [ $# -eq 0 ] && return 0; grep -lEI "$p" "$@" 2>/dev/null; }
BR="${MAIN_BRANCH:-main}"

echo "== 7.1 Claude Code Specs (40 marks) =="
has "specs/app_spec.md exists" '^specs/app_spec\.md$'
for f in product-catalog application-intake underwriting repayment disbursement; do
  has "specs/${f}_spec.md exists" "^specs/${f}_spec\.md$"
done
n=0; for f in $(FILES | grep -E '^specs/.*_spec\.md$'); do grep -qiE '^#+ .*acceptance criteria' "$f" && n=$((n+1)); done
need "Specs with an 'Acceptance Criteria' heading" "$n" 6
has "Root CLAUDE.md" '^CLAUDE\.md$'
need "CLAUDE.md files (root + module + folder)" "$(FILES | grep -cE '(^|/)CLAUDE\.md$')" 3
has "AGENTS.md exists" '^AGENTS\.md$'
[ -f AGENTS.md ] && mn "AGENTS.md is a table of contents only ($(wc -l < AGENTS.md) lines) - eyeball it"
need ".claude/skills/*/SKILL.md (yours must be >= 2)" "$(FILES | grep -cE '^\.claude/skills/[^/]+/SKILL\.md$')" 2
need ".claude/commands/*.md (yours must be >= 2)" "$(FILES | grep -cE '^\.claude/commands/.+\.md$')" 2
need ".claude/hooks/* scripts (yours must be >= 1)" "$(FILES | grep -cE '^\.claude/hooks/.+')" 1
if FILES | grep -qE '^\.claude/settings(\.local)?\.json$' && grep -q '"hooks"' .claude/settings*.json 2>/dev/null; then
  ok "Hooks wired in .claude/settings.json"; else no "Hooks wired in .claude/settings.json"; fi
BASE='^(planner|generator|evaluator|security-reviewer|test-engineer|design-critic|ui-designer|implementer|reviewer|tester)$'
proj=$(FILES | grep -E '^\.claude/agents/.+\.md$' | xargs -r -n1 basename | sed 's/\.md$//' | grep -Ev "$BASE")
need "Project-specific agents (non-Harness names)" "$(printf '%s\n' "$proj" | grep -c .)" 2
[ -n "$proj" ] && echo "           -> $(echo $proj)"
sdk=$(grepf 'claude_agent_sdk|claude-agent-sdk|ClaudeSDKClient|ClaudeAgentOptions' $(FILES | grep -E '^scripts/'))
[ -n "$sdk" ] && ok "Claude Agent SDK used in scripts/ ($(echo $sdk))" || no "Claude Agent SDK used in scripts/"
if FILES | grep -qE '^plugin\.json$'; then ok "plugin.json at repo root"
elif FILES | grep -qE '^\.claude-plugin/plugin\.json$'; then mn "plugin.json is in .claude-plugin/ - brief asks for repo root; consider a root copy"
else no "Own plugin.json"; fi
has "Debugging log / post-mortem in docs/" '^docs/.*(post-?mortem|debug|fix-loop|incident)'
if FILES | grep -qE '^\.mcp\.json$' && grep -qi playwright .mcp.json; then ok ".mcp.json with Playwright MCP"; else no ".mcp.json with Playwright MCP"; fi
ev=$(grepf 'playwright' $(FILES | grep -E '^\.claude/agents/(evaluator|reviewer)\.md$'))
[ -n "$ev" ] && ok "Evaluator agent references Playwright MCP" || mn "Confirm evaluator actually uses Playwright MCP (evidence in specs/reviews/)"

echo "== 7.2 Business Understanding (20 marks) =="
if FILES | grep -qE '^docs/business-case\.md$'; then
  for s in 'problem' 'user' 'success metric' 'rule' 'value proposition'; do
    grep -qi "$s" docs/business-case.md && ok "business-case.md covers '$s'" || no "business-case.md covers '$s'"
  done
else no "docs/business-case.md exists"; fi
need "Rule/policy/validator files under */domain/" "$(CODE | grep -Ei '/domain/' | grep -ciE 'rule|polic|validat|eligib|underwrit')" 4
fe=$(FILES | grep -E '\.(css|scss|tsx|jsx|vue|html)$' | grep -v -i test)
resp=$(grepf '@media|useMediaQuery|BreakpointObserver|(^|[ "])(sm|md|lg|xl):[a-z]|grid-template|flex-wrap' $fe)
[ -n "$resp" ] && ok "Responsive layout evidence in frontend" || no "Responsive layout evidence in frontend"
n=0; for f in $(FILES | grep -E '^specs/.*\.md$'); do grep -qE 'AC-[0-9]{2}|Given .*|^\s*-?\s*\**Given' "$f" && n=$((n+1)); done
need "Specs with testable AC (AC-NN or Given-When-Then)" "$n" 4

echo "== 7.3 Architectural Discipline (8 marks) =="
need "Architecture test files" "$(TESTS | grep -ciE 'architect|archunit|layer')" 3
lay=$(grepf 'archunit|dependency-cruiser|importlinter|import-linter|NetArchTest|ArchUnitNET' $(FILES | grep -E '(pom\.xml|build\.gradle(\.kts)?|package\.json|pyproject\.toml|setup\.cfg|\.importlinter|\.dependency-cruiser\.(c?js|json)|\.csproj)$'))
[ -n "$lay" ] && ok "Layering tool configured ($(echo $lay))" || no "ArchUnit / dependency-cruiser / import-linter configured"
has "docs/tdd.md exists" '^docs/tdd\.md$'
need "Test files added across git history" "$(git log --all --diff-filter=A --name-only --format= | grep -Ei '(^|/)(tests?|__tests__|e2e)/|[._-](test|spec)\.|Tests?\.(java|kt|cs)$|/test_' | sort -u | grep -c .)" 10
mn "Red-green-refactor visible in history (failing-test commit before implementation commit)"

echo "== 7.4 Technical Implementation (26 marks) =="
if FILES | grep -qE '^docs/architecture\.md$'; then
  grep -qiE '```mermaid|\.(png|svg|jpg)\)' docs/architecture.md && ok "architecture.md has a diagram" || no "architecture.md has a diagram"
  m=0; for l in controller service repositor domain; do grep -qi "$l" docs/architecture.md && m=$((m+1)); done
  need "architecture.md names layers (controller/service/repository/domain)" "$m" 4
else no "docs/architecture.md exists"; fi
loc=$(CODE | xargs -r cat 2>/dev/null | grep -cv '^\s*$')
need "Non-blank lines of code (src + tests)" "$loc" 3000
has "Playwright snapshot directory committed" '(snapshots|-snapshots|__snapshots__)/'
miss=""; for i in 01 02 03 04 05 06 07 08 09 10; do
  [ -z "$(grepf "AC-$i\b" $(TESTS))" ] && miss="$miss AC-$i"; done
[ -z "$miss" ] && ok "Every AC-01..AC-10 has a tagged test" || no "ACs without a tagged test:$miss"
ut=$(TESTS | xargs -r grep -hEc '@Test|@ParameterizedTest|\[Fact\]|\[Test\]|^\s*(async\s+)?def test_|^\s*(it|test)\(' 2>/dev/null | awk '{s+=$1} END{print s+0}')
need "Unit test cases" "$ut" 20
has "Coverage artefact committed" '(coverage\.xml|lcov\.info|jacoco\.xml|coverage-final\.json|cobertura.*\.xml|coverage-summary\.json)$'
cov=$(grepf 'jacoco|pytest-cov|"coverage"|coverage\b|@vitest/coverage|\bc8\b|\bnyc\b|coverlet' $(FILES | grep -E '(pom\.xml|build\.gradle(\.kts)?|package\.json|pyproject\.toml|requirements.*\.txt|\.csproj)$'))
[ -n "$cov" ] && ok "Coverage tool declared in dependencies" || no "Coverage tool declared in dependencies"

echo "== 7.5 CI/CD (6 marks) =="
ci=$(FILES | grep -E '^\.gitlab-ci\.yml$|^\.github/workflows/.+\.ya?ml$')
[ -n "$ci" ] && ok "CI pipeline file ($(echo $ci))" || no "CI pipeline file"
# The action itself, not any mention of "claude" (e.g. the claude-agent-sdk pin in a step).
[ -n "$(grepf 'uses:[[:space:]]*anthropics/claude-code-action@' $ci)" ] \
  && ok "Claude Code wired into CI (anthropics/claude-code-action)" \
  || no "Claude Code wired into CI (anthropics/claude-code-action)"
if git rev-parse --verify -q "$BR" >/dev/null; then
  need "--no-ff merges on $BR" "$(git log "$BR" --first-parent --merges --oneline | grep -c .)" 3
  d=$(git log "$BR" --first-parent --no-merges --oneline | grep -c .)
  [ "$d" -le 1 ] && ok "Direct commits on $BR: $d (initial commit only)" || no "Direct commits on $BR: $d (should be 0 besides the initial commit)"
else mn "Branch '$BR' not found - set MAIN_BRANCH"; fi

echo "== 8.1 Mandatory extras =="
has "README.md" '^README\.md$'
[ -f README.md ] && { grep -qiE 'quick ?start|getting started' README.md && ok "README has a quick-start" || no "README has a quick-start"; }
has "sprint-contracts/ committed" '^sprint-contracts/'
has "specs/reviews/ (evaluator output) committed" '^specs/reviews/'
[ -n "$(grepf 'seed' $(CODE; FILES | grep -E '\.(sql|json|ya?ml)$'))" ] && ok "Seed data present" || no "Seed data (3 products + sample applications)"
has "Versioned policy file" '(polic(y|ies)).*(v[0-9]|version).*\.(json|ya?ml)$|polic(y|ies)/.+\.(json|ya?ml)$'
FILES | grep -qE '(^|/)\.claude/state/.+\.log$' && no "Runtime logs .claude/state/*.log still tracked" || ok "No runtime .claude/state logs tracked"
FILES | grep -qiE '(^|/)\.env$|credentials\.json$|settings\.local\.json$' && no "Secret/local files tracked (.env, credentials, settings.local.json)" || ok "No secret/local files tracked"

echo
echo "Result: $PASS pass, $FAIL fail, $MANUAL to review by hand"
[ "$FAIL" -eq 0 ]
