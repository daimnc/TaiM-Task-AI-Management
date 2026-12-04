import { api } from '../api/client.js';
import { $, esc, skeleton } from '../ui.js';

const PAGE_SIZE = 25;
const LABELS = {
    user_login: 'Successful login',
    account_registered: 'Student account registered',
    student_updated: 'Student profile updated',
    student_deactivated: 'Student account deactivated'
};
const dateTime = value => {
    const date = new Date(value);
    return Number.isNaN(date.getTime()) ? '—' : date.toLocaleString();
};

export default {
    title: 'Activity Logs',
    render(el) {
        let filters = { eventType: '', search: '', startDate: '', endDate: '' };
        let cursorStack = [''], nextCursor = null, busy = false;
        const localBoundary = (date, end = false) => date ? new Date(`${date}T${end ? '23:59:59.999' : '00:00:00'}`).toISOString() : '';
        const currentCursor = () => cursorStack[cursorStack.length - 1];

        const rows = (items, emptyText) => items.length ? items.map(item => `
            <tr>
                <td><span class="pill ${item.event_type === 'student_deactivated' ? 'medium' : item.event_type === 'user_login' ? 'low' : 'violet'}">${esc(LABELS[item.event_type] || item.event_type)}</span></td>
                <td><b>${esc(item.actor_email || item.actor_uid || '—')}</b><small>${esc(item.actor_role || '—')} · ${esc(item.actor_uid || '')}</small></td>
                <td>${esc(item.target_email || item.target_uid || '—')}${item.target_uid ? `<small>${esc(item.target_uid)}</small>` : ''}</td>
                <td>${esc(dateTime(item.timestamp))}</td>
            </tr>`).join('') : `<tr><td colspan="4" class="state">${esc(emptyText)}</td></tr>`;

        async function fetchPage() {
            if (busy) return;
            busy = true;
            el.innerHTML = skeleton('tablepage', 'Loading activity logs');
            try {
                const data = await api.getAdminActivityLogs({ ...filters, startDate: localBoundary(filters.startDate), endDate: localBoundary(filters.endDate, true), pageSize: PAGE_SIZE, cursor: currentCursor() });
                nextCursor = data.next_cursor;
                el.innerHTML = `
                    <section class="page-head"><div><h2>System Activity</h2><p class="sub">Review sign-ins, student registrations, and administrative account changes. Filtered searches scan up to 500 records per page.</p></div><span class="pill violet">${data.activities.length} records</span></section>
                    <div class="card">
                        <form class="toolbar" id="activity-filters">
                            <select id="activity-type" aria-label="Activity type">
                                <option value="">All activity types</option>
                                <option value="user_login">Successful logins</option>
                                <option value="account_registered">Registrations</option>
                                <option value="student_updated">Profile updates</option>
                                <option value="student_deactivated">Deactivations</option>
                            </select>
                            <input id="activity-search" type="search" maxlength="254" placeholder="Search account UID or email" value="${esc(filters.search)}">
                            <input id="activity-from" type="date" aria-label="Start date" value="${esc(filters.startDate)}">
                            <input id="activity-to" type="date" aria-label="End date" value="${esc(filters.endDate)}">
                            <small class="mut">Date filters use your browser's local timezone.</small>
                            <button class="btn primary">Apply filters</button>
                            <button type="button" class="btn" id="activity-clear">Clear</button>
                        </form>
                        <div class="tablewrap"><table><thead><tr><th>Activity</th><th>Performed by</th><th>Affected account</th><th>Date and time</th></tr></thead><tbody>${rows(data.activities, data.next_cursor ? 'No matching activities in this scan window. Select Next to continue through older records.' : 'No activity records match these filters.')}</tbody></table></div>
                        <div class="row between student-pagination"><small>${data.activities.length} records on this page</small><div class="row"><button class="btn" id="activity-previous" ${cursorStack.length === 1 ? 'disabled' : ''}>Previous</button><button class="btn" id="activity-next" ${!nextCursor ? 'disabled' : ''}>Next</button></div></div>
                    </div>`;
                $('#activity-type', el).value = filters.eventType;
                $('#activity-filters', el).onsubmit = event => {
                    event.preventDefault();
                    const startDate = $('#activity-from', el).value, endDate = $('#activity-to', el).value;
                    if (Boolean(startDate) !== Boolean(endDate)) { window.alert('Select both a start date and an end date.'); return; }
                    if (startDate && startDate > endDate) { window.alert('The start date must not be later than the end date.'); return; }
                    filters = { eventType: $('#activity-type', el).value, search: $('#activity-search', el).value.trim(), startDate, endDate };
                    cursorStack = ['']; fetchPage();
                };
                $('#activity-clear', el).onclick = () => { filters = { eventType: '', search: '', startDate: '', endDate: '' }; cursorStack = ['']; fetchPage(); };
                $('#activity-next', el).onclick = () => { if (nextCursor) { cursorStack.push(nextCursor); fetchPage(); } };
                $('#activity-previous', el).onclick = () => { if (cursorStack.length > 1) { cursorStack.pop(); fetchPage(); } };
            } catch (error) {
                el.innerHTML = `<div class="state err">${esc(error.message)}<br><br><button class="btn" id="activity-retry">Retry</button></div>`;
                $('#activity-retry', el).onclick = fetchPage;
            } finally { busy = false; }
        }
        fetchPage();
    }
};
