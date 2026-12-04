import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const source = path => readFileSync(new URL(path, import.meta.url), 'utf8');
const page = source('../js/pages/students.js');
const main = source('../js/main.js');
const api = source('../js/api/client.js');

test('student management is registered only in the administrator workspace', () => {
  assert.match(main, /import students from '\.\/pages\/students\.js'/);
  assert.match(main, /\['students', 'Student Management'/);
  assert.match(main, /new Set\(\['admin', 'students', 'analytics', 'activity', 'admin-settings'\]\)/);
});

test('student list supports search, status, registration date and pagination', () => {
  for (const text of ['Search name, email, or student ID', 'Account status', 'Registered', 'Previous', 'Next', 'next_cursor']) {
    assert.ok(page.includes(text), `missing ${text}`);
  }
  assert.match(page, /data\.students/);
});

test('student profile editing sends only the supported full_name field', () => {
  assert.match(page, /updateAdminStudent\(id, \{ full_name: fullName \}\)/);
  assert.match(page, /Edit student profile/);
});

test('deactivation requires confirmation and calls the dedicated API action', () => {
  assert.match(page, /window\.confirm/);
  assert.match(page, /deactivateAdminStudent\(id\)/);
  assert.match(page, /They will lose access to protected student features/);
});

test('API client uses authenticated admin endpoints and URL-encodes student IDs', () => {
  assert.match(api, /real\('GET', '\/admin\/students\?'/);
  assert.match(api, /real\('PATCH', '\/admin\/students\/' \+ encodeURIComponent\(id\)/);
  assert.match(api, /real\('POST', '\/admin\/students\/' \+ encodeURIComponent\(id\) \+ '\/deactivate'/);
});
