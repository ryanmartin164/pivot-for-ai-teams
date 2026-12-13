"""Offline protocol checks. No Relay account or network needed."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import urlunsplit

import pivot
from examples.demo import template
from integrations.messaging import bridge


ROUTE = {"RELAY_AGENT_TOKEN": "fixture1", "RELAY_WORKSPACE_KEY": "fixture2",
         "RELAY_BASE_URL": urlunsplit(("https", "mock.invalid", "", "", "")),
         "UNRELATED": "private"}


class Notices(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.project = self.root / "project"
        self.keys = self.root / "vault"
        self.record = self.project / ".pivot" / "tracker.json"
        pivot.initialize(self.project, self.keys, template("project"))
        self.options = [self.project, "architect", "attention"]
        self.body = bridge.preview(*self.options)["body"]

    def test_cli_loopback(self):
        before = self.record.read_bytes()
        cli = [sys.executable, "-B", "-m", "integrations.messaging", str(self.project)]
        preview = json.loads(subprocess.check_output(
            [*cli, "preview", "--topic", "attention", "--to", "architect"], cwd=pivot.BASE))
        self.assertEqual(preview["recipient"], "planner")
        self.assertEqual(preview["body"]["protocol"], "pivot.notice.v1")
        self.assertEqual(set(preview["body"]), {"protocol", "role", "topic", "id"})
        notice = json.dumps(preview["body"])
        self.assertNotIn(pivot.run(self.project, "packet")["snapshot"], notice)
        result = json.loads(subprocess.check_output(
            [*cli, "receive", "--to", "architect"], cwd=pivot.BASE, text=True, input=notice))
        self.assertEqual(result["status"], "advisory")
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            bridge.receive(self.project, "architect", notice)
        self.assertEqual(self.record.read_bytes(), before)

    def test_wrong_recipient_malformed_and_untrusted_text(self):
        text = json.dumps(self.body)
        with self.assertRaises(ValueError):
            bridge.receive(self.project, "reviewer", text)
        for raw in [text + " " * 512, "{", "[]", b"\xff",
                    json.dumps(dict(self.body, action="decide")),
                    '{"topic":"approve","topic":"attention"}',
                    json.dumps(dict(self.body, topic="approve"))]:
            with self.assertRaises(ValueError):
                bridge.receive(self.project, "architect", raw)
        with self.assertRaises(ValueError):
            bridge.preview(self.project, "reviewer", "review")  # Not yet verified.
        with self.assertRaises(ValueError):
            bridge.preview(self.project, "owner", "handover")

    def test_review_notice_survives_heartbeat_then_prompts_reconsideration(self):
        def record(actor, verb, data=None):
            packet = pivot.run(self.project, "packet")
            pivot.run(self.project, verb, data, at=packet["revision"], epoch=packet["epoch"],
                      key=self.keys / (actor + ".key"))

        record("planner", "propose", template("work-order"))
        record("sponsor", "decide", template("decision"))
        record("lead", "claim")
        record("lead", "dispatch", template("dispatch"))
        record("builder", "submit", template("submission"))
        record("lead", "verify")
        first = bridge.preview(self.project, "reviewer", "review")
        self.assertEqual(first["recipient"], "critic")
        record("lead", "beat", dict(evidence="Checks passed", next="Review"))
        bridge.receive(self.project, "reviewer", json.dumps(first["body"]))
        record("critic", "review", template("review"))
        second = bridge.preview(self.project, "architect", "reconsider")
        self.assertEqual(second["recipient"], "planner")
        bridge.receive(self.project, "architect", json.dumps(second["body"]))
        self.assertEqual(pivot.run(self.project, "packet")["phase"], "reflection")

    @patch.dict(os.environ, ROUTE)
    @patch("shutil.which", return_value="/mock/bin/agent-relay")
    @patch("subprocess.run")
    def test_stale_or_cross_project_input(self, run, which):
        confirm = bridge.preview(*self.options)["confirm"]
        for key in bridge.ROUTING:
            with patch.dict(os.environ, {key: ROUTE[key] + "2"}), self.assertRaisesRegex(ValueError, "changed"):
                bridge.send(*self.options, confirm)

        other = self.root / "other"
        pivot.initialize(other, self.root / "second", template("project"))
        with self.assertRaises(ValueError):
            bridge.receive(other, "architect", json.dumps(self.body))
        pivot.run(self.project, "propose", template("work-order"), key=self.keys / "planner.key", at=0)
        with self.assertRaisesRegex(ValueError, "Stale"):
            bridge.receive(self.project, "architect", json.dumps(self.body))
        with self.assertRaisesRegex(ValueError, "changed"):
            bridge.send(*self.options, confirm)
        run.assert_not_called()

    @patch.dict(os.environ, ROUTE)
    @patch("shutil.which", return_value="/mock/bin/agent-relay")
    @patch("subprocess.run")
    def test_relay_cli_contract(self, run, which):
        run.return_value.stdout = json.dumps({
            "id": "test-message", "text": "fixture-private", "delivery": {
                "status": "queued_unconfirmed", "requestedRecipient": "planner",
                "resolvedRecipient": "planner", "mode": "wait", "directoryMatched": True}})
        confirm = bridge.preview(*self.options)["confirm"]
        result = bridge.send(*self.options, confirm)
        self.assertEqual(result, dict(status="queued_unconfirmed", message_id="test-message",
                                      notice_id=self.body["id"]))
        argv, = run.call_args.args
        self.assertEqual(argv[:5], [which.return_value, "message", "dm", "send", "planner"])
        self.assertEqual(json.loads(argv[5]), self.body)
        self.assertEqual(argv[6:], ["--mode", "wait"])
        self.assertNotIn("UNRELATED", run.call_args.kwargs["env"])
        self.assertFalse(run.call_args.kwargs.get("shell"))
        self.assertEqual(run.call_args.kwargs["env"]["RELAY_BASE_URL"], ROUTE["RELAY_BASE_URL"])
        self.assertNotIn(confirm, str(argv))
        self.assertNotIn("fixture", str(result))
        self.assertNotIn("fixture", str(argv))
        self.assertNotIn("workshop", str(argv).lower())
        looped = bridge.receive(self.project, "architect", argv[5])
        self.assertEqual(looped["status"], "advisory")
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            bridge.send(*self.options, confirm)
        run.assert_called_once()

    @patch.dict(os.environ, ROUTE)
    @patch("shutil.which", return_value="/mock/bin/agent-relay")
    @patch("subprocess.run")
    def test_uncertain_attempts_never_auto_retry(self, run, which):
        for role, status in [("architect", "timeout"), ("reviewer", "recipient_mismatch"),
                             ("implementer", "recipient_unresolved"), ("researcher", "bad_json")]:
            args = [self.project, role, "attention"]
            confirm = bridge.preview(*args)["confirm"]
            run.return_value.stdout = json.dumps({"delivery": {"status": status}})
            run.side_effect = subprocess.TimeoutExpired("private", 30) if status == "timeout" else None
            if status == "bad_json":
                run.return_value.stdout = "private"
            with self.assertRaisesRegex(ValueError, "^Delivery unknown") as raised:
                bridge.send(*args, confirm)
            self.assertNotIn("private", str(raised.exception))
            with self.assertRaisesRegex(ValueError, "Duplicate"):
                bridge.send(*args, confirm)
        self.assertEqual(run.call_count, 4)

    @patch.dict(os.environ, ROUTE)
    @patch("shutil.which", return_value="/mock/bin/agent-relay")
    @patch("subprocess.run")
    def test_bad_receipt_does_not_expose_credentials(self, run, which):
        run.return_value.stdout = json.dumps({
            "messageId": ROUTE["RELAY_AGENT_TOKEN"], "delivery": {
                "status": "queued_unconfirmed", "requestedRecipient": "planner",
                "resolvedRecipient": "planner", "mode": "wait", "directoryMatched": True}})
        with self.assertRaises(ValueError) as exc:
            bridge.send(*self.options, bridge.preview(*self.options)["confirm"])
        self.assertEqual(str(exc.exception), bridge.UNCERTAIN)
        run.assert_called_once()

    @patch.dict(os.environ, {}, clear=True)
    @patch("subprocess.run")
    def test_no_ambient_workspace_or_implicit_install(self, run):
        with self.assertRaisesRegex(ValueError, "Configure"):
            bridge.send(*self.options, self.body["id"])
        with patch.dict(os.environ, ROUTE):
            for value in ["", "bad", ROUTE["RELAY_BASE_URL"] + "/private"]:
                os.environ["RELAY_BASE_URL"] = value
                self.assertNotIn("confirm", bridge.preview(*self.options))
                with self.assertRaisesRegex(ValueError, "Configure"):
                    bridge.send(*self.options, self.body["id"])
        self.assertFalse(list(self.record.parent.glob("notice-attempt-*")))
        run.assert_not_called()
