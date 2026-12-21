#!/usr/bin/env node
// PreToolUse (Write|Edit): published policy versions and migrations are append-only.
// Blocks changes to an EXISTING backend/seed/policy-v*.json, backend/migrations/versions/*.py
// or backend/migrations/policy/p*.py. Creating a new file is allowed. Exit 2 blocks.

'use strict';

const fs = require('fs');

const PROTECTED = [
  { pattern: /(^|\/)backend\/seed\/policy-v[^/]*\.json$/, what: 'seed policy version' },
  { pattern: /(^|\/)backend\/migrations\/versions\/[^/]+\.py$/, what: 'alembic migration' },
  { pattern: /(^|\/)backend\/migrations\/policy\/p[^/]*\.py$/, what: 'policy migration' },
];

/** Return the protected kind of `filePath` if editing it is forbidden, else null. */
function blockedKind(filePath, exists) {
  const normalized = filePath.replace(/\\/g, '/');
  const match = PROTECTED.find((rule) => rule.pattern.test(normalized));
  if (!match) return null;
  return exists ? match.what : null;
}

function main() {
  let input;
  try {
    input = JSON.parse(fs.readFileSync(0, 'utf8'));
  } catch (_) {
    process.exit(0);
  }
  const toolName = input.tool_name || '';
  if (toolName !== 'Write' && toolName !== 'Edit') process.exit(0);
  const filePath = (input.tool_input || {}).file_path || '';
  if (!filePath) process.exit(0);
  const kind = blockedKind(filePath, fs.existsSync(filePath));
  if (!kind) process.exit(0);
  process.stderr.write(
    `BLOCKED by policy-immutability-check: ${filePath} is a published ${kind} and is append-only.\n` +
      'Fix: never edit a published version. Publish policy changes as version N+1 through the ' +
      'policy editor (POST /api/v1/policies), or add a NEW numbered migration file and append ' +
      'its digest to backend/migrations/manifest.sha256.\n'
  );
  process.exit(2);
}

module.exports = { blockedKind };

if (require.main === module) main();
