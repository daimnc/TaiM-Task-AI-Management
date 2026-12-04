import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const read = file => readFileSync(path.join(root, file), 'utf8');

test('Academic Analytics is registered only in the administrator workspace', () => {
    const main = read('js/main.js');
    assert.match(main, /import analytics from '\.\/pages\/analytics\.js'/);
    assert.match(main, /students, analytics, planner/);
    assert.match(main, /\['analytics', 'Academic Analytics'/);
    assert.match(main, /new Set\(\['admin', 'students', 'analytics', 'activity', 'admin-settings'\]\)/);
});

test('analytics page consumes the protected API and renders all three requested areas', () => {
    const page = read('js/pages/analytics.js');
    assert.match(page, /api\.getAcademicAnalytics\(\)/);
    for (const label of ['Overall Completion Rate', 'Task Completion Activity', 'Current Overdue Backlog',
        'Student Completion Rates', 'Students with Overdue Tasks', 'Productivity Statistics']) {
        assert.ok(page.includes(label), `missing ${label}`);
    }
    assert.match(page, /trend_basis/);
    assert.match(page, /esc\(/);
});

test('API client calls the administrator academic analytics endpoint', () => {
    const client = read('js/api/client.js');
    assert.match(client, /getAcademicAnalytics: \(\) => real\('GET', '\/admin\/analytics'\)/);
});

test('admin dashboard links to Academic Analytics', () => {
    const dashboard = read('js/pages/admin.js');
    assert.match(dashboard, /href="#\/analytics"/);
});
