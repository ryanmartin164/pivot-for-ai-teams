"""A synthetic tabletop exercise. No network, installed agents or model calls."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))
from pivot import initialize, run, Refused


def template(name, **overrides):
    return json.loads((BASE / "templates" / (name + ".json")).read_text()) | overrides


def demo(root):
    project, vault = root / "project", root / "private"
    initialize(project, vault, template("project"))

    def do(actor, verb, data=None):
        p = run(project, "packet")
        result = run(project, verb, data, at=p["revision"], key=vault / (actor + ".key"),
                     epoch=p["epoch"])
        print(f"{result['revision']:2}  {actor:15} {verb:12} {result['phase']}")
        return result

    def decision(choice, reason):
        do("sponsor", "decide", dict(choice=choice, reason=reason,
           reference=f"vote-{run(project, 'packet')['revision']}"))

    do("planner", "propose", template("work-order"))
    decision("authorize", "Try a local draft.")
    do("lead", "claim")
    do("lead", "dispatch", template("dispatch"))
    do("builder", "checkpoint", template("checkpoint"))
    print("    Session ends. Replacement lead and builder receive only project records and keys.")
    do("sponsor", "assign", template("assignment", role="orchestrator", to="relief"))
    do("sponsor", "assign", template("assignment"))
    do("relief", "claim")
    previous = run(project, "packet")["checkpoint"]
    do("relief", "resume", template("resume") | {k: previous[k] for k in template("checkpoint")} |
       {"done": "Checked the open ticket.", "next": "Recover the existing draft."})
    subprocess.run([sys.executable, str(BASE / "examples/replacement.py"), str(project),
                    str(vault / "second-builder.key")], check=True)
    print("10  second-builder  submit       submitted (fresh process)")
    verified = do("relief", "verify")
    assert verified["verification"]["passed"]
    do("critic", "review", template("review"))
    do("scout", "research", template("research"))
    do("planner", "assess", template("assessment"))
    try:
        decision("accept", "All the literal checks passed.")
    except Refused as exc:
        assert "acceptance" in str(exc)
        print("    BLOCKED. The draft passes, but a remote visitor could miss the workshop.")
    else:
        raise AssertionError("pivot bypassed")
    decision("stop", "Local time alone fails the remote audience.")
    do("planner", "reframe", template("reframe"))
    decision("adopt", "Remote visitors must be included.")
    do("planner", "propose", template("work-order", id="notice-2",
       outcome="Unambiguous start time", assumption="Visitors recognize UTC.",
       alternative="Use a localized calendar", stop_if="Readers cannot interpret UTC.",
       acceptance="Workshop and explicit UTC time", contains=["Workshop", "10:00 UTC"],
       next="Check the zone with a remote reader."))
    decision("authorize", "Test an explicit zone in a new draft.")
    do("relief", "claim")
    do("relief", "dispatch", template("dispatch", ticket="attempt-2"))
    do("second-builder", "submit", template("submission", ticket="attempt-2",
       text="Workshop at 10:00 UTC", finding="Zone is explicit."))
    do("relief", "verify")
    do("critic", "review", template("review", challenge="Will readers understand UTC?",
       evidence="UTC follows the hour. No local conversion is promised.",
       recommendation="Accept the draft only and test comprehension separately."))
    do("planner", "assess", template("assessment", direction="continue",
       finding="The instant is explicit.", impact="Remote visitors can convert it.",
       options="Keep UTC or offer localization.", recommendation="Accept this draft only."))
    decision("accept", "Draft accepted. User comprehension remains untested.")
    final = run(project, "packet")
    assert [r["outcome"] for r in final["recent_results"]] == ["stopped", "accepted"]
    print("    Accepted draft:", final["artifact"]["text"])
    print((project / ".pivot/MISSION_CONTROL.md").read_text())
    return final


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        demo(Path(folder))
