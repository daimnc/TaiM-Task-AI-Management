"""Cursor pagination for the student task-list endpoint."""
from base import ApiTestCase


class TaskPaginationTests(ApiTestCase):
    def page(self, user="alice", page_size=2, cursor=None):
        query = f"?page_size={page_size}"
        if cursor is not None:
            query += "&cursor=" + cursor
        return self.call("GET", "/api/tasks/page" + query, user)

    def test_pages_are_stable_ordered_and_do_not_repeat_tasks(self):
        # Deliberately insert IDs out of order and omit created_at to cover migrated records.
        for task_id in ("task_c", "task_a", "task_e", "task_b", "task_d"):
            self.db.collection("tasks").document(task_id).set({
                "task_id": task_id, "student_id": "alice", "title": task_id,
                "deadline": "2026-11-20", "importance": "medium", "category": "assignment",
                "progress_pct": 0, "status": "not_started",
            })

        first = self.page()
        self.assertEqual(first.status_code, 200)
        self.assertEqual([t["task_id"] for t in first.get_json()["tasks"]], ["task_a", "task_b"])
        cursor1 = first.get_json()["next_cursor"]
        self.assertTrue(cursor1)

        second = self.page(cursor=cursor1)
        self.assertEqual(second.status_code, 200)
        self.assertEqual([t["task_id"] for t in second.get_json()["tasks"]], ["task_c", "task_d"])
        cursor2 = second.get_json()["next_cursor"]
        self.assertTrue(cursor2)

        third = self.page(cursor=cursor2)
        self.assertEqual(third.status_code, 200)
        self.assertEqual([t["task_id"] for t in third.get_json()["tasks"]], ["task_e"])
        self.assertIsNone(third.get_json()["next_cursor"])

        all_ids = [t["task_id"] for response in (first, second, third) for t in response.get_json()["tasks"]]
        self.assertEqual(all_ids, ["task_a", "task_b", "task_c", "task_d", "task_e"])

    def test_empty_page_has_no_cursor(self):
        response = self.page()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {"tasks": [], "next_cursor": None})

    def test_page_is_scoped_to_authenticated_student(self):
        for task_id, owner in (("a_alice", "alice"), ("b_bob", "bob"), ("c_alice", "alice")):
            self.db.collection("tasks").document(task_id).set({
                "task_id": task_id, "student_id": owner, "title": task_id,
                "deadline": "2026-11-20", "importance": "medium", "category": "assignment",
                "progress_pct": 0, "status": "not_started",
            })
        response = self.page(user="alice", page_size=10)
        self.assertEqual([t["task_id"] for t in response.get_json()["tasks"]], ["a_alice", "c_alice"])

    def test_cursor_is_bound_to_authenticated_student(self):
        for task_id, owner in (("a_alice", "alice"), ("b_alice", "alice"), ("z_bob", "bob")):
            self.db.collection("tasks").document(task_id).set({
                "task_id": task_id, "student_id": owner, "title": task_id,
                "deadline": "2026-11-20", "importance": "medium", "category": "assignment",
                "progress_pct": 0, "status": "not_started",
            })
        cursor = self.page(page_size=1).get_json()["next_cursor"]
        response = self.page(user="bob", page_size=1, cursor=cursor)
        self.assertEqual(response.status_code, 422)
        self.assertIn("cursor", response.get_json()["errors"])

    def test_invalid_cursor_is_rejected(self):
        response = self.page(cursor="not-a-valid-cursor")
        self.assertEqual(response.status_code, 422)
        self.assertIn("cursor", response.get_json()["errors"])

    def test_invalid_page_sizes_are_rejected(self):
        for size in (0, 101, "abc", -1):
            response = self.call("GET", f"/api/tasks/page?page_size={size}")
            self.assertEqual(response.status_code, 422, size)
            self.assertIn("page_size", response.get_json()["errors"])

    def test_page_size_is_capped_at_one_hundred(self):
        for index in range(101):
            task_id = f"task_{index:03d}"
            self.db.collection("tasks").document(task_id).set({
                "task_id": task_id, "student_id": "alice", "title": task_id,
                "deadline": "2026-11-20", "importance": "medium", "category": "assignment",
                "progress_pct": 0, "status": "not_started",
            })
        response = self.page(page_size=100)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.get_json()["tasks"]), 100)
        self.assertTrue(response.get_json()["next_cursor"])

    def test_query_uses_document_name_ordering_and_only_reads_one_page_plus_lookahead(self):
        for task_id in ("a", "b", "c", "d"):
            self.db.collection("tasks").document(task_id).set({
                "task_id": task_id, "student_id": "alice", "title": task_id,
                "deadline": "2026-11-20", "importance": "medium", "category": "assignment",
                "progress_pct": 0, "status": "not_started",
            })
        self.db.reset_read_metrics()
        response = self.page(page_size=2)
        self.assertEqual(response.status_code, 200)
        task_queries = [q for q in self.db.query_log if q["collection"] == ("tasks",)]
        self.assertEqual(len(task_queries), 1)
        self.assertEqual(task_queries[0]["filters"], (("student_id", "alice"),))
        self.assertEqual(task_queries[0]["order_by"][0][0], "__name__")
        self.assertEqual(task_queries[0]["limit"], 3)
        self.assertEqual(task_queries[0]["documents_returned"], 3)


if __name__ == "__main__":
    import unittest
    unittest.main()
