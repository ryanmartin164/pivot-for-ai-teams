import concurrent.futures
import contextlib
import hashlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch, MagicMock

import pivot
from examples.demo import demo, template
from views import brief
from integrations.github.sync import sync


class Controller(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.project, self.keys = self.root / "project", self.root / "keys"
        self.store = self.project / ".pivot"
        self.record = self.store / "tracker.json"
        pivot.initialize(self.project, self.keys, template("project"))

    def get(self):
        return pivot.run(self.project, "packet")

    def go(self, actor, verb, data=None, **kw):
        p = self.get()
        params = dict(key=self.keys / (actor + ".key"), at=p["revision"], epoch=p["epoch"])
        return pivot.run(self.project, verb, data, **(params | kw))

    def denied(self, *args, **kw):
        before = self.record.read_bytes()
        with self.assertRaises(pivot.Refused):
            self.go(*args, **kw)
        self.assertEqual(before, self.record.read_bytes())

    def start(self, **kw):
        self.go("planner", "propose", template("work-order", **kw))
        self.go("sponsor", "decide", template("decision"))
        return self.go("lead", "claim")

    def dispatched(self):
        self.start()
        return self.go("lead", "dispatch", template("dispatch"))

    def verified(self):
        self.dispatched()
        self.go("builder", "submit", template("submission"))
        self.go("lead", "verify")

    def test_demo_fresh_agent_pivot_and_accept(self):
        with contextlib.redirect_stdout(io.StringIO()):
            (self.root / "scenario").mkdir()
            result = demo(self.root / "scenario")
        self.assertEqual(result["spent"], 2)
        self.assertEqual(result["revision"], 26)
        self.assertEqual(result["artifact"]["author"], "second-builder")
        dashboard = (self.root / "scenario/project/.pivot/MISSION_CONTROL.md").read_text()
        self.assertIn("1 | stopped | retired", dashboard)
        self.assertTrue((pivot.BASE / "docs/mission-control.md").read_text().endswith(dashboard))
        approved = result["acceptance"]
        self.assertTrue(pivot.run(self.root / "scenario/project", "gate", approved)["accepted"])

    def test_no_prior_conversation_or_views(self):
        self.dispatched()
        self.go("builder", "checkpoint", template("checkpoint"))
        recovery = self.root / "restored/.pivot"
        recovery.mkdir(parents=True)
        shutil.copyfile(self.record, recovery / "tracker.json")
        self.project = recovery.parent
        self.assertEqual(self.get()["checkpoint"]["draft"], "Workshop at 10:00")
        self.go("sponsor", "assign", template("assignment"))
        self.go("second-builder", "submit", template("submission"))
        self.assertEqual(self.get()["phase"], "submitted")

    def test_concurrent_leads_in_independent_processes(self):
        self.go("planner", "propose", template("work-order"))
        self.go("sponsor", "decide", template("decision"))
        cmd = [sys.executable, str(pivot.BASE / "pivot.py"), str(self.project),
               "claim", "--at", "2", "--key", str(self.keys / "lead.key")]
        with concurrent.futures.ThreadPoolExecutor(6) as pool:
            results = list(pool.map(lambda i: subprocess.run(cmd, capture_output=True), range(6)))
        self.assertEqual(sum(p.returncode == 0 for p in results), 1)
        self.assertEqual(self.get()["epoch"], 1)
        self.denied("relief", "claim")
        self.denied("lead", "claim")

    def test_expiry_and_fencing(self):
        first = self.start()
        with patch("pivot.time.time", return_value=first["lease"]["until"]):
            self.denied("lead", "dispatch", template("dispatch"))
            self.go("lead", "claim")
            self.denied("lead", "dispatch", template("dispatch"))
            self.go("lead", "resume", template("resume"))
            self.denied("lead", "dispatch", template("dispatch"), epoch=first["epoch"])
            self.go("lead", "dispatch", template("dispatch"))

    def test_handover_prevents_duplicate_execution(self):
        self.dispatched()
        self.go("lead", "release")
        self.go("sponsor", "assign", template("assignment", role="orchestrator", to="relief"))
        self.denied("lead", "claim")
        self.go("relief", "claim")
        self.go("relief", "resume", template("resume"))
        self.denied("relief", "dispatch", template("dispatch", ticket="other"))
        self.go("builder", "submit", template("submission"))
        self.denied("builder", "submit", template("submission"))

    def test_reconciliation_keeps_charge(self):
        self.dispatched()
        self.go("builder", "checkpoint", template("checkpoint"))
        self.go("sponsor", "reconcile", dict(ticket="attempt-1", reason="Confirmed no side effects"))
        self.denied("lead", "dispatch", template("dispatch"))
        self.go("lead", "dispatch", template("dispatch", ticket="retry"))
        self.denied("builder", "submit", template("submission"))
        self.assertEqual(self.get()["spent"], 2)
        self.assertIsNone(self.get()["checkpoint"])

    def test_budget_exhaustion(self):
        self.start(limit=1)
        self.denied("lead", "dispatch", template("dispatch", units=True))
        self.denied("lead", "dispatch", template("dispatch", units=-1))
        self.go("lead", "dispatch", template("dispatch"))
        self.go("sponsor", "reconcile", dict(ticket="attempt-1", reason="Interrupted."))
        self.denied("lead", "dispatch", template("dispatch", ticket="retry"))
        self.go("sponsor", "decide", template("decision", choice="stop", reference="d2"))
        self.denied("planner", "propose", template("work-order", id="new", limit=8))

    def test_conflicting_and_duplicate_decisions(self):
        p = self.go("planner", "propose", template("work-order"))
        self.go("sponsor", "decide", template("decision"))
        self.denied("sponsor", "decide", template("decision", choice="stop", reference="d2"),
                    at=p["revision"])
        self.denied("sponsor", "decide", template("decision", choice="stop"))
        self.denied("sponsor", "decide", template("decision", reference="d3"))
        self.denied("sponsor", "decide", template("decision", choice="accept", reference="d4"))
        with self.assertRaises(pivot.Refused):
            pivot.decode('{"choice":"authorize","choice":"stop"}')

    def test_failed_verification_requires_architect_and_owner(self):
        self.dispatched()
        self.go("builder", "submit", template("submission", text="TBD"))
        p = self.go("lead", "verify")
        self.assertFalse(p["verification"]["passed"])
        self.assertEqual(p["verification"]["forbidden"], ["TBD"])
        self.denied("critic", "review", template("review"))
        self.denied("lead", "dispatch", template("dispatch", ticket="retry"))
        self.go("planner", "assess", template("assessment", direction="continue"))
        self.denied("sponsor", "decide", template("decision", choice="accept", reference="d2"))
        self.go("sponsor", "decide", template("decision", choice="resume", reference="d2"))
        self.go("lead", "dispatch", template("dispatch", ticket="retry"))

    def test_reviewer_challenge_blocks_acceptance(self):
        self.verified()
        self.denied("builder", "review", template("review"))
        self.denied("critic", "review", template("review", challenge=" "))
        self.go("critic", "review", template("review", verdict="revise"))
        self.go("planner", "assess", template("assessment", direction="continue"))
        self.denied("sponsor", "decide", template("decision", choice="accept", reference="d2"))

    def test_new_evidence_invalidates_assessment(self):
        self.verified()
        self.go("critic", "review", template("review"))
        self.go("planner", "assess", template("assessment", direction="continue"))
        self.go("scout", "research", template("research"))
        self.assertIsNone(self.get()["assessment"])
        self.denied("sponsor", "decide", template("decision", choice="accept", reference="d2"))

    def test_mid_build_pause_and_pivot(self):
        self.dispatched()
        self.go("builder", "signal", template("risk"))
        self.denied("builder", "submit", template("submission"))
        self.go("planner", "assess", template("assessment"))
        self.denied("sponsor", "decide", template("decision", choice="resume", reference="d2"))
        self.denied("planner", "propose", template("work-order", id="new"))

    def test_role_transfer_preserves_independence(self):
        self.verified()
        self.go("sponsor", "assign", template("assignment"))
        self.denied("sponsor", "assign", template("assignment", role="reviewer", to="builder"))
        self.denied("sponsor", "assign", template("assignment", role="owner", to="relief"))
        self.go("sponsor", "assign", template("assignment", role="architect", to="second-planner"))
        self.go("critic", "review", template("review"))
        self.denied("planner", "assess", template("assessment"))
        self.go("second-planner", "assess", template("assessment"))

    def test_stale_checkpoint_and_beats(self):
        p = self.dispatched()
        self.go("lead", "beat", template("activity"))
        self.denied("builder", "checkpoint", template("checkpoint"), at=p["revision"])
        self.denied("lead", "beat", template("activity", evidence=""))
        self.go("builder", "checkpoint", template("checkpoint"))
        self.assertEqual(len((self.store / "activity.jsonl").read_text().splitlines()), 6)

    def test_unauthorized_writes(self):
        self.denied("planner", "propose", template("work-order", path="../secret"))
        self.denied("sponsor", "propose", template("work-order"))
        self.denied("planner", "decide", template("decision"))
        self.denied("lead", "claim")
        self.dispatched()
        for path in ["../secret", "/tmp/notice.txt", "schedule.txt", "tracker.json"]:
            self.denied("builder", "submit", template("submission", path=path))
        self.denied("builder", "submit", template("submission", extra="unknown"))
        self.assertFalse((self.root / "secret").exists())

    def test_unsafe_initialization(self):
        with self.assertRaises(pivot.Refused):
            pivot.initialize(self.project, self.project / "danger", template("project"))
        with self.assertRaises(pivot.Refused):
            pivot.initialize(self.project, self.root / "other", template("project"))
        with self.assertRaises(pivot.Refused):
            pivot.validate(template("project", paths=["../../outside"]))
        with self.assertRaises(pivot.Refused):
            pivot.validate(template("project", github_issue="test/..#1"))

    def test_symlinked_tracker_refused(self):
        outside = self.root / "outside"
        self.record.rename(outside)
        self.record.symlink_to(outside)
        with self.assertRaises(pivot.Refused):
            self.get()

    def test_charter_change_has_separate_vote(self):
        original = self.get()["vision"]
        self.go("planner", "reframe", template("reframe"))
        self.denied("planner", "propose", template("work-order"))
        self.denied("planner", "decide", template("decision", choice="adopt"))
        self.go("sponsor", "decide", template("decision", choice="decline"))
        self.assertEqual(original, self.get()["vision"])
        self.assertEqual(self.get()["phase"], "planning")

    def test_publication_disabled_and_preview_minimal(self):
        self.verified()
        preview = (self.store / "MISSION_CONTROL.md").read_text()
        self.assertNotIn("Workshop", preview)
        self.assertNotIn("builder", preview)
        data = {"sha256": hashlib.sha256(preview.encode()).hexdigest()}
        self.denied("lead", "publish", data)
        with self.assertRaisesRegex(ValueError, "disabled"):
            self.go("sponsor", "publish", data)

    @patch.dict("os.environ", {"GITHUB_TOKEN": "synthetic"})
    @patch("integrations.github.sync.HTTPSConnection")
    def test_sync_offline_idempotent_and_pinned(self, client):
        state = json.loads(self.record.read_text())
        state["config"]["github_issue"] = "sample/work#9"
        body = brief(state)
        pin = hashlib.sha256(body.encode()).hexdigest()
        with self.assertRaises(ValueError):
            sync(state, "invalid")
        client.assert_not_called()
        conn = client.return_value
        response = MagicMock(status=200)
        conn.getresponse.return_value = response
        def issue(value):
            return json.dumps({"title": "Mission Control [managed]", "body": value})
        response.read.side_effect = [issue("old"), issue(body), issue(body), '{"title":"other"}']
        self.assertTrue(sync(state, pin)["changed"])
        self.assertFalse(sync(state, pin)["changed"])
        with self.assertRaises(ValueError):
            sync(state, pin)
        self.assertEqual([c.args[0] for c in conn.request.call_args_list], ["GET", "PATCH", "GET", "GET"])
