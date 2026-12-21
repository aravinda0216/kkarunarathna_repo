'use strict';

// Run with: node --test .claude/hooks/__tests__/*.test.js

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const { blockedKind } = require('../policy-immutability-check.js');

const HOOK = path.join(__dirname, '..', 'policy-immutability-check.js');

function runHook(payload) {
  return spawnSync(process.execPath, [HOOK], { input: JSON.stringify(payload), encoding: 'utf8' });
}

function fakeRepo() {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'truelend-hook-'));
  const seed = path.join(root, 'backend', 'seed');
  fs.mkdirSync(seed, { recursive: true });
  fs.writeFileSync(path.join(seed, 'policy-v1.json'), '{}');
  return root;
}

test('existing protected files are blocked, new ones allowed', () => {
  assert.equal(blockedKind('/r/backend/seed/policy-v1.json', true), 'seed policy version');
  assert.equal(blockedKind('/r/backend/migrations/versions/0001_x.py', true), 'alembic migration');
  assert.equal(blockedKind('/r/backend/migrations/policy/p0001_x.py', true), 'policy migration');
  assert.equal(blockedKind('/r/backend/seed/policy-v2.json', false), null);
});

test('unrelated files are never blocked', () => {
  assert.equal(blockedKind('/r/backend/seed/users.json', true), null);
  assert.equal(blockedKind('/r/backend/migrations/manifest.sha256', true), null);
  assert.equal(blockedKind('/r/backend/migrations/policy/README.md', true), null);
});

test('hook process exits 2 when editing an existing seed policy', () => {
  const file = path.join(fakeRepo(), 'backend', 'seed', 'policy-v1.json');
  const result = runHook({ tool_name: 'Edit', tool_input: { file_path: file } });
  assert.equal(result.status, 2);
  assert.match(result.stderr, /append-only/);
});

test('hook process exits 0 when writing a new policy version', () => {
  const file = path.join(fakeRepo(), 'backend', 'seed', 'policy-v2.json');
  const result = runHook({ tool_name: 'Write', tool_input: { file_path: file, content: '{}' } });
  assert.equal(result.status, 0);
});
