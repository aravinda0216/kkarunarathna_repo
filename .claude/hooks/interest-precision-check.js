#!/usr/bin/env node
// PreToolUse (Write|Edit): block float arithmetic in TrueLend money code (NFR-01, BR-09).
// Scope: backend/src/{service,types,domain}/**/*.py files that handle money, rate, EMI,
// interest or principal. Test files are allowed. Exit 2 blocks the tool call.

'use strict';

const fs = require('fs');

const SCOPE = /(^|\/)backend\/src\/(service|types|domain)\/.+\.py$/;
const TEST_FILE = /(^|\/)(tests?|__tests__)\/|(^|\/)test_[^/]*\.py$|_test\.py$/;
const MONEY_WORDS = /\b(money|amount|annual_rate|rate|emi|interest|principal|instalment)\b/i;
const MONEY_PATH = /(money|amount|rate|emi|interest|principal|repayment|loan|schedule)/i;

const RULES = [
  { name: 'float() call', pattern: /\bfloat\s*\(/ },
  { name: 'math.pow (float power)', pattern: /\bmath\s*\.\s*pow\s*\(/ },
  { name: 'float literal', pattern: /(^|[^\w."'])\d+\.\d*(?:[eE][-+]?\d+)?(?![\w"'])|(^|[^\w."'])\.\d+\b/ },
];

/** Remove comments and string literals so Decimal("0.01") and docstrings never match. */
function stripStringsAndComments(source) {
  return source
    .replace(/[rbuRBU]{0,2}("""|''')[\s\S]*?\1/g, '""')
    .replace(/[rbuRBU]{0,2}"(?:\\.|[^"\\\n])*"/g, '""')
    .replace(/[rbuRBU]{0,2}'(?:\\.|[^'\\\n])*'/g, "''")
    .replace(/#.*$/gm, '');
}

function isInScope(filePath, fullText) {
  const normalized = filePath.replace(/\\/g, '/');
  if (!SCOPE.test(normalized) || TEST_FILE.test(normalized)) return false;
  return MONEY_PATH.test(normalized) || MONEY_WORDS.test(fullText);
}

/** Return the violations ({rule, line, text}) in `newText`, or [] when allowed. */
function findViolations(filePath, newText, existingText = '') {
  if (!isInScope(filePath, `${existingText}\n${newText}`)) return [];
  const stripped = stripStringsAndComments(newText).split('\n');
  const original = newText.split('\n');
  const found = [];
  stripped.forEach((line, index) => {
    for (const rule of RULES) {
      if (rule.pattern.test(line)) {
        found.push({ rule: rule.name, line: index + 1, text: (original[index] || '').trim() });
      }
    }
  });
  return found;
}

function newTextOf(toolName, toolInput) {
  if (toolName === 'Write') return toolInput.content || '';
  if (toolName === 'Edit') return toolInput.new_string || '';
  return null;
}

function readExisting(filePath) {
  try {
    return fs.readFileSync(filePath, 'utf8');
  } catch (_) {
    return '';
  }
}

function main() {
  let input;
  try {
    input = JSON.parse(fs.readFileSync(0, 'utf8'));
  } catch (_) {
    process.exit(0);
  }
  const toolInput = input.tool_input || {};
  const filePath = toolInput.file_path || '';
  const text = newTextOf(input.tool_name || '', toolInput);
  if (!filePath || text === null) process.exit(0);
  const violations = findViolations(filePath, text, readExisting(filePath));
  if (violations.length === 0) process.exit(0);
  const lines = violations.map((v) => `  - ${v.rule} (new text line ${v.line}): ${v.text}`);
  process.stderr.write(
    `BLOCKED by interest-precision-check: ${filePath} handles money but the change uses floats.\n` +
      `${lines.join('\n')}\n` +
      'Fix: use Decimal("…") values, Decimal arithmetic inside localcontext(), and ' +
      'quantize(Decimal("0.01"), rounding=ROUND_HALF_UP). Use ** on Decimal, not math.pow.\n'
  );
  process.exit(2);
}

module.exports = { findViolations, isInScope, stripStringsAndComments };

if (require.main === module) main();
