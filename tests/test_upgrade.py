"""Exercise the public PIVOT interfaces and pre-rename project handoff."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import pivot
import relay
from examples.demo import template
from integrations.messaging import bridge
from tools.release import NAME


class Upgrade(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.project, self.keys = self.root / "work", self.root / "keys"
        self.store = self.project / ".pivot"
        self.legacy = self.project / ".relay"
        pivot.initialize(self.project, self.keys, template("project"))

    def command(self, filename, *options):
        return subprocess.check_output([sys.executable, "-B", str(pivot.BASE / filename),
                                        *options], text=True, cwd=self.root)

    def test_brand_and_entry_points(self):
        self.assertEqual(NAME, "pivot-for-ai-teams-" + pivot.VERSION)
        for filename in ("pivot.py", "relay.py"):
            self.assertEqual(self.command(filename, "--version").strip(),
                             "PIVOT for AI Teams " + pivot.VERSION)
            info = json.loads(self.command(filename, self.project, "packet"))
            self.assertEqual(info["history"], ".pivot/tracker.json events by revision")
        self.assertTrue(self.store.is_dir())
        self.assertFalse(self.legacy.exists())

    def test_handoff_uses_existing_record_without_restarting_ticket(self):
        def act(actor, verb, data=None):
            state = pivot.run(self.project, "packet")
            return pivot.run(self.project, verb, data, key=self.keys / (actor + ".key"),
                             at=state["revision"], epoch=state["epoch"])
        act("planner", "propose", template("work-order"))
        act("sponsor", "decide", template("decision"))
        act("lead", "claim")
        before = act("lead", "dispatch", template("dispatch"))
        self.store.rename(self.legacy)
        after = relay.run(self.project, "refresh")
        self.assertEqual(before["snapshot"], after["snapshot"])
        self.assertEqual(after["history"], ".relay/tracker.json events by revision")
        self.assertIn(after["history"], (self.legacy / "INBOX.md").read_text())
        with self.assertRaises(pivot.Refused):
            pivot.initialize(self.project, self.root / "second-vault", template("project"))
        self.assertFalse((self.root / "second-vault").exists())
        with self.assertRaises(pivot.Refused):
            act("lead", "dispatch", template("dispatch", ticket="duplicate"))
        result = act("builder", "submit", template("submission"))
        self.assertEqual((result["spent"], result["phase"]), (1, "submitted"))
        self.assertFalse(self.store.exists())

    def test_two_records_never_choose_or_overwrite(self):
        self.legacy.mkdir()
        original = (self.store / "tracker.json").read_bytes()
        with self.assertRaisesRegex(pivot.Refused, "reconcile"):
            pivot.run(self.project, "refresh")
        self.assertEqual((self.store / "tracker.json").read_bytes(), original)

    def test_prior_notice_markers_remain_effective(self):
        self.store.rename(self.legacy)
        notice = bridge.notice(self.project, "architect", "attention")["body"]
        self.assertEqual(notice["protocol"], bridge.LEGACY_PROTOCOL)
        marker = self.legacy / ("notice-seen-" + notice["id"])
        marker.touch()
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            bridge.receive(self.project, "architect", json.dumps(notice))
        self.assertFalse(self.store.exists())
