"""System-wide statistics for the initial TAiM admin dashboard."""
from datetime import datetime, timedelta, timezone

from dates import safe_date

STATUS_COMPLETED = "completed"

ACTIVE_USER_DAYS = 30


def _utc_datetime(value):
    """Normalize Firebase user metadata timestamps to an aware UTC datetime."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        # Firebase Admin SDK timestamps may be represented as milliseconds since epoch.
        return datetime.fromtimestamp(value / 1000, tz=timezone.utc)
    if isinstance(value, str):
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            return parsed.replace(tzinfo=timezone.utc) if parsed.tzinfo is None else parsed.astimezone(timezone.utc)
        except ValueError:
            return None
    return None


def build_admin_dashboard(db, auth_users, today, now=None):
    """Count registered Firebase users and all V2 tasks in one task-collection scan."""
    now = now or datetime.now(timezone.utc)
    cutoff = now - timedelta(days=ACTIVE_USER_DAYS)

    # Firebase Admin SDK returns a ListUsersPage, not a normal iterable.
    # iterate_all() transparently follows every page of Firebase users.
    if hasattr(auth_users, "iterate_all"):
        auth_users = auth_users.iterate_all()

    total_students = 0
    active_users = 0
    for user in auth_users:
        if (getattr(user, "custom_claims", None) or {}).get("admin") is True:
            continue
        total_students += 1
        metadata = getattr(user, "user_metadata", None)
        last_sign_in = _utc_datetime(getattr(metadata, "last_sign_in_timestamp", None))
        if not getattr(user, "disabled", False) and last_sign_in is not None and last_sign_in >= cutoff:
            active_users += 1

    tasks_created = completed_tasks = pending_tasks = overdue_tasks = 0
    for snapshot in db.collection("tasks").stream():
        task = snapshot.to_dict() or {}
        tasks_created += 1
        if task.get("status") == STATUS_COMPLETED:
            completed_tasks += 1
            continue
        deadline = safe_date(task.get("deadline"))
        if deadline is not None and deadline < today:
            overdue_tasks += 1
        else:
            pending_tasks += 1

    return {
        "total_students": total_students,
        "active_users": active_users,
        "tasks_created": tasks_created,
        "completed_tasks": completed_tasks,
        "pending_tasks": pending_tasks,
        "overdue_tasks": overdue_tasks,
        "active_user_window_days": ACTIVE_USER_DAYS,
    }
