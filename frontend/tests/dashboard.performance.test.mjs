import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const read = file => readFileSync(path.join(root, file), 'utf8');

test('dashboard loads tasks and progress through one combined API request', () => {
  const page = read('js/pages/dashboard.js');
  assert.match(page, /api\.getDashboardData\(\)/);
  assert.ok(page.includes('const { tasks, progress: p } = dashboard;'));
  assert.doesNotMatch(page, /api\.getTasks\(\)/);
  assert.doesNotMatch(page, /api\.getProgress\(\)/);
  const client = read('js/api/client.js');
  assert.match(client, /getDashboardData: \(\) => req\('GET', '\/dashboard'\)/);
});
