import { api } from '../api/client.js';
import { esc, load } from '../ui.js';

const number = value => Number(value || 0).toLocaleString();
const percent = value => `${Math.max(0, Math.min(100, Number(value) || 0))}%`;

function verticalBars(items, valueKey, emptyText) {
    if (!items.length || !items.some(item => Number(item[valueKey]) > 0)) {
        return `<p class="analytics-empty">${emptyText}</p>`;
    }
    const max = Math.max(...items.map(item => Number(item[valueKey]) || 0), 1);
    return `<div class="analytics-columns">${items.map(item => {
        const value = Number(item[valueKey]) || 0;
        const height = value ? Math.max(5, value / max * 100) : 0;
        return `<div class="analytics-column" title="${esc(item.label)}: ${number(value)}">
            <b>${number(value)}</b><span class="analytics-column-bar" style="height:${height}%"></span>
            <small>${esc(item.label)}</small>
        </div>`;
    }).join('')}</div>`;
}

function horizontalBars(items, valueKey, labelKey, emptyText) {
    if (!items.length || !items.some(item => Number(item[valueKey]) > 0)) {
        return `<p class="analytics-empty">${emptyText}</p>`;
    }
    const max = Math.max(...items.map(item => Number(item[valueKey]) || 0), 1);
    return `<div class="analytics-horizontal">${items.map(item => {
        const value = Number(item[valueKey]) || 0;
        return `<div class="analytics-horizontal-row">
            <span>${esc(item[labelKey])}</span>
            <div class="analytics-track"><i style="width:${value / max * 100}%"></i></div>
            <b>${number(value)}</b>
        </div>`;
    }).join('')}</div>`;
}

function studentRows(items, valueKey, emptyText, showRate = false) {
    if (!items.length) return `<tr><td colspan="${showRate ? 4 : 3}" class="state">${emptyText}</td></tr>`;
    return items.map(item => `<tr>
        <td><b>${esc(item.full_name)}</b><small>${esc(item.student_id)}</small></td>
        <td>${number(item[valueKey])}</td>
        ${showRate ? `<td>${percent(item.completion_rate)}</td>` : ''}
        <td>${showRate ? `<span class="analytics-rate-track"><i style="width:${percent(item.completion_rate)}"></i></span>` : ''}</td>
    </tr>`).join('');
}

export default {
    skeleton:'dashboard',title: 'Academic Analytics',
    render(el) {
        load(el, () => api.getAcademicAnalytics(), data => {
            const o = data.overview;
            const completion = data.completion;
            const overdue = data.overdue;
            const productivity = data.productivity;
            const top = productivity.top_students || [];
            const overdueStudents = overdue.students || [];

            el.innerHTML = `
                <section class="page-head">
                    <div><h2>Academic Performance Overview</h2><p class="sub">System-wide task completion, overdue workload, and student productivity.</p></div>
                    <a class="btn" href="#/admin">Back to Dashboard</a>
                </section>
                <section class="analytics-summary" aria-label="Academic analytics summary">
                    <article class="card stat"><span class="mut">Overall Completion Rate</span><b>${percent(o.completion_rate)}</b><span class="mut">${number(o.completed_tasks)} of ${number(o.total_tasks)} tasks</span></article>
                    <article class="card stat"><span class="mut">Total Tasks</span><b>${number(o.total_tasks)}</b><span class="mut">${number(o.open_tasks)} not completed</span></article>
                    <article class="card stat"><span class="mut">Overdue Tasks</span><b>${number(o.overdue_tasks)}</b><span class="mut">Open tasks past their deadline</span></article>
                    <article class="card stat"><span class="mut">Students with Completions</span><b>${number(productivity.students_with_completions)}</b><span class="mut">At least one completed task</span></article>
                </section>

                <section class="analytics-grid">
                    <article class="card analytics-panel">
                        <h3>Task Completion Activity</h3>
                        <p class="sub">Tasks marked completed in each of the last ${number(data.period_months)} months.</p>
                        ${verticalBars(completion.monthly || [], 'completed', 'No completed-task dates are available for this period.')}
                    </article>
                    <article class="card analytics-panel">
                        <h3>Current Overdue Backlog</h3>
                        <p class="sub">Open tasks grouped by their due month.</p>
                        ${horizontalBars(overdue.by_deadline_month || [], 'count', 'label', 'There are currently no overdue tasks.')}
                        <p class="analytics-note">${esc(overdue.trend_basis || '')}</p>
                    </article>
                </section>

                <section class="analytics-grid">
                    <article class="card analytics-panel">
                        <h3>Student Completion Rates</h3>
                        <p class="sub">Completed tasks divided by each student's recorded tasks.</p>
                        <div class="tablewrap"><table><thead><tr><th>Student</th><th>Completed</th><th>Rate</th><th>Progress</th></tr></thead>
                        <tbody>${studentRows(completion.students || [], 'completed_tasks', 'No student task records are available.', true)}</tbody></table></div>
                    </article>
                    <article class="card analytics-panel">
                        <h3>Students with Overdue Tasks</h3>
                        <p class="sub">Students with at least one currently overdue task.</p>
                        <div class="tablewrap"><table><thead><tr><th>Student</th><th>Overdue</th></tr></thead>
                        <tbody>${overdueStudents.length ? overdueStudents.map(item => `<tr><td><b>${esc(item.full_name)}</b><small>${esc(item.student_id)}</small></td><td>${number(item.overdue_tasks)}</td></tr>`).join('') : '<tr><td colspan="2" class="state">No students currently have overdue tasks.</td></tr>'}</tbody></table></div>
                    </article>
                </section>

                <section class="card analytics-panel">
                    <h3>Productivity Statistics</h3>
                    <p class="sub">Productivity is measured by completed task count, not by time spent or an inferred academic grade.</p>
                    <div class="analytics-productivity">
                        <div><span class="mut">Average completed tasks per registered student</span><b>${Number(productivity.average_completed_per_student || 0).toLocaleString(undefined, { maximumFractionDigits: 1 })}</b></div>
                        <div><span class="mut">Students with at least one completion</span><b>${number(productivity.students_with_completions)}</b></div>
                    </div>
                    <h4>Most completed tasks</h4>
                    ${horizontalBars(top.map(item => ({ ...item, label: item.full_name })), 'completed_tasks', 'label', 'No completed tasks are recorded yet.')}
                </section>
                <p class="analytics-footnote">Analytics are calculated from the current V2 student and task records. Missing completion dates are excluded from monthly activity. No historical overdue snapshots are stored, so overdue distribution represents the current backlog grouped by deadline month.</p>
            `;
        });
    }
};
