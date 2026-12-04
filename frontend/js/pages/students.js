import { api } from '../api/client.js';
import { $, esc, load, modal, toast, skeleton } from '../ui.js';

const PAGE_SIZE = 25;

export default {
    title: 'Student Management',
    render(el) {
        let cursor = 0, search = '', nextCursor = null, total = 0, busy = false;
        const renderRows = students => students.length ? students.map(student => `
            <tr>
                <td><b>${esc(student.full_name)}</b><small>${esc(student.student_id)}</small></td>
                <td>${esc(student.email || '—')}</td>
                <td><span class="pill ${student.status === 'active' ? 'low' : 'medium'}">${esc(student.status)}</span></td>
                <td>${student.created_at ? esc(new Date(student.created_at).toLocaleDateString()) : '—'}</td>
                <td class="acts">
                    <button class="lnk" data-edit="${esc(student.student_id)}" data-name="${esc(student.full_name)}">Edit</button>
                    ${student.status === 'active' ? `<button class="lnk del" data-deactivate="${esc(student.student_id)}">Deactivate</button>` : ''}
                </td>
            </tr>`).join('') : '<tr><td colspan="5" class="state">No students found.</td></tr>';

        async function fetchPage() {
            if (busy) return;
            busy = true;
            el.innerHTML = skeleton('tablepage', 'Loading students');
            try {
                const data = await api.getAdminStudents({ search, pageSize: PAGE_SIZE, cursor });
                total = data.total; nextCursor = data.next_cursor;
                el.innerHTML = `
                    <section class="page-head"><div><h2>Registered Students</h2><p class="sub">View and manage student accounts. Administrator accounts are excluded.</p></div><span class="pill violet">${total.toLocaleString()} students</span></section>
                    <div class="card">
                        <form class="toolbar" id="student-search"><input id="student-query" type="search" maxlength="100" placeholder="Search name, email, or student ID" value="${esc(search)}"><button class="btn primary">Search</button><button type="button" class="btn" id="clear-search">Clear</button></form>
                        <div class="tablewrap"><table><thead><tr><th>Student</th><th>Email</th><th>Account status</th><th>Registered</th><th>Actions</th></tr></thead><tbody>${renderRows(data.students)}</tbody></table></div>
                        <div class="row between student-pagination"><small>Showing ${data.students.length ? cursor + 1 : 0}–${cursor + data.students.length} of ${total}</small><div class="row"><button class="btn" id="previous" ${cursor === 0 ? 'disabled' : ''}>Previous</button><button class="btn" id="next" ${nextCursor === null ? 'disabled' : ''}>Next</button></div></div>
                    </div>`;
                $('#student-search', el).onsubmit = event => { event.preventDefault(); search = $('#student-query', el).value.trim(); cursor = 0; fetchPage(); };
                $('#clear-search', el).onclick = () => { search = ''; cursor = 0; fetchPage(); };
                $('#previous', el).onclick = () => { cursor = Math.max(0, cursor - PAGE_SIZE); fetchPage(); };
                $('#next', el).onclick = () => { if (nextCursor !== null) { cursor = nextCursor; fetchPage(); } };
                el.querySelectorAll('[data-edit]').forEach(button => button.onclick = () => {
                    const id = button.dataset.edit, current = button.dataset.name;
                    modal('Edit student profile', `<label>Full name<input name="full_name" maxlength="80" required value="${esc(current)}"></label>`, async values => {
                        const fullName = values.get('full_name')?.trim();
                        if (!fullName) throw new Error('Full name is required.');
                        await api.updateAdminStudent(id, { full_name: fullName });
                        toast('Student profile updated.');
                        fetchPage();
                    });
                });
                el.querySelectorAll('[data-deactivate]').forEach(button => button.onclick = async () => {
                    const id = button.dataset.deactivate;
                    if (!window.confirm('Deactivate this student account? They will lose access to protected student features.')) return;
                    button.disabled = true;
                    try { await api.deactivateAdminStudent(id); toast('Student account deactivated.'); await fetchPage(); }
                    catch (error) { toast(error.message, 'err'); button.disabled = false; }
                });
            } catch (error) {
                el.innerHTML = `<div class="state err">${esc(error.message)}<br><br><button class="btn" id="retry">Retry</button></div>`;
                $('#retry', el).onclick = fetchPage;
            } finally { busy = false; }
        }
        fetchPage();
    }
};
