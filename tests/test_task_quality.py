import importlib.util
import json
from pathlib import Path
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location(
    "quality_gate", Path(__file__).resolve().parents[1] / "ci_checks/task_quality.py")
q = importlib.util.module_from_spec(spec)
spec.loader.exec_module(q)


class ReviewTests(unittest.TestCase):
    def test_rubric(self):
        self.assertEqual(len(q.criteria()), 23)
        self.assertEqual(len(q.criteria(q.STAGES[:3])), 19)

    def test_paths(self):
        self.assertEqual(q.tasks([{"filename": "docs/X"}, {"filename": "tasks/_template/a"},
                         {"filename": "tasks/a-1/y", "previous_filename": "tasks/b/y"}]),
                         ["a-1", "b"])
        with self.assertRaises(ValueError):
            q.tasks([{"filename": "tasks/../X"}])

    def test_fail_closed(self):
        row = dict(id="x", verdict="PASS", reason="shown", quote="evidence")
        for rows in ([], [row, row], [dict(row, verdict="NOT_REQUIRED")],
                     [dict(row, id="other")], [dict(row, quote="invented")]):
            with self.assertRaises(ValueError):
                q.validate(rows, {"x": {}}, "evidence")
        self.assertEqual(q.validate([row], {"x": {}}, "evidence")["x"][0], "PASS")

    def test_exceptions(self):
        def note(body, name="reviewer"):
            return dict(body=body, user=dict(login=name), html_url="url")
        notes = [note("/not-required abc x scope reason", "author"),
                 note("/not-required abc y scope reason"), note("/trials old x evidence"),
                 note("/not-required abc x trials reason")]
        decide = lambda: q.decisions(notes, {"reviewer"}, "abc", "x", {"scope", "trials"})
        self.assertEqual(decide(), ({"trials": "url"}, ""))
        notes.extend([note("/reinstate abc x trials reason"), note("/trials abc x runs")])
        self.assertEqual(decide(), ({}, "runs"))

    @patch.dict(q.ENV, ANTHROPIC_API_KEY="test", JUDGE_MODEL="test")
    @patch.object(q, "judge")
    @patch.object(q, "api")
    def test_trials_and_failure(self, api, judge):
        api.return_value = dict(content="ZXZpZGVuY2U=", type="file", size=8)
        judge.side_effect = lambda rubric, evidence: {k: ("PASS", "ok") for k in rubric}
        args = ("x", "abc", [], {"reviewer"})
        self.assertFalse(q.assess(*args)[0])
        args[2].append(dict(user=dict(login="reviewer"), body="/trials abc x data"))
        self.assertTrue(q.assess(*args)[0])
        judge.side_effect = lambda rubric, evidence: {
            k: ("FAIL" if k == "scope" else "PASS", "reason") for k in rubric}
        self.assertFalse(q.assess(*args)[0])

    @patch.object(q, "api")
    def test_quarter(self, api):
        api.side_effect = [[], [{"type": "dir", "name": "test-task"}], {}]
        q.quarterly()
        self.assertIn("test-task", api.call_args.args[1]["body"])


if __name__ == "__main__":
    unittest.main()
