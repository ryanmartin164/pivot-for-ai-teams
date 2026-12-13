"""A deterministic worker starting with only a project path and its credential."""
import json
from pathlib import Path
import subprocess
import sys

cli = [sys.executable, str(Path(__file__).resolve().parents[1] / "relay.py"), sys.argv[1]]
packet = json.loads(subprocess.check_output([*cli, "packet"]))
assert packet["phase"] == "working"
checkpoint = packet["checkpoint"]
assert checkpoint["draft"] and checkpoint["next"]
result = dict(ticket=packet["ticket"]["ticket"], path=packet["order"]["path"],
              text=checkpoint["draft"], finding="Recovered the draft from project memory.")
subprocess.run([*cli, "submit", json.dumps(result), "--key", sys.argv[2],
                "--at", str(packet["revision"])], check=True, stdout=subprocess.DEVNULL)
