"""Opt-in, one-way update of a pre-existing dedicated dashboard issue."""
from hashlib import sha256
from http.client import HTTPSConnection
import json
import os

from views import brief


def sync(state, expected):
    target = state["config"]["github_issue"]
    if not target:
        raise ValueError("publication disabled")
    body = brief(state)
    if sha256(body.encode()).hexdigest() != expected:
        raise ValueError("preview changed")
    repo, number = target.split("#")
    path = f"/repos/{repo}/issues/{number}"
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        raise ValueError("missing issue credential")
    headers = {"Authorization": "Bearer " + token, "User-Agent": "pivot-for-ai-teams",
               "Accept": "application/vnd.github+json", "Content-Type": "application/json"}
    connection = HTTPSConnection("api.github.com", timeout=15)

    def request(method, payload=None):
        connection.request(method, path, payload, headers)
        response = connection.getresponse()
        raw = response.read()
        if response.status != 200:
            raise ValueError(f"GitHub returned {response.status}, check issue before retry")
        return json.loads(raw)

    try:
        issue = request("GET")
        if "pull_request" in issue or issue["title"] != "Mission Control [managed]":
            raise ValueError("use a dedicated managed issue")
        changed = issue["body"] != body
        if changed and request("PATCH", json.dumps({"body": body}))["body"] != body:
            raise ValueError("sync not confirmed")
        return dict(issue=target, changed=changed, sha256=expected)
    finally:
        connection.close()
