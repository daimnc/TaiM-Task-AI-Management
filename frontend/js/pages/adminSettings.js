import { auth } from '../api/client.js';
import { esc, icon } from '../ui.js';
import { getPref, setPref } from '../theme.js';

const THEMES = [['system', 'System', 'monitor'], ['light', 'Light', 'sun'], ['dark', 'Dark', 'moon']];

export default {
  skeleton: 'list',
  title: 'Administrator Settings',
  render(el) {
    const user = auth.user || {};
    el.innerHTML = `<div class="page-head"><div><h2>Administrator Settings</h2><p class="sub">Manage the appearance of the administrator workspace and review the signed-in account.</p></div></div>
      <section class="card narrow" aria-labelledby="admin-appearance"><h3 id="admin-appearance">Appearance</h3>
        <div class="seg" role="radiogroup" aria-labelledby="admin-appearance" id="admin-theme">${THEMES.map(([value, label, glyph]) => `<label class="${value === getPref() ? 'on' : ''}"><input type="radio" name="theme" value="${value}"${value === getPref() ? ' checked' : ''}>${icon(glyph, 18)}<span>${label}</span></label>`).join('')}</div>
        <small class="hint">System follows your device's appearance preference. This choice is saved on this device and is shared with the student workspace.</small>
      </section>
      <section class="card narrow" style="margin-top:18px" aria-labelledby="admin-account"><h3 id="admin-account">Account information</h3>
        <dl class="facts"><div><dt>Display name</dt><dd>Administrator</dd></div><div><dt>Signed-in email</dt><dd>${esc(user.email || 'Not available')}</dd></div></dl>
        <p class="hint">Account identity and permissions are managed by the existing authentication system. This page does not change login credentials or administrator access.</p>
      </section>`;
    const picker = el.querySelector('#admin-theme');
    picker.onchange = event => {
      if (!THEMES.some(([value]) => value === event.target.value)) return;
      setPref(event.target.value);
      picker.querySelectorAll('label').forEach(label => label.classList.toggle('on', label.querySelector('input').checked));
    };
  }
};
