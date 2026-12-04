"""Tests for the scheduled email delivery adapter; reminder eligibility mirrors the existing page."""
import pathlib
import sys
from types import SimpleNamespace
from datetime import date

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from base import ApiTestCase, TODAY


class DeadlineReminderDeliveryTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.app.config["REMINDER_EMAIL_SECRET"] = "test-secret-value-that-is-long-enough-123"
        self.app.extensions["taim_auth_user_lister"] = self.fake_auth_users

    def fake_auth_users(self):
        users = []
        for path, profile in self.db.store.items():
            if len(path) == 2 and path[0] == "students":
                uid = path[1]
                users.append(SimpleNamespace(uid=uid, email=profile.get("email"), display_name=profile.get("full_name"),
                                             custom_claims={}, disabled=False))
        return users

    def internal(self, payload, secret="test-secret-value-that-is-long-enough-123"):
        headers = {"X-TAIM-REMINDER-SECRET": secret} if secret else {}
        return self.client.post("/api/internal/reminders/deadline-email", json=payload, headers=headers)

    def student_doc(self, uid="alice", **changes):
        path = ("students", uid)
        current = self.db.store.get(path, {
            "student_id": uid, "full_name": uid.title(), "email": f"{uid}@example.com",
            "lead_days": 2,
            "reminder_prefs": {"deadline": True, "dailySummary": True, "progressCheckin": False, "quietHours": True},
        })
        current.update(changes)
        self.db.store[path] = current

    def test_requires_long_configured_secret(self):
        self.assertEqual(self.internal({"action": "fetch"}, secret="wrong").status_code, 401)
        self.assertEqual(self.client.post("/api/internal/reminders/deadline-email", json={"action": "fetch"}).status_code, 401)

    def test_fetch_returns_open_tasks_within_existing_lead_days_including_overdue(self):
        self.student_doc()
        self.add_task(deadline=(TODAY.replace(day=TODAY.day - 1)).isoformat(), title="Overdue task")
        self.add_task(deadline=TODAY.isoformat(), title="Today task")
        self.add_task(deadline=date(2026, 11, 18).isoformat(), title="Inside lead time")
        self.add_task(deadline=date(2026, 11, 19).isoformat(), title="Outside lead time")
        batch = self.internal({"action": "fetch"})
        self.assertEqual(batch.status_code, 200, batch.get_json())
        titles = [item["task_title"] for item in batch.get_json()["reminders"]]
        self.assertEqual(set(titles), {"Overdue task", "Today task", "Inside lead time"})

    def test_disabled_preference_and_completed_tasks_are_not_emailed(self):
        self.student_doc(reminder_prefs={"deadline": False})
        self.add_task(deadline=TODAY.isoformat(), title="Disabled reminder")
        self.student_doc("bob", reminder_prefs={"deadline": True})
        task = self.add_task(user="bob", deadline=TODAY.isoformat(), title="Completed task")
        self.call("POST", f"/api/tasks/{task['task_id']}/complete", user="bob")
        batch = self.internal({"action": "fetch"})
        self.assertEqual(batch.get_json()["reminders"], [])

    def test_fetch_claims_once_and_sent_ack_prevents_duplicate(self):
        self.student_doc()
        self.add_task(deadline=TODAY.isoformat(), title="Only once")
        first = self.internal({"action": "fetch"}).get_json()["reminders"]
        self.assertEqual(len(first), 1)
        self.assertEqual(self.internal({"action": "fetch"}).get_json()["reminders"], [])
        ack = self.internal({"action": "sent", "delivery_id": first[0]["delivery_id"], "scheduled_date": first[0]["scheduled_date"]})
        self.assertEqual(ack.status_code, 200)
        self.assertEqual(self.internal({"action": "fetch"}).get_json()["reminders"], [])

    def test_failed_ack_allows_retry(self):
        self.student_doc()
        self.add_task(deadline=TODAY.isoformat(), title="Retry me")
        first = self.internal({"action": "fetch"}).get_json()["reminders"][0]
        self.assertEqual(self.internal({"action": "failed", "delivery_id": first["delivery_id"], "scheduled_date": first["scheduled_date"]}).status_code, 200)
        retry = self.internal({"action": "fetch"}).get_json()["reminders"]
        self.assertEqual(len(retry), 1)
        self.assertEqual(retry[0]["delivery_id"], first["delivery_id"])

    def test_v2_gate_still_protects_the_internal_delivery_endpoint(self):
        self.app.config["ENABLE_V2"] = False
        response = self.internal({"action": "fetch"})
        self.assertEqual(response.status_code, 503)

    def test_missing_or_malformed_student_email_is_skipped(self):
        self.student_doc(email="not-an-email")
        self.add_task(deadline=TODAY.isoformat(), title="No recipient")
        response = self.internal({"action": "fetch"})
        self.assertEqual(response.get_json()["reminders"], [])

    def test_disabled_and_admin_firebase_accounts_are_skipped(self):
        self.student_doc("alice")
        self.add_task(deadline=TODAY.isoformat(), title="Disabled account task")
        self.student_doc("admin")
        self.db.collection("tasks").document("admin-task").set({
            "student_id": "admin", "title": "Admin task", "deadline": TODAY.isoformat(), "status": "not_started"
        })
        original = self.app.extensions["taim_auth_user_lister"]
        def users():
            records = original()
            for user in records:
                if user.uid == "alice":
                    user.disabled = True
                if user.uid == "admin":
                    user.custom_claims = {"admin": True}
            return records
        self.app.extensions["taim_auth_user_lister"] = users
        self.assertEqual(self.internal({"action": "fetch"}).get_json()["reminders"], [])


    def test_test_mode_only_selects_configured_student_and_overrides_recipient(self):
        self.student_doc("alice", email="alice-real@example.com")
        self.student_doc("bob", email="bob-real@example.com")
        self.add_task(user="alice", deadline=TODAY.isoformat(), title="Alice test task")
        self.add_task(user="bob", deadline=TODAY.isoformat(), title="Bob must not be selected")
        self.app.config["REMINDER_TEST_MODE"] = True
        self.app.config["REMINDER_TEST_STUDENT_UID"] = "alice"
        self.app.config["REMINDER_TEST_RECIPIENT"] = "my-test@gmail.com"
        response = self.internal({"action": "fetch"})
        self.assertEqual(response.status_code, 200, response.get_json())
        reminders = response.get_json()["reminders"]
        self.assertEqual(len(reminders), 1)
        self.assertEqual(reminders[0]["task_title"], "Alice test task")
        self.assertEqual(reminders[0]["email"], "my-test@gmail.com")
        self.assertNotIn("bob", [item.get("student_id") for item in reminders])

    def test_test_mode_missing_uid_or_invalid_recipient_fails_closed(self):
        self.app.config["REMINDER_TEST_MODE"] = True
        self.app.config["REMINDER_TEST_STUDENT_UID"] = ""
        self.app.config["REMINDER_TEST_RECIPIENT"] = "my-test@gmail.com"
        self.assertEqual(self.internal({"action": "fetch"}).status_code, 503)
        self.app.config["REMINDER_TEST_STUDENT_UID"] = "alice"
        self.app.config["REMINDER_TEST_RECIPIENT"] = "not-an-email"
        self.assertEqual(self.internal({"action": "fetch"}).status_code, 503)

    def test_test_mode_disabled_preserves_normal_multi_student_selection(self):
        self.student_doc("alice")
        self.student_doc("bob")
        self.add_task(user="alice", deadline=TODAY.isoformat(), title="Alice task")
        self.add_task(user="bob", deadline=TODAY.isoformat(), title="Bob task")
        response = self.internal({"action": "fetch"})
        self.assertEqual(response.status_code, 200, response.get_json())
        self.assertEqual({item["task_title"] for item in response.get_json()["reminders"]},
                         {"Alice task", "Bob task"})

    def test_invalid_actions_and_payloads_are_rejected(self):
        self.assertEqual(self.internal({"action": "unknown"}).status_code, 422)
        self.assertEqual(self.internal({"action": "fetch", "limit": 51}).status_code, 422)
        self.assertEqual(self.internal({"action": "sent", "delivery_id": "bad", "scheduled_date": TODAY.isoformat()}).status_code, 409)
