import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const read = path => readFileSync(new URL('../' + path, import.meta.url), 'utf8');

test('student and administrator share the top-right account dropdown', () => {
  const main = read('js/main.js');
  assert.match(main, /class=\"account-toggle\"/);
  assert.match(main, /id=\"account-menu\"/);
  assert.match(main, /const accountName = isAdmin \? 'Administrator' : \(auth\.user\?\.name \|\| 'Student'\)/);
  assert.match(main, /const settingsPath = isAdmin \? 'admin-settings' : 'settings'/);
  assert.match(main, /id=\"out\"/);
  assert.match(main, /e\.key === 'Escape'.*closeAccountMenu/);
  assert.match(main, /e\.target\.closest\('\.account'\)/);
  assert.doesNotMatch(main, /<button class=\"out\" id=\"out\"/);
  assert.doesNotMatch(main, /\['settings', 'Settings'/);
});

test('admin settings route is restricted to administrators', () => {
  const main = read('js/main.js');
  assert.match(main, /'admin-settings': adminSettings/);
  assert.match(main, /'admin-settings'\]\)/);
});

test('admin settings reuses the shared theme preference and only displays read-only account details', () => {
  const page = read('js/pages/adminSettings.js');
  for (const text of ['Administrator Settings', 'Appearance', 'Account information', 'Administrator', 'System', 'Light', 'Dark']) assert.ok(page.includes(text), text);
  assert.match(page, /getPref/); assert.match(page, /setPref/); assert.match(page, /auth\.user/);
  assert.doesNotMatch(page, /saveSettings|setCustomUserClaims|updatePassword|deleteUser/);
});

test('account menu styling uses theme tokens and supports narrow screens', () => {
  const css = read('css/styles.css');
  assert.match(css, /\.account-toggle/); assert.match(css, /\.account-menu/); assert.match(css, /@media\(max-width:700px\)\{\.account-toggle/);
  assert.match(css, /background:var\(--surface\)/); assert.match(css, /color:var\(--ink\)/);
});
