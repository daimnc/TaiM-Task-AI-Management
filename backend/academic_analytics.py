"""Administrator-only academic analytics derived from existing V2 task records.

No analytics snapshots are written. Completion history uses completed_on. Overdue trend
is explicitly a view of the current overdue backlog grouped by due month; historical
overdue snapshots are not available in the existing data model.
"""
from collections import Counter
from datetime import date

from dates import safe_date

STATUS_COMPLETED = "completed"
MONTHS_IN_VIEW = 6


def _percent(part, whole):
    return (part * 100 + whole // 2) // whole if whole else 0


def _month_start(day):
    return day.replace(day=1)


def _month_shift(month_start, offset):
    index = month_start.year * 12 + month_start.month - 1 + offset
    year, month = divmod(index, 12)
    return date(year, month + 1, 1)


def _month_key(day):
    return day.strftime("%Y-%m")


def _month_label(key):
    year, month = (int(part) for part in key.split("-"))
    return date(year, month, 1).strftime("%b %Y")


def _all_users(user_lister):
    page = user_lister()
    return page.iterate_all() if hasattr(page, "iterate_all") else iter(page)


def build_academic_analytics(db, user_lister, today):
    """Build system-wide analytics with one task scan and one student-profile scan."""
    profiles = {
        snapshot.id: snapshot.to_dict() or {}
        for snapshot in db.collection("students").stream()
    }

    students = {}
    for user in _all_users(user_lister):
        if (getattr(user, "custom_claims", None) or {}).get("admin") is True:
            continue
        uid = getattr(user, "uid", None)
        if not isinstance(uid, str) or not uid:
            continue
        profile = profiles.get(uid, {})
        email = getattr(user, "email", None) or profile.get("email", "")
        name = (
            profile.get("full_name")
            or getattr(user, "display_name", None)
            or (email.split("@")[0] if email else "Student")
        )
        students[uid] = {
            "student_id": uid,
            "full_name": str(name)[:80],
            "total_tasks": 0,
            "completed_tasks": 0,
            "overdue_tasks": 0,
        }

    tasks = []
    for snapshot in db.collection("tasks").stream():
        task = snapshot.to_dict() or {}
        tasks.append(task)
        student = students.get(task.get("student_id"))
        if student is not None:
            student["total_tasks"] += 1
            if task.get("status") == STATUS_COMPLETED:
                student["completed_tasks"] += 1
            else:
                deadline = safe_date(task.get("deadline"))
                if deadline is not None and deadline < today:
                    student["overdue_tasks"] += 1

    total_tasks = len(tasks)
    completed_tasks = sum(1 for task in tasks if task.get("status") == STATUS_COMPLETED)
    overdue_tasks = []
    for task in tasks:
        if task.get("status") == STATUS_COMPLETED:
            continue
        deadline = safe_date(task.get("deadline"))
        if deadline is not None and deadline < today:
            overdue_tasks.append(task)

    completed_dates = [
        day for task in tasks
        if task.get("status") == STATUS_COMPLETED
        if (day := safe_date(task.get("completed_on"))) is not None
    ]

    current_month = _month_start(today)
    month_keys = [_month_key(_month_shift(current_month, offset)) for offset in range(-(MONTHS_IN_VIEW - 1), 1)]
    monthly_completed = Counter(_month_key(day) for day in completed_dates)
    completion_monthly = [
        {"month": key, "label": _month_label(key), "completed": monthly_completed[key]}
        for key in month_keys
    ]

    overdue_monthly = Counter()
    earlier_overdue = 0
    first_month = _month_shift(current_month, -(MONTHS_IN_VIEW - 1))
    for task in overdue_tasks:
        deadline = safe_date(task.get("deadline"))
        key = _month_key(deadline)
        if deadline < first_month:
            earlier_overdue += 1
        else:
            overdue_monthly[key] += 1
    overdue_by_month = [
        {"month": key, "label": _month_label(key), "count": overdue_monthly[key]}
        for key in month_keys
    ]
    if earlier_overdue:
        overdue_by_month.insert(0, {"month": "earlier", "label": "Earlier", "count": earlier_overdue})

    student_rows = []
    for student in students.values():
        total = student["total_tasks"]
        completed = student["completed_tasks"]
        student_rows.append({
            **student,
            "completion_rate": _percent(completed, total),
        })
    student_rows.sort(key=lambda item: (-item["completed_tasks"], item["full_name"].casefold(), item["student_id"]))

    overdue_students = [
        {"student_id": student["student_id"], "full_name": student["full_name"],
         "overdue_tasks": student["overdue_tasks"]}
        for student in student_rows if student["overdue_tasks"]
    ]
    overdue_students.sort(key=lambda item: (-item["overdue_tasks"], item["full_name"].casefold()))

    active_students = sum(1 for student in student_rows if student["completed_tasks"] > 0)
    return {
        "overview": {
            "total_students": len(students),
            "total_tasks": total_tasks,
            "completed_tasks": completed_tasks,
            "open_tasks": total_tasks - completed_tasks,
            "overdue_tasks": len(overdue_tasks),
            "completion_rate": _percent(completed_tasks, total_tasks),
        },
        "completion": {
            "monthly": completion_monthly,
            "students": student_rows,
        },
        "overdue": {
            "total": len(overdue_tasks),
            "by_deadline_month": overdue_by_month,
            "students": overdue_students,
            "trend_basis": "Current overdue tasks grouped by their deadline month; this is not a historical snapshot.",
        },
        "productivity": {
            "monthly_completed": completion_monthly,
            "students_with_completions": active_students,
            "average_completed_per_student": round(completed_tasks / len(students), 1) if students else 0,
            "top_students": [row for row in student_rows if row["completed_tasks"] > 0][:10],
        },
        "period_months": MONTHS_IN_VIEW,
    }
