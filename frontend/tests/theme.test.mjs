// Dark mode + Google button tests. Run from the project root:  node --test frontend/tests/theme.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

// Minimal browser stand-ins (theme.js only touches these four things).
const store = {}; let deviceDark = false; const meta = { content: '' }; const root = { dataset: {} };
globalThis.localStorage = { getItem: k => (k in store ? store[k] : null), setItem: (k, v) => { store[k] = String(v) } };
globalThis.matchMedia = () => ({ matches: deviceDark, addEventListener() { } });
globalThis.document = { documentElement: root, querySelector: () => ({ setAttribute: (_, v) => { meta.content = v } }) };
const T = await import('../js/theme.js');
const src = p => readFileSync(new URL('../' + p, import.meta.url), 'utf8');
const reset = () => { for (const k in store) delete store[k]; deviceDark = false; T.setInApp(false) };

test('default preference is "system"; unknown stored values fall back to it', () => {
  reset(); assert.equal(T.getPref(), 'system');
  store.taim_theme = 'neon'; assert.equal(T.getPref(), 'system');
});
test('system follows the device, light/dark override it', () => {
  reset(); deviceDark = true; assert.equal(T.resolve('system'), 'dark'); assert.equal(T.resolve('light'), 'light');
  deviceDark = false; assert.equal(T.resolve('system'), 'light'); assert.equal(T.resolve('dark'), 'dark');
});
test('public pages never get a dark theme, even when the device is dark', () => {
  reset(); deviceDark = true; T.setPref('dark'); T.setInApp(false);
  assert.equal(root.dataset.theme, undefined); assert.equal(meta.content, '#FAF7F2');
});
test('inside the app the theme is applied to <html> and the browser theme-color follows', () => {
  reset(); T.setInApp(true); T.setPref('dark');
  assert.equal(root.dataset.theme, 'dark'); assert.equal(meta.content, '#17141F');
  T.setPref('light'); assert.equal(root.dataset.theme, 'light'); assert.equal(meta.content, '#FAF7F2');
});
test('choice is saved per device and invalid values are ignored', () => {
  reset(); T.setInApp(true); T.setPref('dark'); assert.equal(store.taim_theme, 'dark');
  assert.equal(T.setPref('bogus'), 'dark'); assert.equal(store.taim_theme, 'dark');
});
test('"system" updates when the device setting changes', () => {
  reset(); T.setInApp(true); T.setPref('system'); assert.equal(root.dataset.theme, 'light');
  deviceDark = true; T.apply(); assert.equal(root.dataset.theme, 'dark');
});
test('leaving the app (logout) returns to the light public look', () => {
  reset(); T.setInApp(true); T.setPref('dark'); T.setInApp(false);
  assert.equal(root.dataset.theme, undefined);
});

test('css: the dark block only overrides tokens that exist in :root (no typos, nothing missing)', () => {
  const css = src('css/styles.css');
  const rootBlock = css.slice(css.indexOf(':root{'), css.indexOf('}', css.indexOf(':root{')));
  const dark = css.slice(css.indexOf('html[data-theme="dark"]{'), css.indexOf('}', css.indexOf('html[data-theme="dark"]{')));
  const defined = new Set([...rootBlock.matchAll(/(--[a-z0-9-]+):/g)].map(m => m[1]));
  const overridden = [...dark.matchAll(/(--[a-z0-9-]+):/g)].map(m => m[1]);
  assert.ok(overridden.length > 30);
  for (const v of overridden) assert.ok(defined.has(v), `${v} is overridden for dark but not defined in :root`);
  for (const v of ['--bg', '--surface', '--ink', '--mut', '--line', '--pur', '--danger']) assert.ok(overridden.includes(v), `${v} missing from dark theme`);
});
test('css: components use tokens, not hard-coded white/grey panels', () => {
  const css = src('css/styles.css').replace(/\/\*[\s\S]*?\*\//g, '');
  assert.equal((css.match(/background:#fff[;}]/gi) || []).length, 0);
  assert.equal((css.match(/#FBF9FF/gi) || []).length, 1, 'only the --surface-2 token definition may hold it');
});
test('settings: Appearance picker offers System, Light and Dark as radios', () => {
  const s = src('js/pages/settings.js');
  for (const v of ["'system'", "'light'", "'dark'"]) assert.ok(s.includes(v));
  assert.match(s, /type=\\?"radio\\?"/); assert.match(s, /role=\\?"radiogroup\\?"/); assert.match(s, /setPref/);
});
test('login: the Google button shows the official four-colour G on log in and sign up', () => {
  const s = src('js/pages/login.js');
  for (const c of ['#EA4335', '#4285F4', '#FBBC05', '#34A853']) assert.ok(s.includes(c), c);
  assert.match(s, /id="gg">' \+ GOOGLE_G \+ 'Continue with Google/);
  assert.equal((s.match(/id="gg"/g) || []).length, 1, 'one shared button serves both modes');
});
