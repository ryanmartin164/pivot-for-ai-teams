"""Controller-level checks for risk, reconsideration, verification and handoff."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import relay
from examples.demo import template


class AdaptiveGovernance(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.project = Path(tmp.name) / "project"
        self.vault = Path(tmp.name) / "keys"
        self.store = self.project / ".relay"
        self.tracker = self.store / "tracker.json"
        config = template("project", paths=["notice.txt", "schedule.md", "code.py", "data.json"],
                          lightweight_paths=["notice.txt"], strategic_units=5)
        relay.initialize(self.project, self.vault, config)

    def read(self):
        return relay.run(self.project, "packet")

    def act(self, actor, action, data=None, **overrides):
        p = self.read()
        args = dict(at=p["revision"], epoch=p["epoch"], key=self.vault / (actor + ".key"))
        if action == "reply":
            args.pop("at")
        return relay.run(self.project, action, data, **(args | overrides))

    def deny(self, *args, **kwargs):
        before = self.tracker.read_bytes()
        with self.assertRaises(relay.Refused):
            self.act(*args, **kwargs)
        self.assertEqual(before, self.tracker.read_bytes())

    def vote(self, choice):
        return template("decision", choice=choice, reference=f"vote-{self.read()['revision']}")

    def start(self, **options):
        self.act("planner", "propose", template("work-order", **options))
        self.act("sponsor", "decide", self.vote("authorize"))
        self.act("lead", "claim")
        return self.act("lead", "dispatch", template("dispatch"))

    def verified(self, **options):
        self.start(**options)
        self.act("builder", "submit", template("submission"))
        return self.act("lead", "verify")

    def assess(self, strategic=False):
        options = dict(failure_scenario="Visitors confuse local times.",
                       experiment="Ask a remote reader to select the session.") if strategic else {}
        return self.act("planner", "assess", template("assessment", direction="continue", **options))

    def resume(self, strategic=False):
        self.assess(strategic)
        self.deny("sponsor", "decide", self.vote("accept"))
        return self.act("sponsor", "decide", self.vote("resume"))

    @staticmethod
    def reply(packet, action, data):
        return dict(snapshot=packet["snapshot"], revision=packet["revision"], action=action, data=data)

    def receipt(self, run, **result):
        p = self.read()
        row = result or dict(status="pass", count=1, exit_code=0, command="example",
                             evidence_sha256=relay.digest("one test passed"))
        return dict(ticket=p["artifact"]["ticket"], sha256=p["artifact"]["sha256"],
                    snapshot=p["snapshot"], run=run, results={"smoke": row})

    def test_mode_floor_uses_owner_policy_and_frozen_work(self):
        state = relay.decode(self.tracker.read_text())
        for fields, expected in [
            ({}, "lightweight"), ({"path": "schedule.md"}, "standard"),
            ({"checks": ["smoke"]}, "standard"), ({"limit": 2}, "standard"),
            ({"limit": 5}, "strategic"), ({"mode": "strategic"}, "strategic"),
            ({"risks": ["sensitive-data"]}, "strategic"),
        ]:
            order = template("work-order", mode="lightweight", limit=1) | fields
            with self.subTest(fields=fields):
                self.assertEqual(relay.validate_plan(state, order)[0], expected)
        for invalid in [dict(mode="bypass"), dict(risks=["unknown"]), dict(checks=[]),
                        dict(path="code.py"), dict(commit="a" * 40), dict(binding={})]:
            self.deny("planner", "propose", template("work-order", **invalid))
        for policy in [dict(strategic_units=True), dict(strategic_units=0),
                       dict(lightweight_paths=["data.json"], paths=["data.json"])]:
            with self.assertRaises(relay.Refused):
                relay.validate(template("project", **policy))

    def test_small_edit_still_needs_verified_work_and_owner(self):
        p = self.verified(mode="lightweight", limit=1)
        self.assertEqual(p["phase"], "decision")
        self.assertTrue(p["verification"]["passed"])
        self.assertIsNone(p["review"])
        self.assertIsNone(p["assessment"])
        self.deny("lead", "decide", self.vote("accept"))
        result = self.act("sponsor", "decide", self.vote("accept"))["recent_results"][-1]
        self.assertEqual((result["mode"], result["outcome"]), ("lightweight", "accepted"))

    def test_risk_retires_fast_path_even_after_passing_checks(self):
        self.verified(mode="lightweight", limit=1)
        p = self.act("builder", "signal", template("risk"))
        self.assertEqual((p["mode"], p["paused_at"]), ("standard", "submitted"))
        self.assertIsNone(p["verification"])
        self.resume()
        self.assertEqual(self.act("lead", "verify")["phase"], "verified")
        self.deny("sponsor", "decide", self.vote("accept"))
        self.act("critic", "review", template("review"))
        self.assess()
        end = self.act("sponsor", "decide", self.vote("accept"))
        self.assertEqual(end["evidence_level"], "accepted")

    def test_escalating_after_review_requires_reproduction_and_new_judgment(self):
        self.verified()
        self.act("critic", "review", template("review"))
        self.assess()
        raised = self.act("scout", "escalate", dict(reason="The audience changed."))
        self.assertEqual((raised["mode"], raised["paused_at"]), ("strategic", "submitted"))
        for key in ("verification", "review", "assessment"):
            self.assertIsNone(raised[key])
        self.deny("planner", "assess", template("assessment", direction="continue"))
        self.resume(strategic=True)
        self.assertEqual(self.act("lead", "verify")["phase"], "awaiting_reproduction")
        self.deny("critic", "review", template("review"))
        self.deny("builder", "reproduce", dict(evidence="Trust me."))
        reproduced = self.act("scout", "reproduce", dict(evidence="Checked the time and title."))
        self.assertEqual(reproduced["evidence_level"], "reproduced")
        self.act("critic", "review", template("review"))
        self.assess(strategic=True)
        end = self.act("sponsor", "decide", self.vote("accept"))
        self.assertEqual(end["evidence_level"], "accepted")

    def test_receipts_survive_beats_but_new_research_retires_all_proof(self):
        p = self.verified(checks=["smoke"], risks=["architecture"])
        self.assertEqual(p["phase"], "awaiting_attestation")
        first = self.receipt("first")
        self.deny("builder", "attest", first)
        self.deny("critic", "review", template("review"))
        for _ in range(2):
            tick = self.act("lead", "beat", template("activity"))
        self.assertEqual(tick["revision"], p["revision"] + 2)
        self.assertEqual(tick["material_revision"], p["revision"])
        self.assertEqual(tick["snapshot"], p["snapshot"])
        attested = self.act("critic", "reply", self.reply(p, "attest", first))
        self.assertEqual(attested["phase"], "awaiting_reproduction")
        self.deny("critic", "reproduce", self.receipt("second"))
        self.deny("scout", "reproduce", first)
        self.deny("scout", "reproduce", self.receipt("first"))
        self.act("scout", "reproduce", self.receipt("second"))
        self.act("critic", "review", template("review"))
        self.assess(strategic=True)
        paused = self.act("scout", "research", template("research"))
        self.assertEqual(paused["paused_at"], "submitted")
        self.assertEqual(paused["evidence_level"], "reported")
        for key in ("verification", "review", "assessment", "attestation", "reproduction"):
            self.assertIsNone(paused[key])
        self.resume(strategic=True)
        self.act("lead", "verify")
        self.deny("critic", "attest", first | {"run": "unused"})
        self.deny("critic", "attest", self.receipt("first"))
        self.act("critic", "attest", self.receipt("fresh"))
        self.act("scout", "reproduce", self.receipt("repeat"))
        self.act("critic", "review", template("review"))
        self.assess(strategic=True)
        self.assertEqual(self.act("sponsor", "decide", self.vote("accept"))["spent"], 1)

    def test_missing_evidence_and_repeated_failure_increase_scrutiny(self):
        self.verified(checks=["smoke"])
        missing = self.receipt("unavailable", status="inapplicable", reason="Missing runner.")
        p = self.act("critic", "attest", missing)
        self.assertEqual((p["failures"], p["paused_at"]), (1, "submitted"))
        self.assertIn("inapplicable", (self.store / "MISSION_CONTROL.md").read_text())
        self.deny("critic", "review", template("review"))
        self.resume()
        self.act("lead", "verify")
        failed = self.receipt("failed", status="fail", count=1, exit_code=1, command="example",
                              evidence_sha256=relay.digest("assertion failed"))
        p = self.act("critic", "attest", failed)
        self.assertEqual((p["failures"], p["mode"], p["paused_at"]), (2, "strategic", "ready"))
        self.resume(strategic=True)
        next_ticket = self.act("lead", "dispatch", template("dispatch", ticket="revised"))
        self.assertEqual(next_ticket["spent"], 2)
        self.assertEqual(next_ticket["mode"], "strategic")
        self.assertIsNone(next_ticket["attestation"])
        self.assertIsNone(next_ticket["artifact"])

    def test_checkpoint_needs_exact_revision_and_material_changes_fence_replies(self):
        before = self.start()
        self.act("lead", "beat", template("activity"))
        self.deny("builder", "reply", self.reply(before, "checkpoint", template("checkpoint")))
        self.act("builder", "reply", self.reply(before, "submit", template("submission")))
        verified = self.act("lead", "verify")
        reply = self.reply(verified, "review", template("review"))
        changed = self.act("sponsor", "assign", template("assignment"))
        self.assertNotEqual(changed["snapshot"], verified["snapshot"])
        self.deny("critic", "reply", reply)
        self.deny("critic", "reply", reply | {"snapshot": changed["snapshot"]})
        self.act("critic", "reply", self.reply(changed, "review", template("review")))

    def test_temporary_assignments_preserve_review_independence(self):
        self.start()
        self.act("sponsor", "assign", template("assignment"))
        self.act("sponsor", "assign", template("assignment", to="builder"))
        self.deny("sponsor", "assign", template("assignment", role="reviewer", to="second-builder"))
        self.act("sponsor", "assign", template("assignment"))

    def test_late_submission_stays_quarantined_through_strategic_pause(self):
        running = self.start()
        with patch("relay.time.time", return_value=running["lease"]["until"]):
            self.deny("lead", "beat", template("activity"))
            late = self.act("builder", "submit", template("submission"))
            self.assertTrue(late["resume_required"])
            self.assertIsNone(late["artifact"])
            self.assertEqual(late["quarantined_sha256"], relay.digest(template("submission")["text"]))
            self.deny("builder", "submit", template("submission", text="Replacement"))
            self.deny("sponsor", "reconcile", dict(ticket="attempt-1", reason="Lost worker"))
            self.act("scout", "signal", template("risk"))
            self.act("sponsor", "assign", template("assignment", role="orchestrator", to="relief"))
            self.act("relief", "claim")
            self.deny("relief", "resume", template("checkpoint"))
            self.deny("relief", "resume", template("resume"), epoch=running["epoch"])
            resumed = self.act("relief", "resume", template("resume"))
            self.assertEqual((resumed["phase"], resumed["paused_at"]), ("reflection", "submitted"))
            self.assertEqual(resumed["artifact"]["sha256"], late["quarantined_sha256"])
            self.assertIsNone(resumed["ticket"])
            self.assertIsNone(resumed["quarantined_sha256"])
            self.deny("relief", "verify")
            self.resume()
            self.deny("lead", "verify")
            self.assertEqual(self.act("relief", "verify")["spent"], 1)

    def test_bound_work_cannot_restart_after_lease_transfer(self):
        binding = dict(method="speckit", unit="notice", sha256=relay.digest("approved work"))
        self.start(binding=binding, checks=["smoke"])
        request = dict(ticket="attempt-1", binding=binding)
        self.deny("builder", "submit", template("submission"))
        self.deny("lead", "begin", request | {"binding": binding | {"unit": "other"}})
        self.act("lead", "begin", request)
        self.act("sponsor", "assign", template("assignment", role="orchestrator", to="relief"))
        self.act("relief", "claim")
        self.act("relief", "resume", template("resume"))
        self.deny("relief", "begin", request)
        self.deny("relief", "dispatch", template("dispatch", ticket="duplicate"))
        self.assertEqual(self.act("builder", "submit", template("submission"))["spent"], 1)

    def legacy_order(self, path):
        self.start()
        state = relay.decode(self.tracker.read_text())
        state["version"] = 1
        for key in ("material_revision", "mode", "mode_reasons", "failures", "execution",
                    "attestation", "reproduction", "quarantine", "interruption"):
            del state[key]
        del state["config"]["strategic_units"], state["config"]["lightweight_paths"]
        state["order"]["path"] = state["events"][0]["data"]["path"] = path
        self.tracker.write_text(relay.encode(state))

    def test_upgrade_requires_explicit_recovery_of_active_order(self):
        self.legacy_order("notice.txt")
        migrated = self.read()
        self.assertTrue(migrated["resume_required"])
        self.assertEqual(migrated["phase"], "reflection")
        self.deny("builder", "submit", template("submission"))
        self.act("lead", "claim")
        self.act("lead", "resume", template("resume"))
        self.resume()
        self.assertEqual(self.act("builder", "submit", template("submission"))["spent"], 1)

    def test_legacy_code_without_frozen_checks_must_stop(self):
        self.legacy_order("code.py")
        self.assertTrue(self.read()["interruption"])
        self.deny("lead", "claim")
        self.deny("builder", "submit", template("submission", path="code.py"))
        self.act("sponsor", "decide", self.vote("stop"))
        self.deny("planner", "propose", template("work-order", id="code-two", path="code.py"))
        self.act("planner", "propose",
                 template("work-order", id="code-two", path="code.py", checks=["smoke"]))
