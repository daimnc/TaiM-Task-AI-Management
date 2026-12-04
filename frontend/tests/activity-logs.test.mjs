import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const source = path => readFileSync(new URL(path, import.meta.url), 'utf8');
const page = source('../js/pages/activity.js');
const main = source('../js/main.js');
const api = source('../js/api/client.js');
const login = source('../js/pages/login.js');

test('Activity Logs is registered and restricted to administrator routes', () => {
  assert.match(main, /import activity from '\.\/pages\/activity\.js'/);
  assert.match(main, /\['activity', 'Activity Logs'/);
  assert.match(main, /new Set\(\['admin', 'students', 'analytics', 'activity', 'admin-settings'\]\)/);
});

test('Activity Logs page provides event, account and date filters with pagination', () => {
  for (const text of ['Successful logins', 'Registrations', 'Profile updates', 'Deactivations', 'activity-search', 'activity-from', 'activity-to', 'activity-next', 'activity-previous']) {
    assert.ok(page.includes(text), `missing ${text}`);
  }
  assert.match(page, /getAdminActivityLogs/);
});

test('API uses authenticated endpoints and only sends a session intent', () => {
  assert.match(api, /real\('POST', '\/activity\/session', \{ intent \}\)/);
  assert.match(api, /real\('GET', '\/admin\/activity-logs\?'/);
});

test('login and registration notifications do not block successful Firebase authentication', () => {
  assert.match(login, /recordSessionActivity\(intent\)/);
  assert.match(login, /recordSessionActivity\('login'\)/);
  assert.match(login, /catch \(activityError\)/);
});
