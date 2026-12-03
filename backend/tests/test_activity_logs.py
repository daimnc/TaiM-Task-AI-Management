"""Activity log authentication, integrity, authorization, filtering and pagination tests."""
from datetime import datetime, timezone
from types import SimpleNamespace
import time

from base import ApiTestCase


class ActivityLogsTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        now_ms = int(time.time() * 1000)
        self.auth_time = int(time.time())
        self.users = {
            "alice": SimpleNamespace(uid="alice", email="alice@example.com", display_name="Alice",
                disabled=False, custom_claims={}, user_metadata=SimpleNamespace(creation_timestamp=now_ms - 86400000)),
            "bob": SimpleNamespace(uid="bob", email="bob@example.com", display_name="Bob",
                disabled=False, custom_claims={}, user_metadata=SimpleNamespace(creation_timestamp=now_ms - 86400000)),
            "admin": SimpleNamespace(uid="admin", email="admin@example.com", display_name="Admin",
                disabled=False, custom_claims={"admin": True}, user_metadata=SimpleNamespace(creation_timestamp=now_ms - 86400000)),
        }
        self.revoked = []
        self.app.extensions["taim_auth_user_getter"] = lambda uid: self.users[uid]
        self.app.extensions["taim_auth_user_updater"] = self._update_user
        self.app.extensions["taim_auth_token_revoker"] = lambda uid: self.revoked.append(uid)
        self.app.extensions["taim_token_verifier"] = self._verify

    def _update_user(self, uid, **changes):
        for key, value in changes.items():
            setattr(self.users[uid], key, value)
        return self.users[uid]

    def _verify(self, token):
        uid = token.removeprefix("token-")
        claims = {"uid": uid, "email": f"{uid}@example.com", "auth_time": self.auth_time}
        if uid == "admin":
            claims["admin"] = True
        return claims

    def test_successful_login_is_recorded_and_duplicate_notification_is_idempotent(self):
        body = {"intent": "login"}
        first = self.call("POST", "/api/activity/session", "alice", json=body)
        second = self.call("POST", "/api/activity/session", "alice", json=body)
        self.assertEqual(first.status_code, 200, first.get_json())
        self.assertEqual(second.status_code, 200, second.get_json())
        records = [data for path, data in self.db.store.items() if path[0] == "activity_logs"]
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["event_type"], "user_login")
        self.assertEqual(records[0]["actor_uid"], "alice")
        self.assertEqual(records[0]["actor_role"], "student")
        self.assertNotIn("password", records[0])

    def test_registration_requires_recent_firebase_creation_metadata(self):
        self.users["alice"].user_metadata.creation_timestamp = int(time.time() * 1000)
        response = self.call("POST", "/api/activity/session", "alice", json={"intent": "registration"})
        self.assertEqual(response.status_code, 200, response.get_json())
        types = {data["event_type"] for path, data in self.db.store.items() if path[0] == "activity_logs"}
        self.assertEqual(types, {"user_login", "account_registered"})

        self.users["bob"].user_metadata.creation_timestamp = int(time.time() * 1000)
        self.call("POST", "/api/activity/session", "bob", json={"intent": "login"})
        bob_types = {data["event_type"] for path, data in self.db.store.items()
                     if path[0] == "activity_logs" and data["actor_uid"] == "bob"}
        self.assertEqual(bob_types, {"user_login", "account_registered"})

    def test_session_endpoint_rejects_client_supplied_identity_and_invalid_intent(self):
        self.assertEqual(self.call("POST", "/api/activity/session", "alice",
                                   json={"intent": "login", "actor_uid": "admin"}).status_code, 422)
        self.assertEqual(self.call("POST", "/api/activity/session", "alice",
                                   json={"intent": "made_up"}).status_code, 422)

    def test_session_endpoint_requires_authentication_and_signed_auth_time(self):
        self.assertEqual(self.call("POST", "/api/activity/session", None, json={"intent": "login"}).status_code, 401)
        self.app.extensions["taim_token_verifier"] = lambda token: {"uid": "alice", "email": "alice@example.com"}
        self.assertEqual(self.call("POST", "/api/activity/session", "alice", json={"intent": "login"}).status_code, 401)

    def test_admin_student_edit_and_deactivation_are_recorded(self):
        edited = self.call("PATCH", "/api/admin/students/alice", "admin", json={"full_name": "Alice Updated"})
        self.assertEqual(edited.status_code, 200, edited.get_json())
        deactivated = self.call("POST", "/api/admin/students/bob/deactivate", "admin")
        self.assertEqual(deactivated.status_code, 200, deactivated.get_json())
        types = [data["event_type"] for path, data in self.db.store.items() if path[0] == "activity_logs"]
        self.assertEqual(set(types), {"student_updated", "student_deactivated"})
        for path, data in self.db.store.items():
            if path[0] == "activity_logs":
                self.assertEqual(data["actor_uid"], "admin")
                self.assertEqual(data["actor_role"], "admin")

    def test_repeated_deactivation_does_not_create_duplicate_success_event(self):
        self.assertEqual(self.call("POST", "/api/admin/students/bob/deactivate", "admin").status_code, 200)
        self.assertEqual(self.call("POST", "/api/admin/students/bob/deactivate", "admin").status_code, 200)
        records = [data for path, data in self.db.store.items()
                   if path[0] == "activity_logs" and data["event_type"] == "student_deactivated"]
        self.assertEqual(len(records), 1)

    def test_activity_history_is_admin_only(self):
        self.call("POST", "/api/activity/session", "alice", json={"intent": "login"})
        self.assertEqual(self.call("GET", "/api/admin/activity-logs", "alice").status_code, 403)
        self.assertEqual(self.call("GET", "/api/admin/activity-logs", None).status_code, 401)
        self.assertEqual(self.call("GET", "/api/admin/activity-logs", "admin").status_code, 200)

    def test_activity_filters_and_pagination(self):
        base = datetime(2026, 12, 1, tzinfo=timezone.utc)
        import activity_logs
        for index in range(3):
            activity_logs.record_event(self.db, event_type="user_login", actor_uid=f"user{index}",
                actor_role="student", actor_email=f"user{index}@example.com", timestamp=base.replace(day=index + 1))
        first = self.call("GET", "/api/admin/activity-logs?page_size=2", "admin")
        self.assertEqual(first.status_code, 200, first.get_json())
        self.assertEqual(len(first.get_json()["activities"]), 2)
        self.assertTrue(first.get_json()["next_cursor"])
        cursor = first.get_json()["next_cursor"]
        second = self.call("GET", "/api/admin/activity-logs?page_size=2&cursor=" + cursor, "admin")
        self.assertEqual(second.status_code, 200, second.get_json())
        self.assertEqual(len(second.get_json()["activities"]), 1)
        filtered = self.call("GET", "/api/admin/activity-logs?search=user1%40example.com", "admin")
        self.assertEqual([item["actor_uid"] for item in filtered.get_json()["activities"]], ["user1"])
        dated = self.call("GET", "/api/admin/activity-logs?start_date=2026-12-02&end_date=2026-12-02", "admin")
        self.assertEqual([item["actor_uid"] for item in dated.get_json()["activities"]], ["user1"])

    def test_failed_administrative_operations_do_not_create_success_events(self):
        invalid_edit = self.call("PATCH", "/api/admin/students/alice", "admin", json={"full_name": " "})
        self.assertEqual(invalid_edit.status_code, 422)
        self_deactivation = self.call("POST", "/api/admin/students/admin/deactivate", "admin")
        self.assertEqual(self_deactivation.status_code, 409)
        self.assertFalse(any(path[0] == "activity_logs" for path in self.db.store))

    def test_activity_query_validation(self):
        self.assertEqual(self.call("GET", "/api/admin/activity-logs?page_size=0", "admin").status_code, 422)
        self.assertEqual(self.call("GET", "/api/admin/activity-logs?unknown=x", "admin").status_code, 422)
        self.assertEqual(self.call("GET", "/api/admin/activity-logs?start_date=2026-01-01", "admin").status_code, 422)
