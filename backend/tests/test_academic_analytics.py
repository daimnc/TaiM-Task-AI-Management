"""Administrator-only academic analytics tests."""
from types import SimpleNamespace

from base import ApiTestCase


class AcademicAnalyticsTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.users = [
            SimpleNamespace(uid="alice", email="alice@example.com", display_name="Alice",
                            custom_claims={}, disabled=False),
            SimpleNamespace(uid="bob", email="bob@example.com", display_name="Bob",
                            custom_claims={}, disabled=False),
            SimpleNamespace(uid="admin", email="admin@example.com", display_name="Admin",
                            custom_claims={"admin": True}, disabled=False),
        ]
        self.app.extensions["taim_auth_user_lister"] = lambda: self.users
        self.db.collection("students").document("alice").set({"full_name": "Alice Reyes"})
        self.db.collection("students").document("bob").set({"full_name": "Bob Cruz"})

    def test_requires_authenticated_administrator_and_v2_gate(self):
        self.assertEqual(self.call("GET", "/api/admin/analytics", user=None).status_code, 401)
        self.assertEqual(self.call("GET", "/api/admin/analytics", user="alice").status_code, 403)
        self.app.config["ENABLE_V2"] = False
        self.assertEqual(self.call("GET", "/api/admin/analytics", user="admin").status_code, 503)

    def test_aggregates_completion_overdue_and_productivity_without_counting_admin_as_student(self):
        completed = self.add_task("alice", title="Completed", deadline="2026-11-15")
        completed_doc = self.task_doc(completed["task_id"])
        completed_doc["status"] = "completed"
        completed_doc["progress_pct"] = 100
        completed_doc["completed_on"] = "2026-11-16"
        self.db.collection("tasks").document(completed["task_id"]).set(completed_doc)

        self.add_task("alice", title="Overdue", deadline="2026-10-20")
        bob_done = self.add_task("bob", title="Bob completed", deadline="2026-11-30")
        bob_doc = self.task_doc(bob_done["task_id"])
        bob_doc["status"] = "completed"
        bob_doc["progress_pct"] = 100
        bob_doc["completed_on"] = "2026-10-22"
        self.db.collection("tasks").document(bob_done["task_id"]).set(bob_doc)
        self.add_task("bob", title="Future", deadline="2026-12-01")

        response = self.call("GET", "/api/admin/analytics", user="admin")
        self.assertEqual(response.status_code, 200, response.get_json())
        data = response.get_json()
        self.assertEqual(data["overview"], {
            "total_students": 2, "total_tasks": 4, "completed_tasks": 2,
            "open_tasks": 2, "overdue_tasks": 1, "completion_rate": 50,
        })
        students = {item["student_id"]: item for item in data["completion"]["students"]}
        self.assertEqual(students["alice"]["full_name"], "Alice Reyes")
        self.assertEqual(students["alice"]["completion_rate"], 50)
        self.assertEqual(students["bob"]["completed_tasks"], 1)
        self.assertEqual(data["overdue"]["students"], [
            {"student_id": "alice", "full_name": "Alice Reyes", "overdue_tasks": 1}
        ])
        self.assertEqual(data["productivity"]["students_with_completions"], 2)
        self.assertEqual(data["productivity"]["average_completed_per_student"], 1.0)
        self.assertEqual(data["completion"]["monthly"][-1]["month"], "2026-11")
        self.assertEqual(data["completion"]["monthly"][-1]["completed"], 1)
        self.assertIn("not a historical snapshot", data["overdue"]["trend_basis"])

    def test_empty_data_returns_zero_values_and_six_month_buckets(self):
        response = self.call("GET", "/api/admin/analytics", user="admin")
        self.assertEqual(response.status_code, 200, response.get_json())
        data = response.get_json()
        self.assertEqual(data["overview"]["completion_rate"], 0)
        self.assertEqual(data["overview"]["overdue_tasks"], 0)
        self.assertEqual(data["completion"]["monthly"][-1]["month"], "2026-11")
        self.assertEqual(len(data["completion"]["monthly"]), 6)
        self.assertEqual(data["productivity"]["average_completed_per_student"], 0)
        self.assertEqual(data["overdue"]["students"], [])

    def test_overdue_trend_groups_older_due_dates_into_earlier_bucket(self):
        self.add_task("alice", title="Old overdue", deadline="2025-01-10")
        response = self.call("GET", "/api/admin/analytics", user="admin")
        self.assertEqual(response.status_code, 200)
        buckets = response.get_json()["overdue"]["by_deadline_month"]
        self.assertEqual(buckets[0], {"month": "earlier", "label": "Earlier", "count": 1})
