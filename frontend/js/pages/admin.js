import { api } from '../api/client.js';
import { load } from '../ui.js';

export default {
    skeleton:'dashboard',title: 'Admin Dashboard',
    render(el) {
        load(el, () => api.getAdminDashboard(), data => {
            const cards = [
                ['Total Students', data.total_students, 'Registered accounts'],
                ['Active Users', data.active_users, `Signed in within ${data.active_user_window_days} days`],
                ['Tasks Created', data.tasks_created, 'Across all users'],
                ['Completed Tasks', data.completed_tasks, 'Marked completed'],
                ['Pending Tasks', data.pending_tasks, 'Not completed and not overdue'],
                ['Overdue Tasks', data.overdue_tasks, 'Past deadline and not completed']
            ];
            el.innerHTML = `<section class="page-head"><div><h2>System Overview</h2><p class="sub">A system-wide view of TAiM usage and task activity.</p></div><div class="row"><a class="btn" href="#/students">Manage Students</a><a class="btn primary" href="#/analytics">Academic Analytics</a></div></section>
                <div class="admin-stats">${cards.map(([label, value, note]) => `<article class="card stat"><span class="mut">${label}</span><b>${Number(value).toLocaleString()}</b><span class="mut">${note}</span></article>`).join('')}</div>
                <p class="admin-footnote">Active users are non-disabled accounts that signed in during the last ${data.active_user_window_days} days. Task totals are calculated from the current V2 task collection.</p>`;
        });
    }
};
