"""Append-only activity records for administrator review.

All actor identity fields are supplied by verified backend context. Timestamps are
created by the backend; the browser never chooses an actor UID or event timestamp.
"""
import base64
import hashlib
import json
import secrets
from datetime import datetime, timezone

from errors import ApiError

COLLECTION = "activity_logs"
PAGE_SIZE_DEFAULT = 25
PAGE_SIZE_MAX = 100
SCAN_SIZE = 100
MAX_SCAN_PER_REQUEST = 500
EVENT_TYPES = {"user_login", "account_registered", "student_updated", "student_deactivated"}


def _utc(value=None):
    if value is None:
        return datetime.now(timezone.utc)
    if isinstance(value, datetime):
        return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)
    return datetime.fromtimestamp(float(value), tz=timezone.utc)


def _iso(value):
    return _utc(value).isoformat().replace("+00:00", "Z")


def _event_id(event_type, actor_uid, timestamp, stable=True):
    millis = int(_utc(timestamp).timestamp() * 1000)
    identity = f"{event_type}\x1f{actor_uid}\x1f{millis}" if stable else secrets.token_hex(16)
    digest = hashlib.sha256(identity.encode("utf-8")).hexdigest()[:24]
    return f"{millis:013d}_{digest}"


def record_event(db, *, event_type, actor_uid, actor_role, actor_email="", target_uid="", target_email="",
                 description="", timestamp=None, stable=True):
    if event_type not in EVENT_TYPES:
        raise ValueError("Unsupported activity event type.")
    occurred_at = _utc(timestamp)
    event_id = _event_id(event_type, actor_uid, occurred_at, stable=stable)
    record = {
        "event_id": event_id,
        "event_type": event_type,
        "actor_uid": str(actor_uid),
        "actor_role": "admin" if actor_role == "admin" else "student",
        "actor_email": str(actor_email or "")[:254],
        "target_uid": str(target_uid or ""),
        "target_email": str(target_email or "")[:254],
        "description": str(description or "")[:180],
        "timestamp": occurred_at,
    }
    ref = db.collection(COLLECTION).document(event_id)
    try:
        ref.create(record)
        return True
    except Exception:
        # Firestore create() is atomic. Treat an existing deterministic ID as a duplicate,
        # but re-raise unrelated database errors instead of hiding audit-write failures.
        existing = ref.get()
        if existing.exists:
            return False
        raise


def _cursor_encode(event_id):
    return base64.urlsafe_b64encode(event_id.encode("utf-8")).decode("ascii").rstrip("=")


def _cursor_decode(db, cursor):
    if not cursor:
        return None
    if not isinstance(cursor, str) or len(cursor) > 512:
        raise ApiError(422, "cursor: invalid activity cursor.")
    try:
        event_id = base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4)).decode("utf-8")
        if not event_id or len(event_id) > 128 or "/" in event_id:
            raise ValueError
        snapshot = db.collection(COLLECTION).document(event_id).get()
        if not snapshot.exists:
            raise ValueError
        return snapshot
    except (ValueError, UnicodeError):
        raise ApiError(422, "cursor: invalid activity cursor.")


def _parse_date_bound(value, *, end=False):
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    else:
        parsed = parsed.astimezone(timezone.utc)
    if end and len(value) == 10:
        parsed = parsed.replace(hour=23, minute=59, second=59, microsecond=999999)
    return parsed


def list_events(db, *, event_type="", search="", start_date="", end_date="", page_size=PAGE_SIZE_DEFAULT, cursor=""):
    if isinstance(page_size, bool) or not isinstance(page_size, int) or not 1 <= page_size <= PAGE_SIZE_MAX:
        raise ApiError(422, f"page_size: must be a whole number from 1 to {PAGE_SIZE_MAX}.")
    if event_type and event_type not in EVENT_TYPES:
        raise ApiError(422, "event_type: unsupported activity type.")
    if not isinstance(search, str) or len(search) > 254:
        raise ApiError(422, "search: must be 254 characters or fewer.")
    if bool(start_date) != bool(end_date):
        raise ApiError(422, "Both start_date and end_date are required for date filtering.")

    start = end = None
    if start_date:
        try:
            start = _parse_date_bound(start_date)
            end = _parse_date_bound(end_date, end=True)
            if start > end:
                raise ValueError
        except ValueError:
            raise ApiError(422, "Date filters must be valid dates with start_date no later than end_date.")

    query = db.collection(COLLECTION).order_by("timestamp", direction="DESCENDING")
    if start:
        query = query.where("timestamp", ">=", start).where("timestamp", "<=", end)
    decoded = _cursor_decode(db, cursor)
    if decoded:
        query = query.start_after(decoded)

    # Filtering is performed after a bounded Firestore scan. The cursor tracks the last
    # scanned record, not merely the last visible one, so sparse filters cannot repeat rows.
    # A hard per-request scan cap prevents a broad search from reading an unbounded history.
    needle = search.strip().casefold()
    found = []
    last_scanned = None
    scanned = 0
    exhausted = False
    batch_size = page_size + 1 if not event_type and not needle else SCAN_SIZE
    while len(found) <= page_size and not exhausted and scanned < MAX_SCAN_PER_REQUEST:
        batch_limit = min(batch_size, MAX_SCAN_PER_REQUEST - scanned)
        batch = list(query.limit(batch_limit).stream())
        if not batch:
            exhausted = True
            break
        scanned += len(batch)
        for snap in batch:
            data = snap.to_dict() or {}
            last_scanned = (data.get("timestamp"), snap.id)
            if event_type and data.get("event_type") != event_type:
                continue
            if needle and needle not in " ".join((data.get("actor_uid", ""), data.get("target_uid", ""),
                                                   data.get("actor_email", ""), data.get("target_email", ""))).casefold():
                continue
            found.append(data)
            if len(found) > page_size:
                break
        if len(batch) < batch_limit or len(found) > page_size:
            exhausted = True
        else:
            _stamp, event_id = last_scanned
            cursor_snapshot = db.collection(COLLECTION).document(event_id).get()
            query = db.collection(COLLECTION).order_by("timestamp", direction="DESCENDING").start_after(cursor_snapshot)
            if start:
                query = query.where("timestamp", ">=", start).where("timestamp", "<=", end)

    has_more = len(found) > page_size
    page = found[:page_size]
    next_cursor = None
    if has_more and page:
        # Point to the last returned item so an extra matching item is not skipped.
        next_cursor = _cursor_encode(page[-1]["event_id"])
    elif not exhausted and last_scanned:
        # The bounded scan found too few matches; continue scanning older records on Next.
        next_cursor = _cursor_encode(last_scanned[1])
    return {
        "activities": [{**item, "timestamp": _iso(item.get("timestamp"))} for item in page],
        "next_cursor": next_cursor,
        "page_size": page_size,
    }
