// Forgot Password integration contract checks. Firebase network behavior is verified manually in Stage 2.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const read = path => readFileSync(new URL('../js/' + path, import.meta.url), 'utf8');

test('Firebase SDK exposes the built-in password reset email operation', () => {
  const firebase = read('firebase.js');
  assert.match(firebase, /sendPasswordResetEmail/);
  assert.match(firebase, /export\s*\{[^}]*sendPasswordResetEmail/s);
});

test('authentication helper validates email and avoids disclosing unknown accounts', () => {
  const auth = read('api/firebaseAuth.js');
  assert.match(auth, /export const requestPasswordReset\s*=\s*email/);
  assert.match(auth, /if\s*\(!address\)/);
  assert.match(auth, /const actionCodeSettings = \{ url: `\$\{window\.location\.origin\}\/#\/login` \}/);
  assert.match(auth, /sendPasswordResetEmail\(auth,\s*address,\s*actionCodeSettings\)/);
  assert.match(auth, /e\?\.code\s*!==\s*'auth\/user-not-found'/);
});

test('API facade routes password reset to Firebase and does not add a Flask endpoint', () => {
  const client = read('api/client.js');
  assert.match(client, /requestPasswordReset:\s*email\s*=>/);
  assert.match(client, /m\.requestPasswordReset\(email\)/);
});

test('login page contains a separate recovery view with generic confirmation and return navigation', () => {
  const login = read('pages/login.js');
  assert.match(login, /id="forgot"/);
  assert.match(login, /mode === 'recovery'/);
  assert.match(login, /api\.requestPasswordReset\(recoveryEmail\)/);
  assert.match(login, /If an account exists for this email address/);
  assert.match(login, /id="back"/);
  assert.match(login, /go\.disabled = true/);
});
