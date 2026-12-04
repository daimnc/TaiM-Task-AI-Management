"""Email delivery queue for the existing Smart Reminders deadline rule.

The module does not generate new reminder types. It mirrors the Reminders page:
open tasks whose valid deadline is on or before today + the student's lead_days.
"""
import hashlib
import re
from datetime import datetime, timedelta, timezone

import dates

CLAIM_TIMEOUT = timedelta(minutes=30)
MAX_BATCH = 50


def _delivery_id(uid, task_id):
    # One persistent record per student/task avoids unbounded daily delivery-log growth.
    raw = f"{uid}\x1f{task_id}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _iso_now():
    return datetime.now(timezone.utc).isoformat()


def _claim_delivery(db, delivery_id, metadata, now):
    ref = db.collection("reminder_email_deliveries").document(delivery_id)
    claim = {**metadata, "status": "claimed", "claimed_at": now.isoformat(), "sent_at": None}
    try:
        ref.create(claim)
        return ref
    except Exception:
        # Firestore create is atomic. If another execution already created the record,
        # inspect it; re-raise unrelated storage failures when no record exists.
        snapshot = ref.get()
        if not snapshot.exists:
            raise
        existing = snapshot.to_dict() or {}
        same_day = existing.get("scheduled_date") == metadata["scheduled_date"]
        if same_day and existing.get("status") == "sent":
            return None
        if same_day and existing.get("status") == "claimed":
            try:
                claimed_at = datetime.fromisoformat(existing.get("claimed_at", ""))
                if claimed_at.tzinfo is None:
                    claimed_at = claimed_at.replace(tzinfo=timezone.utc)
                if now - claimed_at < CLAIM_TIMEOUT:
                    return None
            except (TypeError, ValueError):
                pass
        ref.set(claim)
        return ref


def prepare_deadline_batch(db, today=None, limit=MAX_BATCH, user_lister=None,
                            test_student_uid=None, test_recipient=None):
    """Claim a bounded batch for active, non-admin Firebase accounts only.

    When test_student_uid is supplied, only that student is considered and every
    reminder is redirected to test_recipient. Invalid test settings fail closed.
    """
    test_mode = test_student_uid is not None or test_recipient is not None
    if test_mode:
        if (not isinstance(test_student_uid, str) or not test_student_uid.strip()
                or not isinstance(test_recipient, str) or len(test_recipient) > 254
                or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", test_recipient.strip())):
            raise ValueError("Valid test student UID and test recipient are required in reminder test mode.")
        test_student_uid = test_student_uid.strip()
        test_recipient = test_recipient.strip()
    today = today or dates.today()
    now = datetime.now(timezone.utc)
    output = []
    auth_users = None
    if user_lister is not None:
        page = user_lister()
        auth_users = {}
        users = page.iterate_all() if hasattr(page, "iterate_all") else iter(page)
        for user in users:
            claims = getattr(user, "custom_claims", None) or {}
            uid = getattr(user, "uid", "")
            if uid and claims.get("admin") is not True and not getattr(user, "disabled", False):
                auth_users[uid] = user
    students = db.collection("students").stream()
    if test_mode:
        students = (snapshot for snapshot in students if snapshot.id == test_student_uid)

    for student_snapshot in students:
        if len(output) >= max(1, min(int(limit), MAX_BATCH)):
            break
        uid = student_snapshot.id
        student = student_snapshot.to_dict() or {}
        auth_user = auth_users.get(uid) if auth_users is not None else None
        if auth_users is not None and auth_user is None:
            continue
        preferences = student.get("reminder_prefs")
        if not isinstance(preferences, dict) or preferences.get("deadline") is not True:
            continue
        email = test_recipient if test_mode else (
            (getattr(auth_user, "email", None) if auth_user is not None else None) or student.get("email"))
        if not isinstance(email, str) or len(email) > 254 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email.strip()):
            continue
        lead_days = student.get("lead_days", 2)
        if isinstance(lead_days, bool) or not isinstance(lead_days, int) or lead_days not in (1, 2, 3, 5, 7):
            lead_days = 2
        latest = today + timedelta(days=lead_days)

        task_query = db.collection("tasks").where("student_id", "==", uid)
        for task_snapshot in task_query.stream():
            if len(output) >= max(1, min(int(limit), MAX_BATCH)):
                break
            task = task_snapshot.to_dict() or {}
            if task.get("status") == "completed":
                continue
            deadline = dates.safe_date(task.get("deadline"))
            if deadline is None or deadline > latest:
                continue
            delivery_id = _delivery_id(uid, task_snapshot.id)
            metadata = {
                "student_id": uid,
                "task_id": task_snapshot.id,
                "scheduled_date": today.isoformat(),
            }
            if _claim_delivery(db, delivery_id, metadata, now) is None:
                continue
            days = (deadline - today).days
            due_label = "Overdue" if days < 0 else "Due today" if days == 0 else "Due tomorrow" if days == 1 else f"Due in {days} days"
            output.append({
                "delivery_id": delivery_id,
                "scheduled_date": today.isoformat(),
                "email": email.strip(),
                "student_name": str(student.get("full_name") or (getattr(auth_user, "display_name", None) if auth_user is not None else None) or "Student")[:80],
                "task_title": str(task.get("title") or "Untitled task")[:120],
                "deadline": deadline.isoformat(),
                "due_label": due_label,
            })
    return output


def update_delivery(db, delivery_id, status, scheduled_date):
    """Mark a claimed delivery sent or failed; failed records may be claimed on a later run."""
    if not isinstance(delivery_id, str) or len(delivery_id) != 64 or any(c not in "0123456789abcdef" for c in delivery_id):
        return False
    if status not in ("sent", "failed") or not isinstance(scheduled_date, str):
        return False
    ref = db.collection("reminder_email_deliveries").document(delivery_id)
    snapshot = ref.get()
    if not snapshot.exists:
        return False
    data = snapshot.to_dict() or {}
    if data.get("scheduled_date") != scheduled_date:
        return False
    if data.get("status") == status:
        return True
    if data.get("status") != "claimed":
        return False
    data["status"] = status
    data["sent_at"] = _iso_now() if status == "sent" else None
    data["updated_at"] = _iso_now()
    ref.set(data)
    return True
