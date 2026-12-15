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

    @patch.dict(q.ENV, ANTHROPIC_API_KEY="mock", JUDGE_MODEL="claude-opus-5-5")
    @patch.object(q, "request")
    def test_incomplete_pilot_never_passes(self, request):
        request.return_value = {"stop_reason": "max_tokens", "content": []}
        with self.assertRaisesRegex(ValueError, "Incomplete model response"):
            q.judge({"x": {}}, "evidence", pilot=True)
        self.assertGreater(request.call_args.args[2]["max_tokens"], 8000)

    def test_pilot_is_opt_in(self):
        self.assertEqual(q.pilot_target({"head_commit": {"message": "test"}}), (23, False))
        self.assertEqual(q.pilot_target({"head_commit": {"message": "test [opus #10]"}}),
                         (10, True))
        self.assertEqual(q.pilot_target({"inputs": {"mode": "preview", "pr": "2"}}), (2, False))
        with self.assertRaises(ValueError):
            q.pilot_target({"inputs": {"mode": "opus", "pr": "../1"}})

    @patch.object(q, "api")
    def test_snapshot_reads_pinned_blobs_only(self, api):
        tree = [{"path": "tasks/x/" + name, "mode": mode, "sha": name, "size": 20}
                for name, mode in [("task.yaml", "100644"), ("generate.py", "120000"),
                                   ("private.bin", "100644")]]
        api.side_effect = [{"tree": tree}, {"content": "ZXZpZGVuY2U="}]
        report = q.snapshot("x", "head", {"body": "untrusted"})
        self.assertEqual(report["files"], ["task.yaml"])
        self.assertIn("evidence", report["evidence"])
        self.assertEqual(api.call_args_list[0].args, ("git/trees/head?recursive=1",))
        self.assertEqual(api.call_args_list[1].args, ("git/blobs/task.yaml",))

    @patch.dict(q.ENV, ANTHROPIC_API_KEY="mock", JUDGE_MODEL="claude-opus-5-5")
    @patch.object(q, "request")
    def test_pilot_citations_and_model(self, request):
        rows = [dict(id="x", verdict="FAIL", reason="bad", quote="in source"),
                dict(id="y", verdict="PASS", reason="good", quote="invented")]
        request.return_value = {"content": [{"type": "text", "text": json.dumps(rows)}]}
        result = q.judge({"x": {}, "y": {}}, "in source", pilot=True)
        self.assertEqual(request.call_args.args[2]["model"], "claude-opus-5-5")
        self.assertEqual(result["x"][0], "FAIL")
        self.assertEqual(result["y"][0], "MISSING")
        with self.assertRaises(ValueError):
            q.validate([dict(rows[0], verdict="MISSING")], {"x": {}}, "")


@patch.dict(q.ENV, GITHUB_SERVER_URL="https://github.com", GITHUB_REPOSITORY="org/repo",
            GITHUB_RUN_ID="42")
@patch.object(q, "summary")
@patch.object(q, "api")
class PilotCommentTests(unittest.TestCase):
    payload = dict(number=23, sha="abc", reports=[
        dict(task="demo", results={"scope": ("PASS", "fine"),
                                   "trials": ("MISSING", "Need trial logs"),
                                   "holdout": ("FAIL", "Visible seeds |\n`@team`")}),
        dict(task="another", results={"scope": ("PASS", "fine")})])

    def test_create_on_task_pr(self, api, summary):
        api.side_effect = [[dict(user=dict(login="author"), body=q.PILOT_MARKER)],
                           dict(state="open", head=dict(sha="abc")), dict(html_url="link")]
        q.publish_pilot(self.payload)
        thread, data = api.call_args.args
        self.assertEqual(thread, "issues/23/comments")
        body = data["body"]
        self.assertTrue(body.startswith(q.PILOT_MARKER))
        self.assertLess(body.index("Failed (1)"), body.index("Missing evidence (1)"))
        for part in ("1/3 passed", "Holdout", "Need trial logs", "All criteria passed",
                     "https://github.com/org/repo/actions/runs/42"):
            self.assertIn(part, body)
        self.assertNotIn("@team", body)
        self.assertIn(r"Visible seeds \|", body)
        self.assertIn("link", summary.call_args.args[0])

    def test_update_only_marked_bot_comment(self, api, summary):
        bot = dict(login="github-actions[bot]")
        api.side_effect = [[dict(user=bot, id=5, body="Other review"),
                            dict(user=bot, id=7, body=q.PILOT_MARKER + "\nPrevious")],
                           dict(state="open", head=dict(sha="abc")), dict(html_url="link")]
        q.publish_pilot(self.payload)
        self.assertEqual(api.call_args.args[0], "issues/comments/7")
        self.assertEqual(api.call_args.kwargs["method"], "PATCH")

    def test_no_stale_or_closed_review(self, api, summary):
        for state, sha in [("closed", "abc"), ("open", "changed")]:
            api.reset_mock()
            api.side_effect = [[], dict(state=state, head=dict(sha=sha))]
            with self.assertRaisesRegex(ValueError, "Skipping comment"):
                q.publish_pilot(self.payload)
            self.assertEqual(api.call_count, 2)
            summary.assert_not_called()


if __name__ == "__main__":
    unittest.main()
