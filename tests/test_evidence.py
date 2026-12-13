import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from evidence import validate_checks, validate_report


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


class Receipts(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.packet = dict(snapshot=digest(b"snapshot"), order=dict(checks=["smoke"]),
                           artifact=dict(text="demo", sha256=digest(b"demo"), ticket="run-a"))
        self.path = self.file("packet.json", self.packet)
        self.log = self.file("run.txt", "one passed")
        self.receipt = dict(snapshot=self.packet["snapshot"], sha256=digest(b"demo"),
                            ticket="run-a", run="lab-one", results={"smoke": dict(
                                status="pass", count=1, command="example", exit_code=0,
                                evidence_sha256=digest(b"one passed"))})

    def file(self, name, data):
        path = self.root / name
        path.write_text(data if isinstance(data, str) else json.dumps(data))
        return path

    def submit(self, data, **overrides):
        params = dict(ticket="run-a", sha256=digest(b"demo"), checks=["smoke"],
                      actor="critic", author="builder", snapshot=self.packet["snapshot"])
        return validate_report(data, **(params | overrides))

    def cli(self, *args, success=True):
        result = subprocess.run([sys.executable, "-B", str(Path(__file__).resolve().parents[1] /
                                 "evidence.py"), self.path, *args], cwd=self.root, capture_output=True,
                                text=True, timeout=10)
        self.assertEqual(result.returncode == 0, success, (result.stdout, result.stderr))
        return result.stdout

    def test_report_is_bound_to_check_ids_ticket_snapshot_artifact_and_independent_actor(self):
        valid = self.submit(self.receipt)
        self.assertTrue(valid["passed"])
        self.assertEqual(valid["verifier"], "critic")
        for mismatch in (dict(ticket="other"), dict(snapshot=digest(b"changed")),
                         dict(sha256=digest(b"other")), dict(actor="builder"),
                         dict(checks=["smoke", "extra"]), dict(checks=["extra"])):
            with self.subTest(mismatch=mismatch), self.assertRaises(ValueError):
                self.submit(self.receipt, **mismatch)
        with self.assertRaises(ValueError):
            self.submit(self.receipt | {"verifier": "someone"})

    def test_checks_and_results_reject_malformed_or_ambiguous_claims(self):
        for checks in ([], ["ok", "ok"], ["../log"], [True], [None], "smoke"):
            with self.assertRaises(ValueError):
                validate_checks(checks)
        for change in (dict(exit_code=True), dict(count=0), dict(count=True), dict(command=" "),
                       dict(status="skip"), dict(status="fail"), dict(status=None),
                       dict(evidence_sha256=digest(b"")), dict(evidence_sha256="12"),
                       dict(exit_code=4), dict(count=-1), dict(extra="yes")):
            bad = copy.deepcopy(self.receipt)
            bad["results"]["smoke"].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.submit(bad)

    def test_nonpass_cannot_become_an_exemption(self):
        self.path = self.file("more.json", self.packet | {"order": {"checks": ["smoke", "risk"]}})
        for status in ("unverified", "inapplicable"):
            data = json.loads(self.cli("--run", "lab-one", "--result", "smoke", "0", "1",
                                       "example", self.log, "--" + status, "risk", "No fixture"))
            result = self.submit(data, checks=["smoke", "risk"])
            self.assertFalse(result["passed"])
            self.assertEqual(result["status"], status)
        failed = json.loads(self.cli("--run", "lab-one", "--result", "smoke", "1", "0",
                                     "example", self.log, "--unverified", "risk", "No fixture"))
        self.assertEqual(self.submit(failed, checks=["smoke", "risk"])["status"], "fail")

    def test_log_hash_and_no_command_execution(self):
        args = ("--run", "lab-one", "--result", "smoke", "0", "1")
        self.assertEqual(json.loads(self.cli(*args, "example", self.log)), self.receipt)
        data = json.loads(self.cli(*args, "touch would-have-executed", self.log))
        self.assertFalse((self.root / "would-have-executed").exists())
        path = self.file("receipt.json", data)
        check = ("--verify", path, "--log", "smoke", self.log)
        self.assertEqual(self.cli(*check).strip(), "pass")
        self.log.write_text("changed")
        self.cli(*check, success=False)
        self.cli("--verify", path, success=False)
        self.cli(*args, "", self.log, success=False)
        self.cli(*args, "example", self.log, "--unverified", "smoke", "uncertain", success=False)
        self.log.write_text("  ")
        self.cli(*args, "example", self.log, success=False)
        path.write_text('{"run":"first","run":"second"}')
        self.assertEqual(self.cli("--verify", path, success=False), "")

    def test_receipt_authoring_checks_packet_and_local_files(self):
        args = ("--run", "test-1", "--result", "smoke", "0", "1", "example")
        alias = self.root / "alias"
        alias.symlink_to(self.log)
        self.cli(*args, alias, success=False)
        self.packet["artifact"]["text"] = "changed since hashing"
        self.path = self.file("edited.json", self.packet)
        self.cli(*args, self.log, success=False)

    def test_ariadne_requires_separate_evidence_even_for_green_ci(self):
        summary = dict(task_id="17", run_id="run_93", ci=dict(passed=True, test_count=0, failures=0),
                       walkthrough="untrusted text", pr_url="private")
        source = self.file("summary.json", summary)
        upstream = ("--ariadne", source, "17", "run_93")
        args = ("--run", "lab-one", *upstream)
        self.cli(*args, success=False)
        missing = json.loads(self.cli(*args, "--unverified", "smoke", "No command evidence"))
        self.assertEqual(self.submit(missing)["status"], "unverified")
        check = ("--result", "smoke", "0", "1", "example", self.log)
        self.cli(*args, *check[:4], " ", self.log, success=False)
        output = self.cli(*args, *check)
        self.assertNotIn("private", output)
        self.assertNotIn("untrusted", output)
        self.assertTrue(self.submit(json.loads(output))["passed"])
        report = self.file("receipt.json", output)
        inspect = ("--verify", report, "--log", "smoke", self.log, *upstream)
        self.cli(*inspect)
        for task, run in (("wrong", "run_93"), ("17", "other")):
            self.cli("--run", "lab-one", "--ariadne", source, task, run, *check, success=False)
        summary["ci"]["failures"] = 1
        self.file("summary.json", summary)
        self.cli(*inspect, success=False)
        data = json.loads(self.cli(*args, *check))
        self.assertEqual(self.submit(data)["status"], "fail")
        summary["ci"]["passed"] = "yes"
        self.file("summary.json", summary)
        self.cli(*args, *check, success=False)
