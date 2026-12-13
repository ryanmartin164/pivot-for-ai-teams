"""Optional, owner-initiated GitHub commit status for a pinned revision."""
from hashlib import sha256
from http.client import HTTPSConnection
import json
import os

from governance import acceptance


def preview(state):
    repo = state["config"].get("status_repo")
    if not repo:
        raise ValueError("commit status publication disabled")
    order = state["order"] or {}
    if not order.get("commit") or not order.get("checks"):
        raise ValueError("order must pin a commit and external checks")
    outcome = "pending"
    if acceptance(state):
        outcome = "success"
    elif state["phase"] == "closed" and state["results"][-1]["outcome"] == "stopped":
        outcome = "failure"
    description = {"pending": "Awaiting current acceptance", "failure": "Order stopped",
                   "success": "Verified and accepted by the owner"}[outcome]
    body = dict(context="pivot/acceptance", description=description, state=outcome)
    receipt = dict(repo=repo, commit=order["commit"], body=body, revision=state["revision"])
    pin = sha256(json.dumps(receipt, sort_keys=True).encode()).hexdigest()
    return dict(receipt, sha256=pin)


def publish(state, expected):
    receipt = preview(state)
    if expected != receipt["sha256"]:
        raise ValueError("status preview changed")
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        raise ValueError("missing status credential")
    path = f"/repos/{receipt['repo']}/statuses/{receipt['commit']}"
    headers = {"Authorization": "Bearer " + token, "User-Agent": "pivot-for-ai-teams",
               "Accept": "application/vnd.github+json", "Content-Type": "application/json"}
    connection = HTTPSConnection("api.github.com", timeout=15)
    try:
        connection.request("POST", path, json.dumps(receipt["body"]), headers)
        response = connection.getresponse()
        if response.status != 201:
            raise ValueError(f"GitHub returned {response.status}, check status before retry")
        result = json.loads(response.read())
        if not all(result.get(k) == v for k, v in receipt["body"].items()):
            raise ValueError("status not confirmed, check GitHub before retry")
        return dict(receipt, id=result["id"])
    finally:
        connection.close()
