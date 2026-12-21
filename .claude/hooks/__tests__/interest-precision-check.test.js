'use strict';

// Run with: node --test .claude/hooks/__tests__/*.test.js

const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const { findViolations } = require('../interest-precision-check.js');

const HOOK = path.join(__dirname, '..', 'interest-precision-check.js');
const MONEY_FILE = '/repo/backend/src/domain/repayment_rules.py';

function runHook(payload) {
  return spawnSync(process.execPath, [HOOK], { input: JSON.stringify(payload), encoding: 'utf8' });
}

test('allows Decimal arithmetic in a money service file', () => {
  const code = 'rate = annual_rate / Decimal(12) / Decimal("100")\nemi = (1 + r) ** n\n';
  assert.deepEqual(findViolations(MONEY_FILE, code), []);
});

test('ignores float-looking text inside strings and comments', () => {
  const code = '"""EMI rounded to 0.01."""\n_CENT = Decimal("0.01")  # 0.5 rounds up\n';
  assert.deepEqual(findViolations(MONEY_FILE, code), []);
});

test('flags float(), math.pow and float literals', () => {
  const code = 'a = float(amount)\nb = math.pow(1 + r, n)\nc = principal * 0.01\n';
  const rules = findViolations(MONEY_FILE, code).map((v) => v.rule);
  assert.deepEqual(rules, ['float() call', 'math.pow (float power)', 'float literal']);
});

test('allows floats in test files and outside service/types/domain', () => {
  const code = 'x = float(amount) * 0.5\n';
  assert.deepEqual(findViolations('/repo/backend/tests/unit/service/test_emi.py', code), []);
  assert.deepEqual(findViolations('/repo/backend/src/api/routers/loans.py', code), []);
});

test('hook process exits 0 for an allowed Write', () => {
  const result = runHook({
    tool_name: 'Write',
    tool_input: { file_path: MONEY_FILE, content: 'emi = principal * r\n' },
  });
  assert.equal(result.status, 0);
});

test('hook process exits 2 with a message for a blocked Edit', () => {
  const result = runHook({
    tool_name: 'Edit',
    tool_input: { file_path: MONEY_FILE, old_string: 'x', new_string: 'interest = float(opening) * r' },
  });
  assert.equal(result.status, 2);
  assert.match(result.stderr, /BLOCKED by interest-precision-check/);
});
