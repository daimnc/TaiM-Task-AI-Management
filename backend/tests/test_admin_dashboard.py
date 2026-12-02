"""Tests for the admin-only system dashboard."""
from datetime import datetime, timezone
from types import SimpleNamespace

from base import ApiTestCase


class AdminDashboardTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        now = datetime(2026, 11, 16, 12, 0, tzinfo=timezone.utc)
        self.app.extensions["taim_auth_user_lister"] = lambda: [
            SimpleNamespace(disabled=False, user_metadata=SimpleNamespace(last_sign_in_timestamp=now)),
            SimpleNamespace(disabled=False, user_metadata=SimpleNamespace(last_sign_in_timestamp=now.replace(month=10, day=1))),
            SimpleNamespace(disabled=True, user_metadata=SimpleNamespace(last_sign_in_timestamp=now)),
            SimpleNamespace(disabled=False, user_metadata=SimpleNamespace(last_sign_in_timestamp=None)),
            SimpleNamespace(disabled=False, custom_claims={"admin": True},
                            user_metadata=SimpleNamespace(last_sign_in_timestamp=now)),
        ]

    def test_requires_authentication_and_admin_claim(self):
        self.assertEqual(self.call("GET", "/api/admin/dashboard", user=None).status_code, 401)
        self.assertEqual(self.call("GET", "/api/admin/dashboard", user="alice").status_code, 403)

    def test_returns_system_wide_task_and_user_counts(self):
        self.add_task("alice", title="Pending", deadline="2026-11-20")
        self.add_task("bob", title="Overdue", deadline="2026-11-15")
        completed = self.add_task("carol", title="Completed", deadline="2026-11-15")
        self.call("POST", f"/api/tasks/{completed['task_id']}/complete", user="carol")

        response = self.call("GET", "/api/admin/dashboard", user="admin")
        self.assertEqual(response.status_code, 200, response.get_json())
        self.assertEqual(response.get_json(), {
            "total_students": 4, "active_users": 1, "tasks_created": 3,
            "completed_tasks": 1, "pending_tasks": 1, "overdue_tasks": 1,
            "active_user_window_days": 30,
        })

    def test_firebase_list_users_page_is_iterated(self):
        now = datetime(2026, 11, 16, 12, 0, tzinfo=timezone.utc)
        users = [SimpleNamespace(disabled=False, user_metadata=SimpleNamespace(last_sign_in_timestamp=now))]

        class FakeListUsersPage:
            def iterate_all(self):
                return iter(users)

        self.app.extensions["taim_auth_user_lister"] = lambda: FakeListUsersPage()
        response = self.call("GET", "/api/admin/dashboard", user="admin")
        self.assertEqual(response.status_code, 200, response.get_json())
        self.assertEqual(response.get_json()["total_students"], 1)
        self.assertEqual(response.get_json()["active_users"], 1)

    def test_admin_cannot_use_student_endpoints(self):
        response = self.call("GET", "/api/tasks", user="admin")
        self.assertEqual(response.status_code, 403)
        self.assertIn("student accounts only", response.get_json()["detail"].lower())

    def test_v2_gate_still_applies_to_admin_dashboard(self):
        app = self.app
        app.config["ENABLE_V2"] = False
        response = self.call("GET", "/api/admin/dashboard", user="admin")
        self.assertEqual(response.status_code, 503)
