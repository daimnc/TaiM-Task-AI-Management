import { auth } from './api/client.js';
import { CONFIG } from './config.js';
import { esc, icon, skeleton } from './ui.js';
import { initTheme, setInApp } from './theme.js';
import landing from './pages/landing.js'; import login from './pages/login.js'; import dashboard from './pages/dashboard.js'; import tasks from './pages/tasks.js'; import planner from './pages/planner.js';
import admin from './pages/admin.js'; import students from './pages/students.js'; import analytics from './pages/analytics.js'; import activity from './pages/activity.js'; import calendar from './pages/calendar.js'; import reminders from './pages/reminders.js'; import progress from './pages/progress.js'; import assistant from './pages/assistant.js'; import settings from './pages/settings.js'; import subjects from './pages/subjects.js'; import pomodoro from './pages/pomodoro.js';
const pages = { '': landing, login, dashboard, tasks, subjects, admin, students, analytics, planner, activity, calendar, reminders, pomodoro, progress, assistant, settings };
const STUDENT_NAV = [['dashboard', 'Dashboard', 'dashboard'], ['tasks', 'My Tasks', 'tasks'], ['subjects', 'Subjects', 'book'], ['planner', 'AI Task Planner', 'spark'], ['calendar', 'Academic Calendar', 'calendar'], ['reminders', 'Smart Reminders', 'bell'], ['pomodoro', 'Pomodoro Timer', 'timer'], ['progress', 'My Progress', 'chart'], ['assistant', 'AI Assistant', 'chat'], ['settings', 'Settings', 'sliders']];
// Only implemented admin pages appear here. Later phases can add their pages without exposing student tools.
const ADMIN_NAV = [['admin', 'Admin Dashboard', 'dashboard'], ['students', 'Student Management', 'users'], ['analytics', 'Academic Analytics', 'chart'], ['activity', 'Activity Logs', 'pulse']];
const ADMIN_PAGES = new Set(['admin', 'students', 'analytics', 'activity']);
const app = document.getElementById('app');
initTheme();
const setNav = o => { const sb = document.getElementById('sb'); if (!sb) return; sb.classList.toggle('open', o); document.getElementById('scrim')?.classList.toggle('on', o); document.body.classList.toggle('lock', o); document.getElementById('menu')?.setAttribute('aria-expanded', o) };
addEventListener('keydown', e => { if (e.key === 'Escape') setNav(false) });
matchMedia('(min-width:861px)').addEventListener('change', e => { if (e.matches) setNav(false) });
let cleanup = null;
let routeGeneration = 0;
// Real mode replaces the current history entry so Back cannot return to a protected URL that would bounce again.
const redirect = h => { if (CONFIG.USE_MOCK) location.hash = h; else location.replace(h) };
const homeForClaims = claims => claims?.admin === true ? '#/admin' : '#/dashboard';

async function route() {
    const generation = ++routeGeneration;
    cleanup?.(); cleanup = null; document.body.classList.remove('lock');
    const [path, qs = ''] = location.hash.replace(/^#\/?/, '').split('?'), page = Object.hasOwn(pages, path) && pages[path], q = new URLSearchParams(qs);
    if (!page) { redirect('#/'); return }
    if (!page.public && !auth.token) { redirect('#/login'); return }

    let claims = {};
    if (auth.token) {
        try { claims = await auth.getClaims() }
        catch {
            if (generation === routeGeneration) app.innerHTML = '<div class="state">Unable to verify account permissions. Please sign out and sign in again.</div>';
            return;
        }
    }
    if (generation !== routeGeneration) return;
    const isAdmin = claims.admin === true;

    // Signed-in administrators have a separate workspace. They cannot open student pages or the public landing page.
    if (auth.token && isAdmin && !ADMIN_PAGES.has(path)) {
        if (path === 'login' && document.querySelector('#go')?.disabled) return;
        redirect('#/admin'); return;
    }
    // Student accounts cannot open admin pages, even by entering the hash URL manually.
    if (auth.token && !isAdmin && ADMIN_PAGES.has(path)) { redirect('#/dashboard'); return }

    document.title = `${page.title} · TAiM`; window.scrollTo(0, 0);
    setInApp(!page.public);
    if (page.public) { app.innerHTML = ''; const r = page.render(app, q); if (typeof r === 'function') cleanup = r; return }

    const nav = isAdmin ? ADMIN_NAV : STUDENT_NAV;
    const accountLabel = isAdmin ? 'Administrator account' : 'Student account';
    app.innerHTML = `<button class="skip" id="skip" type="button">Skip to main content</button><div class="shell"><div class="scrim" id="scrim"></div><aside class="sidebar" id="sb" aria-label="Sidebar"><button class="sb-close" id="sbx" aria-label="Close menu">${icon('x')}</button><div class="logo"><span>T</span>TAiM</div>${nav.map(([p, l, i]) => `<a href="#/${p}" data-nav="${p}" class="${p === path ? 'on' : ''}"${p === path ? ' aria-current="page"' : ''}>${icon(i)}<span>${l}</span></a>`).join('')}<button class="out" id="out">${icon('logout')}<span>Log out</span></button></aside>
 <div class="main"><header class="top"><button class="menu" id="menu" aria-label="Open menu" aria-expanded="false" aria-controls="sb">${icon('menu', 22)}</button><div><small>${isAdmin ? 'TAiM ADMINISTRATION' : 'TAiM WORKSPACE'}</small><h1>${page.title}</h1></div><span class="who"><span class="avatar">${esc((auth.user?.name || (isAdmin ? 'A' : 'S'))[0].toUpperCase())}</span><span class="mut">${esc(accountLabel)}</span></span></header><main id="view" tabindex="-1"></main></div></div>`;
    document.getElementById('skip').onclick = () => document.getElementById('view').focus();
    document.getElementById('menu').onclick = () => setNav(true);
    document.getElementById('sbx').onclick = document.getElementById('scrim').onclick = () => setNav(false);
    document.getElementById('sb').querySelectorAll('a').forEach(a => a.onclick = () => setNav(false));
    document.getElementById('out').onclick = async () => { try { await auth.signOut() } catch { } redirect('#/login') };
    const view = document.getElementById('view'); view.dataset.sk = page.skeleton || 'list';
    page.render(view, q);
}
addEventListener('hashchange', route);
// Mock mode starts immediately. Real mode waits for Firebase to restore the signed-in user.
const hashPath = () => location.hash.replace(/^#\/?/, '').split('?')[0];
if (CONFIG.USE_MOCK) route();
else {
    if (!['', 'login'].includes(hashPath())) { setInApp(true); app.innerHTML = skeleton('shell'); } auth.ready().then(() => {
        route();
        let uid = auth.user?.id ?? null;
        auth.onChange(u => {
            const next = u?.uid ?? null; if (next === uid) return; uid = next;
            const path = hashPath(), page = Object.hasOwn(pages, path) && pages[path];
            if (!next) {
                if (page && !page.public) redirect('#/login'); else route();
                return;
            }
            if (path === 'login' && !document.querySelector('#go')?.disabled) {
                auth.getClaims().then(claims => redirect(homeForClaims(claims))).catch(() => route());
                return;
            }
            route();
        });
    });
}
