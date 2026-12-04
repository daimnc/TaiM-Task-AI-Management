import { api, auth } from '../api/client.js';
import { $ } from '../ui.js';
import { CONFIG } from '../config.js';
const GOOGLE_G = '<svg class="g-logo" width="20" height="20" viewBox="0 0 48 48" aria-hidden="true" focusable="false"><path fill="#EA4335" d="M24 9.5c3.54 0 6.71 1.22 9.21 3.6l6.85-6.85C35.9 2.38 30.47 0 24 0 14.62 0 6.51 5.38 2.56 13.22l7.98 6.19C12.43 13.72 17.74 9.5 24 9.5z"/><path fill="#4285F4" d="M46.98 24.55c0-1.57-.15-3.09-.38-4.55H24v9.02h12.94c-.58 2.96-2.26 5.48-4.78 7.18l7.73 6c4.51-4.18 7.09-10.36 7.09-17.65z"/><path fill="#FBBC05" d="M10.53 28.59c-.48-1.45-.76-2.99-.76-4.59s.27-3.14.76-4.59l-7.98-6.19C.92 16.46 0 20.12 0 24c0 3.88.92 7.54 2.56 10.78l7.97-6.19z"/><path fill="#34A853" d="M24 48c6.48 0 11.93-2.13 15.89-5.81l-7.73-6c-2.15 1.45-4.92 2.3-8.16 2.3-6.26 0-11.57-4.22-13.47-9.91l-7.98 6.19C6.51 42.62 14.62 48 24 48z"/></svg>'; // Google's 4-colour "G" mark (brand guideline: keep colours, no recolouring)
export default {
  title: 'Sign in', public: true, render(el, q) {
    let mode = q.get('mode') === 'signup' ? 'signup' : 'login', busy = false, recoveryEmail = '';
    const showError = (message) => { const err = $('#e', el); if (err) { err.textContent = message; err.hidden = false } };
    const draw = () => {
      const recovery = mode === 'recovery';
      el.innerHTML = `<div class="authwrap"><form class="card auth" id="f"><a class="logo dark" href="#/"><span style="color:#fff">T</span>TAiM</a>
 ${recovery ? `<h2 style="margin:0 0 6px">Forgot password?</h2><p class="mut small">Enter the email address associated with your account. If an account exists, we’ll send a password-reset link.</p><label>Email<input type="email" name="email" required autocomplete="email" value="${String(recoveryEmail).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;',"'":'&#39;'}[c]))}"></label><p class="err" id="e" hidden></p><p class="small" id="success" role="status" aria-live="polite" hidden></p><button class="btn primary big" id="go">Send reset link</button><button type="button" class="btn big" id="back">Back to login</button>` : `<div class="tabs"><button type="button" data-m="login" class="${mode === 'login' ? 'on' : ''}">Log in</button><button type="button" data-m="signup" class="${mode === 'signup' ? 'on' : ''}">Sign up</button></div>
 ${mode === 'signup' ? '<label>Full name<input name="name" required></label><label>Program<input name="program" placeholder="e.g. BS Computer Science"></label>' : ''}
 <label>Email<input type="email" name="email" required></label><label>Password<input type="password" name="password" required minlength="6"></label>
 ${mode === 'login' && !CONFIG.USE_MOCK ? '<p class="small" style="text-align:right;margin:0 0 8px"><a href="#" id="forgot">Forgot password?</a></p>' : ''}
 ${auth.token ? '<p class="mut small" style="margin:4px 0 12px">You are already signed in. <a href="#/dashboard" style="color:var(--pur);font-weight:600">Open workspace</a></p>' : ''}<p class="err" id="e" hidden></p><button class="btn primary big" id="go">${mode === 'signup' ? 'Create account' : 'Log in'}</button>${CONFIG.USE_MOCK ? '' : '<button type="button" class="btn big google" id="gg">' + GOOGLE_G + 'Continue with Google</button>'}
 ${CONFIG.USE_MOCK ? '<p class="mut small" style="margin-top:10px">Demo mode: any email with a 6+ character password works. No real authentication yet.</p>' : ''}`}</form></div>`;
      // While a sign-in is running (`busy`), further clicks and mode switches are ignored.
      el.querySelectorAll('[data-m]').forEach(b => b.onclick = () => { if (busy) return; mode = b.dataset.m; draw() });
      const forgot = $('#forgot', el); if (forgot) forgot.onclick = e => { e.preventDefault(); if (busy) return; recoveryEmail = $('#f [name=email]', el)?.value || ''; mode = 'recovery'; draw() };
      const back = $('#back', el); if (back) back.onclick = () => { if (busy) return; mode = 'login'; draw() };
      $('#f', el).onsubmit = async e => {
        e.preventDefault(); if (busy) return; busy = true; const go = $('#go', el), gg = $('#gg', el), err = $('#e', el); go.disabled = true; if (gg) gg.disabled = true; err.hidden = true;
        if (mode === 'recovery') {
          const email = new FormData(e.target).get('email'); recoveryEmail = String(email || '').trim();
          try { await api.requestPasswordReset(recoveryEmail); const success = $('#success', el); success.textContent = 'If an account exists for this email address, a password-reset link will be sent. Check your inbox and spam folder.'; success.hidden = false; go.textContent = 'Request sent'; }
          catch (x) { showError(x.message); go.disabled = false }
          finally { busy = false }
          return;
        }
        try { const intent = mode === 'signup' ? 'registration' : 'login'; const r = await (mode === 'signup' ? api.register : api.login)(Object.fromEntries(new FormData(e.target))); auth.set(r.token, r.user); try { await api.recordSessionActivity(intent) } catch (activityError) { console.warn('Session activity could not be recorded:', activityError.message) } const claims = await auth.getClaims(); location.hash = claims.admin === true ? '#/admin' : '#/dashboard' }
        catch (x) { err.textContent = x.message; err.hidden = false; go.disabled = false; if (gg) gg.disabled = false }
        busy = false
      };
      const gg = $('#gg', el);
      if (gg) gg.onclick = async () => {
        if (busy) return; busy = true; const go = $('#go', el), err = $('#e', el); gg.disabled = go.disabled = true; err.hidden = true;
        try { const r = await api.googleLogin(); auth.set(r.token, r.user); try { await api.recordSessionActivity('login') } catch (activityError) { console.warn('Session activity could not be recorded:', activityError.message) } const claims = await auth.getClaims(); location.hash = claims.admin === true ? '#/admin' : '#/dashboard' }
        catch (x) { err.textContent = x.message; err.hidden = false; gg.disabled = go.disabled = false }
        busy = false
      };
    };
    draw()
  }
};