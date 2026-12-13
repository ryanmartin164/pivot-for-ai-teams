"""Two real local test runs, simulated project roles, one bounded owner decision."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))
from examples.demo import template
from relay import initialize, run


SOURCE = """def local_hour(utc_hour, offset):
    return (utc_hour + offset) % 24
"""

# The demo owns both test programs. Never take a command or source from a packet.
TESTS = {
    "boundaries": """
for utc, offset, expected in [(0, -1, 23), (12, 0, 12), (23, 1, 0)]:
    check(utc, offset, expected)
""",
    "calendar": """
from datetime import datetime, timedelta
for utc in range(24):
    for offset in range(-12, 15):
        shifted = datetime(2025, 1, 1, utc) + timedelta(hours=offset)
        check(utc, offset, shifted.hour)
""",
}
HARNESS = """from runpy import run_path
local_hour = run_path("clock.py")["local_hour"]
def check(utc, offset, expected):
    actual = local_hour(utc, offset)
    print("checked", utc, offset, expected, actual)
    if expected != actual:
        raise AssertionError("wrong hour")
"""


def receipt(root, packet, method):
    artifact = packet["artifact"]
    if (artifact["path"] != "clock.py" or artifact["text"] != SOURCE
            or artifact["sha256"] != hashlib.sha256(SOURCE.encode()).hexdigest()):
        raise ValueError("Only the bundled clock fixture can run")
    folder = root / method
    folder.mkdir()
    (folder / "packet.json").write_text(json.dumps(packet))
    (folder / "clock.py").write_bytes(SOURCE.encode())
    (folder / "check.py").write_text(HARNESS + TESTS[method])
    result = subprocess.run([sys.executable, "-I", "-S", "-B", "check.py"], cwd=folder,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=10)
    (folder / "test.log").write_bytes(result.stdout)
    count = sum(line.startswith(b"checked ") for line in result.stdout.splitlines())
    print(f"    {method}: {count} cases, exit {result.returncode}")
    return json.loads(subprocess.check_output([
        sys.executable, "-I", "-S", "-B", str(BASE / "evidence.py"), "packet.json",
        "--run", method, "--result", "local-hour", str(result.returncode), str(count),
        f"python3 -I -S -B check.py ({method})", "test.log",
    ], cwd=folder, timeout=10))


def demo(root):
    project, vault = root / "project", root / "private"
    initialize(project, vault, template("project", paths=["clock.py"],
        vision="Help remote workshop visitors choose the right start time.",
        measure="Visitors join on the correct day and hour.",
        constraints="Test a synthetic helper offline. No deployment."))

    def act(actor, action, data=None):
        p = run(project, "packet")
        result = run(project, action, data, key=vault / (actor + ".key"),
                     at=p["revision"], epoch=p["epoch"])
        print(f"{actor:8} {action:10} {result['phase']}")
        return result

    act("planner", "propose", template("strategic-order"))
    act("sponsor", "decide", template("decision", reason="Test the helper offline."))
    act("lead", "claim")
    act("lead", "dispatch", template("dispatch", next="Submit the hour helper."))
    act("builder", "submit", template("submission", path="clock.py", text=SOURCE,
        finding="Returns the hour only. Midnight can change the date."))
    packet = act("lead", "verify")
    for actor, action, method in [("critic", "attest", "boundaries"),
                                  ("scout", "reproduce", "calendar")]:
        packet = act(actor, action, receipt(root, packet, method))
        if packet["phase"] == "reflection":
            raise RuntimeError("Verification failed. Architect must reconsider.")
    act("critic", "review", template("review", challenge="Can a correct hour mislead?",
        evidence="Both runs passed. The helper cannot distinguish yesterday from today.",
        recommendation="Accept the arithmetic only. Keep it off the registration page."))
    act("planner", "assess", template("assessment", direction="continue",
        finding="Whole-hour conversion works.", impact="Visitor success remains untested.",
        options="Keep the helper, switch to a calendar or stop.",
        recommendation="Keep the tested helper for later evaluation.",
        failure_scenario="A visitor sees 23:00 and joins a day late.",
        experiment="Ask visitors to select the correct date for a midnight crossing."))
    final = act("sponsor", "decide", template("decision", choice="accept",
        reference="accept-helper", reason="Accept the helper only. No release."))
    print("Helper", final["recent_results"][-1]["outcome"])
    print("Still untested:", final["assessment"]["failure_scenario"])
    return final


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        demo(Path(directory))
