"""Administrator-only student account listing and profile management."""
from datetime import datetime, timezone

from errors import ApiError

PAGE_SIZE_DEFAULT = 25
PAGE_SIZE_MAX = 50


def _timestamp(value):
    if value is None:
        return ""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        value = datetime.fromtimestamp(value / 1000, tz=timezone.utc)
    if isinstance(value, datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc).isoformat()
    return str(value)


def _all_users(user_lister):
    page = user_lister()
    if hasattr(page, "iterate_all"):
        return page.iterate_all()
    return iter(page)


def list_students(db, user_lister, search="", page_size=PAGE_SIZE_DEFAULT, cursor=0):
    """List non-admin Firebase accounts, joining only the student profile collection.

    The API returns a small public projection; authentication metadata and custom claims
    are never returned. Search is case-insensitive over name, email and UID.
    """
    if not isinstance(search, str) or len(search) > 100:
        raise ApiError(422, "search: must be 100 characters or fewer.", errors={"search": "must be 100 characters or fewer."})
    if isinstance(page_size, bool) or not isinstance(page_size, int) or not 1 <= page_size <= PAGE_SIZE_MAX:
        raise ApiError(422, f"page_size: must be a whole number from 1 to {PAGE_SIZE_MAX}.",
                       errors={"page_size": f"must be a whole number from 1 to {PAGE_SIZE_MAX}."})
    if isinstance(cursor, bool) or not isinstance(cursor, int) or cursor < 0:
        raise ApiError(422, "cursor: must be a non-negative whole number.", errors={"cursor": "must be a non-negative whole number."})

    profiles = {}
    for snap in db.collection("students").stream():
        profiles[snap.id] = snap.to_dict() or {}

    needle = search.strip().casefold()
    students = []
    for user in _all_users(user_lister):
        claims = getattr(user, "custom_claims", None) or {}
        if claims.get("admin") is True:
            continue
        uid = getattr(user, "uid", "")
        if not uid:
            continue
        profile = profiles.get(uid, {})
        email = getattr(user, "email", None) or profile.get("email", "")
        full_name = profile.get("full_name") or getattr(user, "display_name", None) or (email.split("@")[0] if email else "Student")
        fields = (str(full_name), str(email), str(uid))
        if needle and not any(needle in field.casefold() for field in fields):
            continue
        students.append({
            "student_id": uid,
            "full_name": str(full_name)[:80],
            "email": str(email),
            "created_at": _timestamp(profile.get("created_at") or getattr(user, "user_metadata", None) and getattr(user.user_metadata, "creation_timestamp", None)),
            "status": "deactivated" if getattr(user, "disabled", False) else "active",
        })

    students.sort(key=lambda item: (item["full_name"].casefold(), item["student_id"]))
    page = students[cursor:cursor + page_size]
    next_cursor = cursor + page_size if cursor + page_size < len(students) else None
    return {"students": page, "next_cursor": next_cursor, "total": len(students)}


def update_student_profile(db, uid, full_name, user_getter, user_updater):
    try:
        user = user_getter(uid)
    except Exception as problem:
        if type(problem).__name__ in {"UserNotFoundError", "KeyError"}:
            raise ApiError(404, "Student account not found.") from problem
        raise
    if (getattr(user, "custom_claims", None) or {}).get("admin") is True:
        raise ApiError(404, "Student account not found.")
    user_updater(uid, display_name=full_name)
    ref = db.collection("students").document(uid)
    snap = ref.get()
    profile = snap.to_dict() or {}
    profile.update({"student_id": uid, "full_name": full_name})
    if not profile.get("email"):
        profile["email"] = getattr(user, "email", "") or ""
    if not profile.get("created_at"):
        profile["created_at"] = _timestamp(getattr(getattr(user, "user_metadata", None), "creation_timestamp", None))
    ref.set(profile)
    return {"student_id": uid, "full_name": full_name,
            "email": getattr(user, "email", None) or profile["email"]}


def deactivate_student(uid, actor_uid, user_getter, user_updater, token_revoker):
    if uid == actor_uid:
        raise ApiError(409, "You cannot deactivate your own administrator account.")
    try:
        user = user_getter(uid)
    except Exception as problem:
        if type(problem).__name__ in {"UserNotFoundError", "KeyError"}:
            raise ApiError(404, "Student account not found.") from problem
        raise
    if (getattr(user, "custom_claims", None) or {}).get("admin") is True:
        raise ApiError(404, "Student account not found.")
    if getattr(user, "disabled", False):
        return {"student_id": uid, "status": "deactivated", "_changed": False,
                "email": getattr(user, "email", None) or ""}
    user_updater(uid, disabled=True)
    token_revoker(uid)
    return {"student_id": uid, "status": "deactivated", "_changed": True,
            "email": getattr(user, "email", None) or ""}
