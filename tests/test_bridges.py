import json
from pathlib import Path
import tempfile
import unittest

import relay
from examples.demo import template
from tools.bundle import build


class Bridges(unittest.TestCase):
    def test_skill_and_packages(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "bundles"
            build(dest)
            for host in ("codex", "chatgpt", "claude-code", "hermes", "openclaw"):
                path = dest / host / "skills/vision-relay/SKILL.md"
                _, front, body = path.read_text().split("---\n", 2)
                meta = dict(item.split(": ", 1) for item in front.strip().splitlines())
                self.assertEqual(meta["name"], path.parent.name)
                self.assertRegex(meta["name"], r"^[a-z0-9]+(-[a-z0-9]+)*$")
                self.assertLessEqual(len(meta["name"]), 64)
                self.assertTrue(0 < len(meta["description"]) <= 1024)
                self.assertIn("Use when", meta["description"])
                self.assertIn("Architect", body)
            for manifest in ("codex/plugin.json", "chatgpt/plugin.json", "claude-code/.claude-plugin/plugin.json"):
                obj = json.loads((dest / manifest).read_text())
                self.assertEqual(obj["name"], "vision-relay")
                if not manifest.startswith("claude"):
                    self.assertEqual(set(obj), {"$schema", "version", "name", "description"})
                    self.assertTrue(obj["$schema"].endswith("/1.0.0/plugin.schema.json"))

    def test_offline_inbox_reply_is_bound_to_one_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for p in ("one", "two"):
                relay.initialize(root / p, root / (p + "-keys"), template("project"))
            def submit(p, action="propose", actor="planner"):
                return relay.run(root / p, "reply", dict(revision=0, snapshot=packet["snapshot"],
                    action=action, data=template("work-order")), key=root / (p + "-keys") / (actor + ".key"))
            packet = relay.run(root / "one", "packet")
            self.assertRaises(relay.Refused, submit, "two")
            self.assertRaises(relay.Refused, submit, "one", "decide", "sponsor")
            self.assertRaises(relay.Refused, submit, "one", "propose", "builder")
            self.assertEqual(submit("one")["phase"], "proposed")
            self.assertRaises(relay.Refused, submit, "one")
