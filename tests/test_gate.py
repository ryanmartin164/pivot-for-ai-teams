import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch

import pivot
from examples.demo import template


class Acceptance(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.vault = self.root / "keys"
        self.project = self.root / "work"
        pivot.initialize(self.project, self.vault, template("project", status_repo="sample/prototype"))
        self.commit = "1a" * 20
        self.order = template("work-order", checks=["smoke"], commit=self.commit)
        self.text = "Workshop at 10:00 " + self.commit
        self.target = dict(order=self.order["id"], sha256=pivot.digest(self.text), commit=self.commit)

    def packet(self):
        return pivot.run(self.project, "packet")

    def go(self, actor, verb, data=None):
        p = self.packet()
        return pivot.run(self.project, verb, data, key=self.vault / (actor + ".key"),
                         at=p["revision"], epoch=p["epoch"])

    def preview(self):
        return pivot.run(self.project, "status-preview")

    def prepare(self):
        self.go("planner", "propose", self.order)
        self.go("sponsor", "decide", template("decision"))
        self.go("lead", "claim")
        self.go("lead", "dispatch", template("dispatch"))
        with self.assertRaises(pivot.Refused):
            self.go("builder", "submit", template("submission", text=self.text + "bad"))
        self.go("builder", "submit", template("submission", text=self.text))
        p = self.go("lead", "verify")
        self.assertEqual(p["check_status"], "unverified")
        self.assertEqual(self.preview()["body"]["state"], "pending")
        return dict(ticket="attempt-1", run="first", sha256=self.target["sha256"],
                    snapshot=p["snapshot"], results=dict(smoke=dict(
                        command="python3 -m unittest", count=1, exit_code=0, status="pass",
                        evidence_sha256=pivot.digest("verified"))))

    def finish(self):
        report = self.prepare()
        self.go("critic", "attest", report)
        self.go("critic", "review", template("review"))
        self.go("planner", "assess", template("assessment", direction="continue"))
        with self.assertRaises(pivot.Refused):
            pivot.run(self.project, "gate", self.target)
        self.go("sponsor", "decide", template("decision", choice="accept", reference="vote-final"))

    def test_gate_requires_exact_current_authorization(self):
        self.finish()
        self.assertEqual(self.packet()["acceptance"], self.target)
        cmd = [sys.executable, str(pivot.BASE / "pivot.py"), str(self.project), "gate",
               json.dumps(self.target)]
        result = subprocess.run(cmd, check=True, capture_output=True)
        self.assertEqual(json.loads(result.stdout)["commit"], self.commit)
        for change in (dict(sha256="b" * 64), dict(order="another"), dict(commit="0" * 40)):
            with self.assertRaises(pivot.Refused):
                pivot.run(self.project, "gate", self.target | change)
        with self.assertRaises(pivot.Refused):
            pivot.run(self.project, "gate", dict(order=self.target["order"], sha256=self.target["sha256"]))
        self.go("scout", "research", template("research"))
        self.assertIsNone(self.packet()["acceptance"])
        self.assertEqual(self.preview()["body"]["state"], "pending")
        with self.assertRaises(pivot.Refused):
            pivot.run(self.project, "gate", self.target)

    def test_unverified_is_not_a_waiver_and_a_run_cannot_be_reused(self):
        report = self.prepare()
        missing = dict(status="unverified", reason="Runner unavailable")
        p = self.go("critic", "attest", report | {"results": {"smoke": missing}})
        self.assertEqual(p["phase"], "reflection")
        self.assertEqual(p["check_status"], "unverified")
        self.go("planner", "assess", template("assessment", direction="continue"))
        self.go("sponsor", "decide", template("decision", choice="resume", reference="vote-resume"))
        p = self.go("lead", "verify")
        with self.assertRaises(pivot.Refused):
            self.go("critic", "attest", report)
        with self.assertRaises(pivot.Refused):
            self.go("critic", "attest", dict(report, snapshot=p["snapshot"]))
        self.go("critic", "attest", dict(report, snapshot=p["snapshot"], run="second"))

    def test_invalid_targets_and_stopped_order(self):
        for repo in ("test/..", "a/b/c", "/outside", "org/repo#1"):
            with self.assertRaises(pivot.Refused):
                pivot.validate(template("project", status_repo=repo))
        with self.assertRaises(ValueError):
            self.preview()
        with self.assertRaises(pivot.Refused):
            self.go("planner", "propose", template("work-order", commit=self.commit))
        self.go("planner", "propose", self.order)
        self.go("sponsor", "decide", template("decision", choice="stop"))
        self.assertEqual(self.preview()["body"]["state"], "failure")
        with self.assertRaises(pivot.Refused):
            pivot.run(self.project, "gate", self.target)
        pivot.initialize(self.root / "default", self.root / "other", template("project"))
        with self.assertRaisesRegex(ValueError, "disabled"):
            pivot.run(self.root / "default", "status-preview")

    @patch.dict("os.environ", {"GITHUB_TOKEN": "synthetic"})
    @patch("integrations.github.status.HTTPSConnection")
    def test_only_owner_may_send_exact_status_with_minimal_content(self, api):
        self.finish()
        p = self.preview()
        self.assertEqual(p["body"]["state"], "success")
        self.assertEqual(p["body"]["context"], "pivot/acceptance")
        payload = {"sha256": p["sha256"]}
        with self.assertRaises(pivot.Refused):
            self.go("lead", "publish-status", payload)
        with self.assertRaises(ValueError):
            self.go("sponsor", "publish-status", {"sha256": "wrong"})
        api.assert_not_called()
        response = MagicMock(status=201)
        response.read.return_value = json.dumps(dict(p["body"], id=8)).encode()
        conn = api.return_value
        conn.getresponse.return_value = response
        result = self.go("sponsor", "publish-status", payload)
        self.assertEqual(result["id"], 8)
        method, path, body, _ = conn.request.call_args.args
        self.assertEqual((method, path), ("POST", "/repos/sample/prototype/statuses/" + self.commit))
        self.assertEqual(set(json.loads(body)), {"state", "description", "context"})
        self.assertNotIn("Workshop", body)
        response.status = 302
        with self.assertRaises(ValueError):
            self.go("sponsor", "publish-status", payload)
        self.go("scout", "research", template("research"))
        with self.assertRaises(ValueError):
            self.go("sponsor", "publish-status", payload)
        self.assertEqual(conn.request.call_count, 2)
