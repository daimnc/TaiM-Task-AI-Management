"""All /api routes except /api/health (which stays in app.py). Every route here requires a verified Firebase token.

The student is always g.uid (from the verified token). No route reads a student id from the URL, query or body.
Routes that use the students/subjects/tasks data are also behind the TAIM_ENABLE_V2 gate (default: off).
"""
from functools import wraps
import hmac
import re

from flask import Blueprint, current_app, g, jsonify, request

import ai_provider
import academic_analytics
import activity_logs
import assistant_ai
import dates
import deadline_reminders
import fallback_ai
import insights
import insights_ai
import planner_assist
import planner_assist_ai
import store
import student_management
from errors import ApiError
from progress import build_progress
from security import require_admin, require_auth, require_student
from validation import (CHAT_RULES, INSIGHTS_RULES, PLAN_RULES, PLANNER_ASSIST_RULES, REMINDER_RULES, SETTINGS_RULES, SUBJECT_RULES, TASK_CREATE_FORBIDDEN,
                        TASK_RULES, TASK_UPDATE_FORBIDDEN, TASK_UPDATE_RULES, read_json_object, reject_fields,
                        validate, validate_subtask_batch)

api = Blueprint("api", __name__, url_prefix="/api")


def _db():
    return current_app.extensions["taim_db"]


def require_v2(view):
    """Use AFTER @require_auth. While the gate is off (the default) the new data routes answer 503, so the app can
    never touch the new collections before the legacy data has been migrated and verified."""
    @wraps(view)
    def wrapper(*args, **kwargs):
        if not current_app.config.get("ENABLE_V2"):
            raise ApiError(503, "The new data layout is not enabled yet. Migration must be completed and verified first.")
        return view(*args, **kwargs)
    return wrapper


def _or_404(value, what):
    if value is None:
        raise ApiError(404, f"{what} not found.")
    return value


# ---- Subjects ----
@api.get("/subjects")
@require_auth
@require_student
@require_v2
def list_subjects():
    return jsonify(store.list_subjects(_db(), g.uid))


@api.post("/subjects")
@require_auth
@require_student
@require_v2
def create_subject():
    fields = validate(read_json_object(), SUBJECT_RULES)
    store.ensure_student(_db(), g.uid, g.user_claims)
    return jsonify(store.create_subject(_db(), g.uid, fields)), 201


@api.patch("/subjects/<subject_id>")
@require_auth
@require_student
@require_v2
def rename_subject(subject_id):
    fields = validate(read_json_object(), SUBJECT_RULES, partial=True)
    return jsonify(_or_404(store.rename_subject(_db(), g.uid, subject_id, fields), "Subject"))


@api.delete("/subjects/<subject_id>")
@require_auth
@require_student
@require_v2
def delete_subject(subject_id):
    _or_404(store.delete_subject(_db(), g.uid, subject_id) or None, "Subject")
    return "", 204


# ---- Tasks ----
@api.get("/tasks")
@require_auth
@require_student
@require_v2
def list_tasks():
    return jsonify(store.list_tasks(_db(), g.uid))


@api.get("/tasks/page")
@require_auth
@require_student
@require_v2
def list_task_page():
    unknown = set(request.args.keys()) - {"page_size", "cursor"}
    if unknown:
        raise ApiError(422, "Only page_size and cursor query parameters are supported.")
    raw_size = request.args.get("page_size", str(store.TASK_PAGE_DEFAULT))
    if not raw_size.isascii() or not raw_size.isdecimal():
        message = f"must be a whole number from 1 to {store.TASK_PAGE_MAX}."
        raise ApiError(422, f"page_size: {message}", errors={"page_size": message})
    return jsonify(store.list_task_page(_db(), g.uid, int(raw_size), request.args.get("cursor")))


@api.post("/tasks")
@require_auth
@require_student
@require_v2
def create_task():
    body = read_json_object()
    reject_fields(body, TASK_CREATE_FORBIDDEN)
    fields = validate(body, TASK_RULES)
    store.ensure_student(_db(), g.uid, g.user_claims)
    return jsonify(store.create_task(_db(), g.uid, fields)), 201


@api.patch("/tasks/<task_id>")
@require_auth
@require_student
@require_v2
def update_task(task_id):
    body = read_json_object()
    reject_fields(body, TASK_UPDATE_FORBIDDEN)
    fields = validate(body, TASK_UPDATE_RULES, partial=True)
    return jsonify(_or_404(store.update_task(_db(), g.uid, task_id, fields), "Task"))


@api.post("/tasks/<task_id>/start")
@require_auth
@require_student
@require_v2
def start_task(task_id):
    return jsonify(_or_404(store.start_task(_db(), g.uid, task_id), "Task"))


@api.post("/tasks/<task_id>/complete")
@require_auth
@require_student
@require_v2
def complete_task(task_id):
    return jsonify(_or_404(store.complete_task(_db(), g.uid, task_id, dates.today()), "Task"))


@api.post("/tasks/<task_id>/reopen")
@require_auth
@require_student
@require_v2
def reopen_task(task_id):
    return jsonify(_or_404(store.reopen_task(_db(), g.uid, task_id), "Task"))


@api.delete("/tasks/<task_id>")
@require_auth
@require_student
@require_v2
def delete_task(task_id):
    _or_404(store.delete_task(_db(), g.uid, task_id) or None, "Task")
    return "", 204


# ---- Subtasks (embedded in the parent task; every route answers with the updated PARENT task) ----
@api.post("/tasks/<task_id>/subtasks")
@require_auth
@require_student
@require_v2
def add_subtasks(task_id):
    items = validate_subtask_batch(read_json_object())  # the whole batch is checked before anything is saved
    return jsonify(_or_404(store.add_subtasks(_db(), g.uid, task_id, items, dates.today()), "Task")), 201


@api.post("/tasks/<task_id>/subtasks/<subtask_id>/complete")
@require_auth
@require_student
@require_v2
def complete_subtask(task_id, subtask_id):
    return jsonify(_or_404(store.complete_subtask(_db(), g.uid, task_id, subtask_id, dates.today()), "Task"))


@api.post("/tasks/<task_id>/subtasks/<subtask_id>/reopen")
@require_auth
@require_student
@require_v2
def reopen_subtask(task_id, subtask_id):
    return jsonify(_or_404(store.reopen_subtask(_db(), g.uid, task_id, subtask_id, dates.today()), "Task"))


@api.delete("/tasks/<task_id>/subtasks/<subtask_id>")
@require_auth
@require_student
@require_v2
def delete_subtask(task_id, subtask_id):
    return jsonify(_or_404(store.delete_subtask(_db(), g.uid, task_id, subtask_id, dates.today()), "Task"))


# ---- Settings (stored on the student document) ----
def _settings_view(student):
    return {"full_name": student["full_name"], "leadDays": student["lead_days"],
            "sessionMinutes": student["session_minutes"]}


@api.get("/settings")
@require_auth
@require_student
@require_v2
def get_settings():
    return jsonify(_settings_view(store.get_student(_db(), g.uid, g.user_claims)))


@api.put("/settings")
@require_auth
@require_student
@require_v2
def put_settings():
    changes = validate(read_json_object(), SETTINGS_RULES, partial=True)
    stored = {"full_name": changes.get("full_name"), "lead_days": changes.get("leadDays"),
              "session_minutes": changes.get("sessionMinutes")}
    stored = {key: value for key, value in stored.items() if value is not None}
    return jsonify(_settings_view(store.update_student(_db(), g.uid, g.user_claims, changes=stored)))


# ---- Internal deadline-email delivery (called only by the configured Apps Script) ----
@api.post("/internal/reminders/deadline-email")
def deadline_email_delivery():
    configured_secret = current_app.config.get("REMINDER_EMAIL_SECRET", "")
    supplied_secret = request.headers.get("X-TAIM-REMINDER-SECRET", "")
    if (not isinstance(configured_secret, str) or len(configured_secret) < 32 or not supplied_secret
            or not hmac.compare_digest(configured_secret.encode("utf-8"), supplied_secret.encode("utf-8"))):
        raise ApiError(401, "Unauthorized.")
    if not current_app.config.get("ENABLE_V2"):
        raise ApiError(503, "The new data layout is not enabled yet.")
    if _db() is None:
        raise ApiError(503, "The server is not connected to Firebase.")
    test_mode = current_app.config.get("REMINDER_TEST_MODE", False)
    test_student_uid = current_app.config.get("REMINDER_TEST_STUDENT_UID", "")
    test_recipient = current_app.config.get("REMINDER_TEST_RECIPIENT", "")
    if test_mode and (not isinstance(test_student_uid, str) or not test_student_uid.strip()
                      or not isinstance(test_recipient, str)
                      or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", test_recipient.strip())):
        raise ApiError(503, "Reminder test mode is enabled but its test student UID or recipient is invalid.")
    body = read_json_object()
    action = body.get("action")
    if action == "fetch":
        if set(body) - {"action", "limit"}:
            raise ApiError(422, "Only action and limit are accepted.")
        limit = body.get("limit", deadline_reminders.MAX_BATCH)
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= deadline_reminders.MAX_BATCH:
            raise ApiError(422, "limit: must be a whole number from 1 to 50.")
        return jsonify({"reminders": deadline_reminders.prepare_deadline_batch(
            _db(), dates.today(), limit, current_app.extensions.get("taim_auth_user_lister"),
            test_student_uid=test_student_uid if test_mode else None,
            test_recipient=test_recipient if test_mode else None)})
    if action in ("sent", "failed"):
        if set(body) != {"action", "delivery_id", "scheduled_date"}:
            raise ApiError(422, "Only action, delivery_id and scheduled_date are accepted.")
        if not deadline_reminders.update_delivery(_db(), body.get("delivery_id"), action, body.get("scheduled_date")):
            raise ApiError(409, "Delivery record was not found or is no longer claimable.")
        return jsonify({"status": action})
    raise ApiError(422, "action: must be fetch, sent, or failed.")


# ---- Reminder preferences (stored on the student document) ----
@api.get("/reminders/preferences")
@require_auth
@require_student
@require_v2
def get_reminder_preferences():
    return jsonify(store.get_student(_db(), g.uid, g.user_claims)["reminder_prefs"])


@api.put("/reminders/preferences")
@require_auth
@require_student
@require_v2
def put_reminder_preferences():
    changes = validate(read_json_object(), REMINDER_RULES, partial=True)
    student = store.update_student(_db(), g.uid, g.user_claims, reminder_changes=changes)
    return jsonify(student["reminder_prefs"])


# ---- Dashboard data ----
@api.get("/dashboard")
@require_auth
@require_student
@require_v2
def get_dashboard_data():
    """Return dashboard tasks and progress calculated from one owned-task retrieval."""
    task_docs = store.list_task_docs(_db(), g.uid)
    return jsonify({
        "tasks": [store.public_task(data) for _task_id, data in task_docs],
        "progress": build_progress(task_docs, dates.today()),
    })



# ---- Activity logging and administrator audit history ----
def _auth_metadata_millis(user, field):
    value = getattr(getattr(user, "user_metadata", None), field, None)
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return int(value)
    return None


@api.post("/activity/session")
@require_auth
@require_v2
def post_session_activity():
    """Record a verified login; registration is recorded only when Firebase metadata confirms it."""
    body = read_json_object()
    unknown = set(body) - {"intent"}
    if unknown:
        raise ApiError(422, "Only the intent field is accepted.")
    intent = body.get("intent", "login")
    if intent not in {"login", "registration"}:
        raise ApiError(422, "intent: must be login or registration.")

    auth_time = g.user_claims.get("auth_time")
    if isinstance(auth_time, bool) or not isinstance(auth_time, (int, float)) or auth_time <= 0:
        raise ApiError(401, "The authenticated session does not contain a valid sign-in time.")

    try:
        user = current_app.extensions["taim_auth_user_getter"](g.uid)
    except Exception as problem:
        current_app.logger.warning("Could not retrieve Firebase user metadata for activity logging (%s).", type(problem).__name__)
        raise ApiError(503, "Could not verify account metadata for activity logging. Please try again.")

    if getattr(user, "disabled", False):
        raise ApiError(403, "This account is disabled.")
    role = "admin" if g.user_claims.get("admin") is True else "student"
    email = getattr(user, "email", None) or g.user_claims.get("email", "") or ""
    from datetime import datetime, timezone
    login_time = datetime.fromtimestamp(float(auth_time), tz=timezone.utc)

    try:
        login_created = activity_logs.record_event(
            _db(), event_type="user_login", actor_uid=g.uid, actor_role=role, actor_email=email,
            target_uid=g.uid, target_email=email, description="Successful account login", timestamp=login_time,
        )
        registration_confirmed = False
        if role == "student":
            created_ms = _auth_metadata_millis(user, "creation_timestamp")
            # Firebase account creation and the signed auth_time must be close. This detects
            # first-time Google sign-ins too, without trusting the browser's event label.
            if created_ms is not None and abs((created_ms / 1000) - float(auth_time)) <= 600:
                activity_logs.record_event(
                    _db(), event_type="account_registered", actor_uid=g.uid, actor_role=role,
                    actor_email=email, target_uid=g.uid, target_email=email,
                    description="New student account registered",
                    timestamp=datetime.fromtimestamp(created_ms / 1000, tz=timezone.utc),
                )
                registration_confirmed = True
    except Exception as problem:
        current_app.logger.error("Activity event write failed (%s).", type(problem).__name__)
        raise ApiError(503, "Authentication succeeded, but its activity record could not be saved. Please try again later.")

    return jsonify({"login_recorded": True, "login_created": login_created,
                    "registration_recorded": registration_confirmed})


# ---- Admin dashboard (system-wide, admin custom claim required) ----
@api.get("/admin/dashboard")
@require_auth
@require_admin
@require_v2
def get_admin_dashboard():
    """System-wide counts. Active users means a non-disabled account signed in within 30 days."""
    from admin_dashboard import build_admin_dashboard
    user_lister = current_app.extensions["taim_auth_user_lister"]
    return jsonify(build_admin_dashboard(_db(), user_lister(), dates.today()))


@api.get("/admin/analytics")
@require_auth
@require_admin
@require_v2
def get_admin_academic_analytics():
    """System-wide academic analytics derived from existing student and task records."""
    return jsonify(academic_analytics.build_academic_analytics(
        _db(), current_app.extensions["taim_auth_user_lister"], dates.today()
    ))


# ---- Student management (administrator only) ----
@api.get("/admin/students")
@require_auth
@require_admin
@require_v2
def get_admin_students():
    unknown = set(request.args.keys()) - {"search", "page_size", "cursor"}
    if unknown:
        raise ApiError(422, "Only search, page_size and cursor query parameters are supported.")
    raw_size = request.args.get("page_size", "25")
    raw_cursor = request.args.get("cursor", "0")
    if not raw_size.isascii() or not raw_size.isdecimal():
        raise ApiError(422, "page_size: must be a whole number.")
    if not raw_cursor.isascii() or not raw_cursor.isdecimal():
        raise ApiError(422, "cursor: must be a non-negative whole number.")
    return jsonify(student_management.list_students(
        _db(), current_app.extensions["taim_auth_user_lister"],
        request.args.get("search", ""), int(raw_size), int(raw_cursor)
    ))


@api.patch("/admin/students/<student_id>")
@require_auth
@require_admin
@require_v2
def patch_admin_student(student_id):
    body = read_json_object()
    unknown = set(body) - {"full_name"}
    if unknown:
        raise ApiError(422, "Only the full_name profile field can be edited.")
    fields = validate(body, {"full_name": (lambda value: _student_name(value), True, None)})
    result = student_management.update_student_profile(
        _db(), student_id, fields["full_name"],
        current_app.extensions["taim_auth_user_getter"],
        current_app.extensions["taim_auth_user_updater"],
    )
    try:
        activity_logs.record_event(
            _db(), event_type="student_updated", actor_uid=g.uid, actor_role="admin",
            actor_email=g.user_claims.get("email", ""), target_uid=result["student_id"],
            target_email=result.get("email", ""), description="Student profile updated", stable=False,
        )
    except Exception as problem:
        current_app.logger.error("Student profile update succeeded but audit logging failed (%s).", type(problem).__name__)
        raise ApiError(503, "Student profile was updated, but its activity record could not be saved. Contact an administrator.")
    return jsonify(result)


def _student_name(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("must be non-empty text.")
    value = value.strip()
    if len(value) > 80:
        raise ValueError("must be 80 characters or fewer.")
    return value


@api.post("/admin/students/<student_id>/deactivate")
@require_auth
@require_admin
@require_v2
def post_deactivate_student(student_id):
    result = student_management.deactivate_student(
        student_id, g.uid,
        current_app.extensions["taim_auth_user_getter"],
        current_app.extensions["taim_auth_user_updater"],
        current_app.extensions["taim_auth_token_revoker"],
    )
    changed = result.pop("_changed", False)
    if changed:
        try:
            activity_logs.record_event(
                _db(), event_type="student_deactivated", actor_uid=g.uid, actor_role="admin",
                actor_email=g.user_claims.get("email", ""), target_uid=result["student_id"],
                target_email=result.get("email", ""), description="Student account deactivated", stable=False,
            )
        except Exception as problem:
            current_app.logger.error("Student deactivation succeeded but audit logging failed (%s).", type(problem).__name__)
            raise ApiError(503, "Student account was deactivated, but its activity record could not be saved. Contact an administrator.")
    result.pop("email", None)
    return jsonify(result)


@api.get("/admin/activity-logs")
@require_auth
@require_admin
@require_v2
def get_admin_activity_logs():
    allowed = {"event_type", "search", "start_date", "end_date", "page_size", "cursor"}
    unknown = set(request.args.keys()) - allowed
    if unknown:
        raise ApiError(422, "Unsupported activity log query parameter.")
    raw_size = request.args.get("page_size", str(activity_logs.PAGE_SIZE_DEFAULT))
    if not raw_size.isascii() or not raw_size.isdecimal():
        raise ApiError(422, "page_size: must be a whole number.")
    return jsonify(activity_logs.list_events(
        _db(), event_type=request.args.get("event_type", ""), search=request.args.get("search", ""),
        start_date=request.args.get("start_date", ""), end_date=request.args.get("end_date", ""),
        page_size=int(raw_size), cursor=request.args.get("cursor", ""),
    ))

# ---- Progress ----
@api.get("/progress")
@require_auth
@require_student
@require_v2
def get_progress():
    return jsonify(build_progress(store.list_task_docs(_db(), g.uid), dates.today()))


# ---- AI endpoints (Groq/Gemini only with consent and configuration; otherwise the deterministic template) ----
def _plan_with_ai(fields, today):
    """(response, None) when Groq or Gemini produced valid steps, otherwise a template reason.
    Nothing is saved here: the student reviews suggestions and adds them as subtasks themselves."""
    if fields["aiConsent"] is not True:
        return None, ai_provider.fallback_notice("consent")
    provider = current_app.extensions.get("taim_ai")
    if provider is None:
        return None, ai_provider.fallback_notice("not_configured")
    allowed, wait = current_app.extensions["taim_ai_limiter"].allow(g.uid)  # one allowance per real plan request
    if not allowed:
        return None, ai_provider.fallback_notice("rate_limited", wait)
    try:
        result = provider.generate_steps(fields["title"], fields["requirements"], fields["deadline"], fields["hoursPerDay"])
        if isinstance(result, ai_provider.ProviderResult):
            raw, source = result.steps, result.source
        else:  # backwards-compatible with injected test providers
            raw, source = result, getattr(provider, "source", ai_provider.SOURCE)
        steps = ai_provider.sanitize_steps(raw)
        return ai_provider.build_ai_response(steps, fields["deadline"], today, source), None
    except ai_provider.ProviderError as problem:
        reason = problem.reason
    except Exception as problem:  # never turn an AI problem into a 500; log only the type, never task text or the key
        reason = type(problem).__name__
    current_app.logger.warning("AI plan fell back to the template (%s).", reason)
    return None, ai_provider.fallback_notice(reason)


@api.post("/ai/plan")
@require_auth
@require_student
def ai_plan():
    # Reads no stored data, so it is not behind the data-layout gate.
    fields = validate(read_json_object(), PLAN_RULES)
    today = dates.today()
    response, reason = _plan_with_ai(fields, today)
    if response is None:
        response = fallback_ai.build_plan(fields["title"], fields["deadline"], fields["hoursPerDay"], today, reason)
    return jsonify(response)


@api.post("/ai/chat")
@require_auth
@require_student
@require_v2
def ai_chat():
    fields = validate(read_json_object(), CHAT_RULES)
    today = dates.today()
    task_records = store.list_task_docs(_db(), g.uid)
    tasks = [data for _task_id, data in task_records]
    subjects = store.list_subjects(_db(), g.uid)
    anonymizer = current_app.extensions["taim_assistant_anonymizer"]
    mappings = anonymizer.mappings(g.uid, task_records, subjects)
    provider = current_app.extensions.get("taim_ai")
    response = None
    notice = None

    if fields["aiConsent"] is True and provider is not None:
        allowed, wait = current_app.extensions["taim_assistant_limiter"].allow(g.uid)
        if not allowed:
            raise ApiError(429, f"AI request limit reached. Try again in about {wait} seconds.",
                           headers={"Retry-After": str(wait), "Cache-Control": "no-store"})
        try:
            response = assistant_ai.generate_reply(
                provider, fields["message"], fields["history"], tasks, subjects, today,
                current_app.logger, mappings=mappings)
        except ai_provider.ProviderError as problem:
            notice = ai_provider.fallback_notice(problem.reason)
        except Exception as problem:
            current_app.logger.warning("AI Assistant fell back (%s).", type(problem).__name__)
            notice = ai_provider.fallback_notice("unavailable")
    elif fields["aiConsent"] is True:
        notice = ai_provider.fallback_notice("not_configured")
    else:
        notice = "AI was not used because consent was not given. Your reply is generated by TAiM's rule-based assistant."

    if response is None:
        response = fallback_ai.build_reply(fields["message"], tasks, today)
        response.update({"mock": False, "aiGenerated": False, "source": "rule-based"})
        response["notice"] = notice or "A rule-based reply was used because AI was unavailable."
    result = jsonify(response)
    result.headers["Cache-Control"] = "no-store"
    return result


@api.post("/ai/insights")
@require_auth
@require_student
@require_v2
def ai_insights():
    """Phase 4.2. Facts are calculated here from the student's own tasks. Only with aiConsent: true and a configured
    provider are anonymised numbers sent to Groq/Gemini; otherwise rule-based text is returned. Nothing is saved."""
    fields = validate(read_json_object(), INSIGHTS_RULES)
    facts = insights.build_facts(store.list_task_docs(_db(), g.uid), store.list_subjects(_db(), g.uid), dates.today())
    result = insights_ai.build_insights_response(
        facts, fields["aiConsent"], current_app.extensions.get("taim_ai"),
        current_app.extensions["taim_insights_limiter"], g.uid, current_app.logger)
    response = jsonify(result)
    response.headers["Cache-Control"] = "no-store"
    return response


@api.post("/ai/planner-assist")
@require_auth
@require_student
@require_v2
def ai_planner_assist():
    """Phase 4.3. The schedule, priorities and warnings are calculated here from the student's own tasks (read-only, nothing
    is saved). Only with aiConsent: true and a configured provider is an anonymised summary sent to Groq/Gemini, and the AI
    can only reword the coaching text."""
    fields = validate(read_json_object(), PLANNER_ASSIST_RULES)
    student = store.get_student(_db(), g.uid, g.user_claims)
    plan = planner_assist.build_plan_assist(store.list_task_docs(_db(), g.uid), store.list_subjects(_db(), g.uid), student,
                                            dates.today(), fields["hoursPerDay"], fields["horizonDays"])
    result = planner_assist_ai.build_planner_assist_response(
        plan, fields["aiConsent"], current_app.extensions.get("taim_ai"),
        current_app.extensions["taim_planner_limiter"], g.uid, current_app.logger)
    response = jsonify(result)
    response.headers["Cache-Control"] = "no-store"
    return response
