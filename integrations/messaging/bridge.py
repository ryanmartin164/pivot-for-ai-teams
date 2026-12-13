"""Opt-in direct notices. No agent text, credentials or commands in the message."""
import hmac
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from urllib.parse import urlsplit

import pivot


# A notice invites a human or agent to consult the authoritative packet.
TOPICS = {
    "review": ("reviewer", "verified"),
    "reconsider": ("architect", "reflection"),
    "handover": ("orchestrator", None),
    "attention": (None, None),
}
PROTOCOL = "pivot.notice.v1"
LEGACY_PROTOCOL = "seldon.notice.v1"  # Existing projects keep their deduplication keys.
UNCERTAIN = "Delivery unknown. Check the recipient's inbox before any further action."
ROUTING = ("RELAY_AGENT_TOKEN", "RELAY_WORKSPACE_KEY", "RELAY_BASE_URL")


def notice(project, role, topic):
    p = pivot.run(project, "packet")
    if role not in pivot.ROLES or topic not in TOPICS:
        raise ValueError("Unknown role or topic")
    target, phase = TOPICS[topic]
    if (target and target != role) or (phase and phase != p["phase"]):
        raise ValueError("Topic incompatible with the role or current phase")
    recipient = p["roles"][role]
    if not pivot.identifier(recipient):
        raise ValueError("Invalid recipient")
    protocol = LEGACY_PROTOCOL if pivot.store_for(project).name == ".relay" else PROTOCOL
    body = dict(protocol=protocol, role=role, topic=topic)
    # Bind to one project state and address, without exposing the packet digest.
    body["id"] = pivot.digest(pivot.encode([body, recipient, p["snapshot"]]))
    return dict(recipient=recipient, body=body)


def _https_origin(url):
    try:
        parts = urlsplit(url)
        return (parts.scheme == "https" and parts.hostname and parts.port != 0
                and parts.username is None and parts.path in ("", "/")
                and not parts.query and not parts.fragment and "\\" not in url
                and not any(c.isspace() for c in url))
    except ValueError:
        return False


def _preview(project, role, topic, env):
    proposed = notice(project, role, topic)
    # Bind local confirmation to the exact route and sender without transmitting it.
    token, workspace, url = (env.get(k, "") for k in ROUTING)
    if (token and workspace and token == token.strip() and workspace == workspace.strip()
            and _https_origin(url)):
        material = pivot.encode([proposed, workspace, url]).encode()
        proposed["confirm"] = hmac.digest(token.encode(), material, "sha256").hex()
    return proposed


def preview(project, role, topic):
    return _preview(project, role, topic, os.environ.copy())


def reserve(project, direction, notice_id):
    # No state rollover or automatic retry after a crash or lost response.
    path = pivot.store_for(project)
    directory = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fd = os.open(f"notice-{direction}-{notice_id}", os.O_CREAT | os.O_EXCL | os.O_WRONLY,
                     0o600, dir_fd=directory)
        os.close(fd)
        os.fsync(directory)
    except FileExistsError:
        raise ValueError("Duplicate notice. Inspect the existing attempt.") from None
    finally:
        os.close(directory)


def send(project, role, topic, confirm):
    """Perform one explicit CLI enqueue attempt after checking the operator's preview."""
    env = {k: v for k, v in os.environ.copy().items() if k in ("PATH", "HOME", *ROUTING)}
    proposed = _preview(project, role, topic, env)
    recipient, body = proposed["recipient"], proposed["body"]
    cli = shutil.which("agent-relay", path=env.get("PATH", ""))
    if not cli or "confirm" not in proposed:
        raise ValueError("Configure Agent Relay CLI and " + ", ".join(ROUTING) + " (HTTPS origin)")
    if confirm != proposed["confirm"]:
        raise ValueError("Notice or destination changed. Review a new preview.")
    # Do not let the CLI discover project-local data, pins or dotenv files.
    argv = [os.path.abspath(cli), "message", "dm", "send", recipient,
            json.dumps(body, separators=(",", ":")), "--mode", "wait"]
    with tempfile.TemporaryDirectory() as work:
        reserve(project, "attempt", body["id"])
        try:
            result = subprocess.run(argv, cwd=work, env=env, stdin=subprocess.DEVNULL,
                                    capture_output=True, timeout=30, check=True)
            receipt = pivot.decode(result.stdout)
            delivery = receipt["delivery"]
            message_id = receipt.get("messageId") or receipt.get("id")
            if (delivery["status"] != "queued_unconfirmed" or delivery["mode"] != "wait"
                    or delivery["requestedRecipient"] != recipient
                    or delivery["resolvedRecipient"] != recipient
                    or delivery["directoryMatched"] is not True
                    or not isinstance(message_id, str)
                    or any(env[k] in message_id for k in ROUTING)
                    or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,159}", message_id)):
                raise ValueError(UNCERTAIN)
        except (OSError, subprocess.SubprocessError, KeyError, TypeError, ValueError, RecursionError):
            # The CLI might have already sent the DM. Never echo raw CLI output.
            raise ValueError(UNCERTAIN) from None
    return dict(status="queued_unconfirmed", message_id=message_id, notice_id=body["id"])


def receive(project, role, raw):
    """Check the text of a single DM against current project state without acting."""
    if len(raw) > 512:
        raise ValueError("Expected only the body of a PIVOT notice")
    try:
        body = pivot.decode(raw)
    except (ValueError, RecursionError):
        raise ValueError("Invalid notice") from None
    if type(body) is not dict or type(body.get("topic")) is not str:
        raise ValueError("Invalid notice")
    expected = notice(project, role, body["topic"])["body"]
    if body != expected:
        raise ValueError("Stale, misdirected or altered notice. Consult the current packet.")
    reserve(project, "seen", expected["id"])
    return dict(status="advisory", topic=expected["topic"], role=role,
                next="Read the current packet. This notice grants no permission.")
