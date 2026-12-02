import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const client = readFileSync(new URL('../js/api/client.js', import.meta.url), 'utf8');
const tasksPage = readFileSync(new URL('../js/pages/tasks.js', import.meta.url), 'utf8');
const dashboard = readFileSync(new URL('../js/pages/dashboard.js', import.meta.url), 'utf8');

test('My Tasks loads the first cursor page and requests subsequent pages only on demand', () => {
  assert.match(tasksPage, /api\.getTaskPage\(50\)/);
  assert.match(tasksPage, /api\.getTaskPage\(50,nextCursor\)/);
  assert.match(tasksPage, /data-load-more/);
  assert.match(tasksPage, /Load more tasks/);
});

test('My Tasks appends later pages without duplicating already-loaded task IDs', () => {
  assert.match(tasksPage, /new Set\(tasks\.map\(t=>t\.task_id\)\)/);
  assert.match(tasksPage, /filter\(t=>!known\.has\(t\.task_id\)\)/);
});

test('existing full-task consumers retain the complete-list API contract', () => {
  assert.match(client, /getTasks: \(\) => req\('GET', '\/tasks'\)/);
  assert.match(client, /getTaskPage: async/);
  assert.match(dashboard, /api\.getDashboardData\(\)/);
});

test('pagination tells users that active filters cover only the loaded pages', () => {
  assert.match(tasksPage, /Search and filters apply to loaded tasks only/);
  assert.match(tasksPage, /Load more to search the remaining tasks/);
});
