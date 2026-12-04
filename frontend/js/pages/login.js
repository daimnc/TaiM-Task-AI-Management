import { api, auth } from '../api/client.js';
import { $ } from '../ui.js';
import { CONFIG } from '../config.js';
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
 ${auth.token ? '<p class="mut small" style="margin:4px 0 12px">You are already signed in. <a href="#/dashboard" style="color:var(--pur);font-weight:600">Open workspace</a></p>' : ''}<p class="err" id="e" hidden></p><button class="btn primary big" id="go">${mode === 'signup' ? 'Create account' : 'Log in'}</button>${CONFIG.USE_MOCK ? '' : '<button type="button" class="btn big" id="gg" style="margin-top:8px">Continue with Google</button>'}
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