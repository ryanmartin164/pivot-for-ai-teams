from contextlib import redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from examples import strategic
from relay import run


class StrategicDemo(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def test_acceptance_follows_two_observable_runs_of_the_same_source(self):
        with redirect_stdout(io.StringIO()):
            final = strategic.demo(self.root)
        self.assertEqual(final["phase"], "closed")
        self.assertEqual(final["recent_results"][-1]["outcome"], "accepted")
        self.assertEqual(final["mode"], "strategic")
        self.assertIn("day", final["assessment"]["failure_scenario"])
        for stage, actor, method, count in (("attestation", "critic", "boundaries", 3),
                                            ("reproduction", "scout", "calendar", 648)):
            with self.subTest(stage=stage):
                folder = self.root / method
                packet = json.loads((folder / "packet.json").read_text())
                log = (folder / "test.log").read_bytes()
                receipt = final[stage]["report"]
                result = receipt["results"]["local-hour"]
                self.assertEqual(final[stage]["verifier"], actor)
                self.assertEqual(receipt["run"], method)
                self.assertEqual(receipt["snapshot"], packet["snapshot"])
                self.assertEqual(receipt["sha256"], final["artifact"]["sha256"])
                self.assertEqual((folder / "clock.py").read_bytes(), strategic.SOURCE.encode())
                self.assertEqual(result["count"], count)
                self.assertEqual(len(log.splitlines()), count)
                self.assertEqual(result["evidence_sha256"], hashlib.sha256(log).hexdigest())
        self.assertNotEqual(final["attestation"]["report"]["snapshot"],
                            final["reproduction"]["report"]["snapshot"])

    def test_a_real_failed_reproduction_is_recorded_and_stops_acceptance(self):
        with patch.dict(strategic.TESTS, calendar="check(0, 0, 1)"), redirect_stdout(io.StringIO()):
            with self.assertRaisesRegex(RuntimeError, "Verification failed"):
                strategic.demo(self.root)
        packet = run(self.root / "project", "packet")
        self.assertEqual(packet["phase"], "reflection")
        self.assertTrue(packet["attestation"]["passed"])
        self.assertEqual(packet["reproduction"]["status"], "fail")
        self.assertEqual(packet["recent_results"], [])

    def test_demo_refuses_substituted_source_even_with_a_matching_digest(self):
        raw = "print(123)"
        packet = {"artifact": {"text": raw, "path": "clock.py",
                               "sha256": hashlib.sha256(raw.encode()).hexdigest()}}
        with patch("subprocess.run") as runner, self.assertRaisesRegex(ValueError, "bundled clock"):
            strategic.receipt(self.root, packet, "boundaries")
        runner.assert_not_called()
