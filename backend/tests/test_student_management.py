"""Administrator-only student account management tests."""
from types import SimpleNamespace

from base import ApiTestCase


class StudentManagementTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.users = {
            "alice": SimpleNamespace(uid="alice", email="alice@example.com", display_name="Alice",
                disabled=False, custom_claims={}, user_metadata=SimpleNamespace(creation_timestamp=1760000000000)),
            "bob": SimpleNamespace(uid="bob", email="bob@example.com", display_name="Bob",
                disabled=True, custom_claims={}, user_metadata=SimpleNamespace(creation_timestamp=1760000000000)),
            "admin": SimpleNamespace(uid="admin", email="admin@example.com", display_name="Admin",
                disabled=False, custom_claims={"admin": True}, user_metadata=SimpleNamespace(creation_timestamp=1760000000000)),
        }
        self.revoked = []
        self.app.extensions["taim_auth_user_lister"] = lambda: list(self.users.values())
        self.app.extensions["taim_auth_user_getter"] = lambda uid: self.users[uid]
        def update(uid, **changes):
            for key, value in changes.items():
                setattr(self.users[uid], key, value)
            return self.users[uid]
        self.app.extensions["taim_auth_user_updater"] = update
        self.app.extensions["taim_auth_token_revoker"] = lambda uid: self.revoked.append(uid)

    def test_list_excludes_admin_and_returns_limited_profile_projection(self):
        self.db.collection("students").document("alice").set({
            "student_id": "alice", "full_name": "Alice A.", "email": "alice@example.com",
            "created_at": "2026-01-01T00:00:00+00:00", "lead_days": 2,
            "session_minutes": 45, "reminder_prefs": {"deadline": True},
        })
        response = self.call("GET", "/api/admin/students", user="admin")
        self.assertEqual(response.status_code, 200, response.get_json())
        data = response.get_json()
        self.assertEqual(data["total"], 2)
        self.assertEqual({item["student_id"] for item in data["students"]}, {"alice", "bob"})
        self.assertEqual(data["students"][0]["status"], "active")
        self.assertNotIn("reminder_prefs", data["students"][0])
        self.assertNotIn("custom_claims", data["students"][0])

    def test_search_matches_name_email_or_uid(self):
        response = self.call("GET", "/api/admin/students?search=BOB", user="admin")
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item["student_id"] for item in response.get_json()["students"]], ["bob"])

    def test_pagination_and_validation(self):
        response = self.call("GET", "/api/admin/students?page_size=1", user="admin")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.get_json()["students"]), 1)
        self.assertEqual(response.get_json()["next_cursor"], 1)
        self.assertEqual(self.call("GET", "/api/admin/students?page_size=0", user="admin").status_code, 422)
        self.assertEqual(self.call("GET", "/api/admin/students?unknown=x", user="admin").status_code, 422)

    def test_edit_updates_auth_display_name_and_profile(self):
        response = self.call("PATCH", "/api/admin/students/alice", user="admin", json={"full_name": "Alice Updated"})
        self.assertEqual(response.status_code, 200, response.get_json())
        self.assertEqual(self.users["alice"].display_name, "Alice Updated")
        self.assertEqual(self.db.store[("students", "alice")]["full_name"], "Alice Updated")

    def test_edit_rejects_invalid_or_unsupported_fields(self):
        self.assertEqual(self.call("PATCH", "/api/admin/students/alice", user="admin", json={"full_name": " "}).status_code, 422)
        self.assertEqual(self.call("PATCH", "/api/admin/students/alice", user="admin", json={"email": "new@example.com"}).status_code, 422)

    def test_deactivate_disables_auth_account_and_revokes_tokens(self):
        response = self.call("POST", "/api/admin/students/alice/deactivate", user="admin")
        self.assertEqual(response.status_code, 200, response.get_json())
        self.assertTrue(self.users["alice"].disabled)
        self.assertEqual(self.revoked, ["alice"])
        self.assertEqual(response.get_json()["status"], "deactivated")

    def test_cannot_deactivate_self_or_another_admin(self):
        self.assertEqual(self.call("POST", "/api/admin/students/admin/deactivate", user="admin").status_code, 409)
        self.assertEqual(self.call("POST", "/api/admin/students/alice/deactivate", user="admin").status_code, 200)
        self.assertEqual(self.call("POST", "/api/admin/students/admin/deactivate", user="alice").status_code, 403)

    def test_student_cannot_access_management_endpoints(self):
        self.assertEqual(self.call("GET", "/api/admin/students", user="alice").status_code, 403)
        self.assertEqual(self.call("PATCH", "/api/admin/students/bob", user="alice", json={"full_name": "X"}).status_code, 403)

    def test_requires_authentication(self):
        self.assertEqual(self.call("GET", "/api/admin/students", user=None).status_code, 401)
