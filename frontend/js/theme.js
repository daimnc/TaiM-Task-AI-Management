// Light / dark theme for the signed-in app only (the landing page and login stay light).
// Preference is stored per device: 'system' (default, follows the device), 'light' or 'dark'.
const KEY = 'taim_theme', META = { light: '#FAF7F2', dark: '#17141F' };
export const PREFS = ['system', 'light', 'dark'];
let inApp = false;

export const getPref = () => { try { const v = localStorage.getItem(KEY); return PREFS.includes(v) ? v : 'system' } catch { return 'system' } };
export const systemDark = () => { try { return !!matchMedia('(prefers-color-scheme: dark)').matches } catch { return false } };
export const resolve = (pref = getPref()) => pref === 'dark' || (pref === 'system' && systemDark()) ? 'dark' : 'light';

// Writes <html data-theme="dark|light"> while inside the app and removes it on public pages.
export function apply() {
    const root = document.documentElement, theme = inApp ? resolve() : 'light';
    if (inApp) root.dataset.theme = theme; else delete root.dataset.theme;
    const meta = document.querySelector('meta[name="theme-color"]'); if (meta) meta.setAttribute('content', META[theme]);
    return theme;
}
export const setInApp = v => { inApp = !!v; return apply() };
export function setPref(v) { if (!PREFS.includes(v)) return getPref(); try { localStorage.setItem(KEY, v) } catch { } apply(); return v }
// Live update when the device switches between light and dark (only matters while the preference is 'system').
export function initTheme() { try { matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => { if (getPref() === 'system') apply() }) } catch { } }
