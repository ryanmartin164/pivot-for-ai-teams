"""Exercise both hook commands in temporary checkouts using synthetic host inputs."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib
import unittest

import pivot
from examples.demo import template

HOME = Path(__file__).resolve().parents[1]
METHODS = HOME / "integrations/methods"
CLI = [sys.executable, "-I", "-B", str(METHODS / "bridge.py")]


class MethodGates(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        self.project, self.vault = root / "controller", root / "keys"
        self.repo, self.pin = root / "example app", root / "pin.json"
        self.plan = self.repo / "specs/001-notice"
        self.plan.mkdir(parents=True)
        (self.repo / ".specify").mkdir()
        (self.repo / ".specify/feature.json").write_text(
            '{"feature_directory": "specs/001-notice"}')
        for file in ("spec.md", "plan.md", "tasks.md"):
            (self.plan / file).write_text("# Notice\n## Constraints\n$(touch injected)\n")
        self.story = self.repo / "1-1-notice.md"
        self.story.write_text("# Notice\nApproved. $(touch injected)\n")
        self.env = {k: v for k, v in os.environ.items()
                    if not k.startswith(("BMAD_LOOP_", "PIVOT_", "SPECIFY_"))}
        self.env.update(PIVOT_HOME=str(HOME), PIVOT_RUN=str(self.pin),
                        PIVOT_REQUEST="Time, please. $(touch injected)",
                        BMAD_LOOP_STAGE="pre_story", BMAD_LOOP_RUN_ID="run-1",
                        BMAD_LOOP_REPO_ROOT=str(self.repo), BMAD_LOOP_WORKTREE=str(self.repo),
                        BMAD_LOOP_STORY_KEY=self.story.stem, BMAD_LOOP_SPEC_FILE=str(self.story))
        pivot.initialize(self.project, self.vault, template("project"))

    def invoke(self, *args, ok=True, env=None, cwd=None):
        proc = subprocess.run(args, cwd=cwd or self.repo, env=self.env | (env or {}),
                              text=True, capture_output=True, timeout=10)
        self.assertEqual(proc.returncode == 0, ok, (args, proc.stdout, proc.stderr))
        self.assertFalse((self.repo / "injected").exists())
        return proc.stdout

    def packet(self):
        return pivot.run(self.project, "packet")

    def act(self, who, verb, payload=None):
        p = self.packet()
        return pivot.run(self.project, verb, payload, at=p["revision"], epoch=p["epoch"],
                         key=self.vault / (who + ".key"))

    def dispatch(self, *args):
        order = json.loads(self.invoke(*CLI, "prepare", *args, "--order",
                                       HOME / "templates/work-order.json"))
        self.assertEqual(order["checks"], ["ci"])
        self.assertNotIn("injected", json.dumps(order))
        self.act("planner", "propose", order)
        self.act("sponsor", "decide", template("decision"))
        self.act("lead", "claim")
        self.act("lead", "dispatch", template("dispatch"))
        self.pin.write_text(self.invoke(*CLI, "pin", self.project, "--key", self.vault / "lead.key"))

    def test_overlay_rechecks_request_plan_and_feature_before_one_start(self):
        yaml = (METHODS / "pivot.yml").read_text()
        self.assertTrue(yaml.startswith("id: pivot\n"))
        for expected in ("extends: speckit", "insert_after: tasks", "insert_before: implement",
                         "id: pivot-plan-review", "id: pivot-begin",
                         'PIVOT_REQUEST: "{{ inputs.spec }}"', "strict: true"):
            self.assertIn(expected, yaml)
        cmd = yaml.split("run: '")[1].split("'")[0]
        self.dispatch("speckit", self.plan, "--request", self.env["PIVOT_REQUEST"])
        before = self.packet()
        self.invoke(*CLI, "gate", "speckit", "--preview")
        self.invoke("sh", "-c", cmd, ok=False, env={"PIVOT_HOME": "."})
        self.invoke("sh", "-c", cmd, ok=False, env={"PIVOT_REQUEST": "Other task"})
        self.invoke("sh", "-c", cmd, ok=False, env={"SPECIFY_FEATURE_DIRECTORY": "elsewhere"})
        tasks = self.plan / "tasks.md"
        original = tasks.read_bytes()
        tasks.write_bytes(original.replace(b"\n", b"\r\n"))
        self.invoke("sh", "-c", cmd, ok=False)
        tasks.write_bytes(original)
        constitution = self.repo / ".specify/memory/constitution.md"
        constitution.parent.mkdir()
        constitution.write_text("New principle")
        self.invoke("sh", "-c", cmd, ok=False)
        constitution.unlink()
        self.assertEqual(before["revision"], self.packet()["revision"])
        self.invoke("sh", "-c", cmd)
        self.invoke("sh", "-c", cmd, ok=False)
        self.assertEqual(self.packet()["execution"]["ticket"], "attempt-1")
        self.assertEqual(self.packet()["revision"], before["revision"] + 1)

    def test_bmad_hook_refuses_empty_wrong_or_replayed_context(self):
        plugin = tomllib.loads((METHODS / "plugin.toml").read_text())
        self.assertEqual(plugin["plugin"]["name"], "pivot")
        self.assertEqual(plugin["plugin"]["version"], "1.1.0")
        self.assertEqual(plugin["plugin"]["api_version"], 1)
        hook = plugin["hooks"]["pre_story"]
        self.assertIs(hook["blocking"], True)
        self.assertIs(hook["fail_closed"], True)
        launch = ["sh", "-c", hook["cmd"]]
        self.invoke(*launch, ok=False)
        self.dispatch("bmad", self.story, "--unit", self.story.stem)
        for k, value in (("STORY_KEY", "other"), ("STAGE", "post_story"), ("RUN_ID", ""),
                         ("SPEC_FILE", ""), ("SWEEP_BUNDLE", "1"), ("WORKTREE", "/")):
            self.invoke(*launch, ok=False, env={"BMAD_LOOP_" + k: value})
        self.assertIsNone(self.packet()["execution"])
        self.invoke(*launch)
        self.invoke(*launch, ok=False)
        self.assertEqual(self.packet()["last_event"], "begin")

    def test_isolated_bmad_ticket_needs_matching_initiative_and_spec(self):
        self.dispatch("bmad", self.story, "--unit", "calendar-1.1")
        tree = self.repo.parent / "isolated"
        tree.mkdir()
        copied = tree / self.story.name
        env = dict(BMAD_LOOP_TICKET_REF="1.1", BMAD_LOOP_INITIATIVE="calendar",
                   BMAD_LOOP_WORKTREE=str(tree), BMAD_LOOP_SPEC_FILE=str(copied))
        copied.write_text("Changed")
        self.invoke(*CLI, "gate", "bmad", env=env, cwd=tree, ok=False)
        copied.write_bytes(self.story.read_bytes())
        self.invoke(*CLI, "gate", "bmad", env=env | {"BMAD_LOOP_INITIATIVE": "other"},
                    cwd=tree, ok=False)
        self.invoke(*CLI, "gate", "bmad", env=env, cwd=tree)

    def test_bmad_method_without_loop_uses_explicit_story_and_unit(self):
        del self.env["BMAD_LOOP_STAGE"]
        self.dispatch("bmad", self.story, "--unit", self.story.stem)
        args = [*CLI, "gate", "bmad", "--story", self.story, "--unit"]
        self.invoke(*args, "another", ok=False)
        self.invoke(*args, self.story.stem, "--preview")
        self.assertIsNone(self.packet()["execution"])
        self.invoke(*args, self.story.stem)
        self.assertEqual(self.packet()["last_event"], "begin")

    def test_wrong_role_stale_pin_and_strategic_pause_deny_launch(self):
        self.dispatch("bmad", self.story, "--unit", self.story.stem)
        pin = json.loads(self.pin.read_text())
        for changes in (dict(key=str(self.vault / "sponsor.key")), dict(ticket="later"),
                        dict(epoch=0), dict(order="other"), dict(snapshot="")):
            self.pin.write_text(json.dumps(pin | changes))
            self.invoke(*CLI, "gate", "bmad", ok=False)
        self.pin.write_text(json.dumps(pin))
        self.act("scout", "signal", template("risk"))
        self.invoke(*CLI, "gate", "bmad", ok=False)
        self.assertIsNone(self.packet()["execution"])

    def test_competing_starts_and_lead_recovery_keep_one_execution(self):
        self.dispatch("bmad", self.story, "--unit", self.story.stem)

        def launch():
            return subprocess.run([*CLI, "gate", "bmad"], cwd=self.repo, env=self.env,
                                  capture_output=True, timeout=10).returncode

        with ThreadPoolExecutor(max_workers=2) as pool:
            exits = [pool.submit(launch) for _ in range(2)]
        self.assertEqual(sorted(task.result() for task in exits), [0, 1])
        recorded = self.packet()["execution"]
        self.act("sponsor", "assign", template("assignment", role="orchestrator", to="relief"))
        self.act("relief", "claim")
        self.act("relief", "resume", template("resume"))
        self.assertEqual(self.packet()["execution"], recorded)
        self.invoke(*CLI, "pin", self.project, "--key", self.vault / "relief.key", ok=False)

    def test_no_instructions_authority_or_path_escape_in_source(self):
        args = [*CLI, "prepare", "bmad", self.story, "--unit", self.story.stem]
        info = json.loads(self.invoke(*args))
        self.assertEqual(info["untrusted_headings"][self.story.name], ["# Notice"])
        self.assertEqual(self.packet()["phase"], "planning")
        order = self.repo / "order.json"
        for fields in (dict(checks=[]), dict(binding=info["binding"]), dict(choice="authorize")):
            order.write_text(json.dumps(template("work-order", **fields)))
            self.invoke(*args, "--order", order, ok=False)
        order.write_text(json.dumps(template("work-order", checks=["units", "schema"])))
        self.assertEqual(json.loads(self.invoke(*args, "--order", order))["checks"],
                         ["units", "schema"])
        outside = self.story.rename(self.repo.parent / "outside.md")
        self.story.symlink_to(outside)
        self.invoke(*args, ok=False)
        self.invoke(*CLI, "prepare", "bmad", outside, "--unit", self.story.stem, ok=False)
        self.invoke(*CLI, "prepare", "speckit", self.plan, ok=False)
