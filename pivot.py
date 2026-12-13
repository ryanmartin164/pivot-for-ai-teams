#!/usr/bin/env python3
"""PIVOT for AI Teams — Protecting Intent and Vision Over Time."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import sys
import tempfile
import time

import evidence
import governance as policy
from views import render, packet, snapshot, checks

BASE = Path(__file__).resolve().parent
VERSION = "1.1.0"
ROLES = {"owner", "architect", "orchestrator", "researcher", "implementer", "reviewer"}
CONFIG = "vision measure constraints roles alternates budget lease_seconds paths github_issue"
PLAN = "id outcome assumption alternative stop_if scope acceptance path contains excludes limit next"
FIELDS = {
    "begin": "ticket binding", "escalate": "reason", "attest": "", "reproduce": "",
    "reframe": "vision measure constraints evidence tradeoff",
    "propose": PLAN, "decide": "choice reason reference", "assign": "role to reason",
    "dispatch": "ticket units next", "submit": "ticket path text finding",
    "review": "verdict challenge evidence recommendation",
    "assess": "direction finding impact options recommendation",
    "signal": "observation evidence impact next", "research": "finding evidence next",
    "checkpoint": "done evidence blockers questions next avoid draft",
    "resume": "done evidence blockers questions next avoid draft workers changes costs",
    "beat": "evidence next", "reconcile": "ticket reason",
    "claim": "", "release": "", "verify": "",
}
PERMISSION = {
    "begin": "orchestrator", "attest": "reviewer", "reproduce": "researcher",
    "reframe": "architect",
    "propose": "architect", "assess": "architect", "research": "researcher",
    "assign": "owner", "decide": "owner", "reconcile": "owner",
    "claim": "orchestrator", "release": "orchestrator", "verify": "orchestrator",
    "dispatch": "orchestrator", "resume": "orchestrator", "beat": "orchestrator",
    "review": "reviewer", "submit": "implementer",
}
NEXT = {
    "awaiting_attestation": "Reviewer supplies an independent test receipt for all frozen checks.",
    "awaiting_reproduction": "Researcher independently repeats the checks and records the result.",
    "vision": "Owner adopts or declines the proposed change in direction.",
    "planning": "Architect proposes a bounded test of the vision.",
    "proposed": "Owner authorizes or declines the proposed scope.",
    "ready": "Lead claims or renews the lease and dispatches one ticket.",
    "working": "Assigned builder recovers and submits the outstanding ticket.",
    "submitted": "Lead runs the frozen checks against the recorded artifact.",
    "verified": "Independent reviewer challenges the result and its assumptions.",
    "reflection": "Architect weighs the evidence against the project outcome.",
    "decision": "Owner decides whether to accept, resume or stop.",
    "closed": "Architect may propose a new order. No further work is authorized.",
}


class Refused(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise Refused(message)


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def encode(value):
    return json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False) + "\n"


def unique(pairs):
    result = {}
    for key, val in pairs:
        require(key not in result, "duplicate field")
        result[key] = val
    return result


def decode(text):
    def invalid(value):
        raise Refused("non-finite number")
    return json.loads(text, object_pairs_hook=unique, parse_constant=invalid)


def identifier(value):
    return isinstance(value, str) and re.fullmatch(r"[a-z][a-z0-9-]{0,47}", value)


def number(value, high=10**9):
    return type(value) is int and 0 < value <= high


def form(data, fields, optional=()):
    required = set(fields.split())
    require(type(data) is dict and required <= set(data) <= required | set(optional),
            "expected fields: " + fields)
    special = {"roles", "alternates", "budget", "lease_seconds", "paths", "github_issue",
               "contains", "excludes", "limit", "units", "checks", "risks", "binding",
               "lightweight_paths", "strategic_units"}
    for field, value in data.items():
        if field not in special:
            require(type(value) is str and value.strip() and "\x00" not in value and
                    len(value.encode()) <= (65536 if field in {"text", "draft"} else 2000),
                    "invalid or empty field: " + field)


def validate(config):
    form(config, CONFIG, {"lightweight_paths", "strategic_units", "status_repo"})
    roles = config["roles"]
    require(type(roles) is dict and set(roles) == ROLES, "six roles required")
    require(type(config["alternates"]) is list, "invalid alternates")
    names = list(roles.values()) + config["alternates"]
    require(all(map(identifier, names)) and len(names) == len(set(names)), "use distinct agent IDs")
    require(number(config["budget"]) and number(config["lease_seconds"], 86400), "invalid cap or lease")
    paths = config["paths"]
    require(type(paths) is list and paths and all(type(p) is str and
            re.fullmatch(r"[a-z][a-z0-9_-]{0,63}\.(txt|md|json|py)", p) for p in paths),
            "use simple artifact filenames")
    issue = config["github_issue"]
    if "status_repo" in config:
        repo = config["status_repo"]
        require(re.fullmatch(r"[A-Za-z0-9-]+/[A-Za-z0-9_.-]+", repo) and
                repo.split("/")[1] not in {".", ".."}, "invalid status repository")
    light = config.get("lightweight_paths", [])
    require(type(light) is list and all(p in paths and p.endswith((".txt", ".md")) for p in light),
            "lightweight paths must be approved text or Markdown files")
    require(number(config.get("strategic_units", 1)), "invalid strategic threshold")
    require(issue is None or (type(issue) is str and re.fullmatch(
        r"[A-Za-z0-9-]+/[A-Za-z0-9_.-]+#[1-9][0-9]*", issue) and
        issue.split("/")[1].split("#")[0] not in {".", ".."}), "invalid issue")
    return names


def atomic(directory, name, text):
    fd, tmp = tempfile.mkstemp(dir=directory)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as out:
            out.write(text)
            out.flush()
            os.fsync(out.fileno())
        os.replace(tmp, directory / name)
    finally:
        Path(tmp).unlink(missing_ok=True)


def save(store, state, now):
    atomic(store, "tracker.json", encode(state))
    try:
        for name, content in render(state, now, store.name).items():
            atomic(store, name, content)
    except OSError:
        print("Record committed. Run refresh to rebuild views.", file=sys.stderr)


def store_for(root):
    """Use a prior project in place, without creating competing records."""
    root = Path(root).resolve()
    existing = [p for p in (root / ".pivot", root / ".relay") if p.exists() or p.is_symlink()]
    require(len(existing) < 2, "both .pivot and .relay exist, reconcile project records first")
    return existing[0] if existing else root / ".pivot"


def initialize(root, keys, config):
    names = validate(config)
    root, keys = Path(root).resolve(), Path(keys).resolve()
    require(not keys.is_relative_to(root) and not root.is_relative_to(keys),
            "keep new key vault outside the project")
    store = store_for(root)
    require(not store.exists() and not store.is_symlink(), "already initialized")
    keys.mkdir(mode=0o700)
    fingerprints = {}
    for name in names:
        secret = secrets.token_hex(32)
        atomic(keys, name + ".key", secret + "\n")
        fingerprints[name] = digest(secret)
    store.mkdir(mode=0o700, parents=True)
    shutil.copytree(BASE / "templates", store / "templates")
    shutil.copyfile(BASE / "templates/AGENTS.md", store / "AGENTS.md")
    state = dict(version=2, revision=0, material_revision=0, config=config, fingerprints=fingerprints,
                 charter={k: config[k] for k in ("vision", "measure", "constraints")},
                 proposed_charter=None, charter_decision=None,
                 roles=config["roles"].copy(), phase="planning", order=None, spent=0,
                 epoch=0, lease=None, events=[], ticket=None, resume_required=False,
                 results=[], checkpoint=None, research=[], risks=[], artifact=None,
                 verification=None, review=None, assessment=None, authorization=None,
                 mode="standard", mode_reasons=[], failures=0, execution=None,
                 attestation=None, reproduction=None, quarantine=None, interruption=None)
    save(store, state, int(time.time()))
    return state


def actor_for(state, key):
    require(key, "key required")
    fingerprint = digest(Path(key).read_text().strip())
    actor = next((k for k, v in state["fingerprints"].items() if v == fingerprint), None)
    require(actor, "unknown credential")
    return actor


def validate_plan(s, data):
    require(identifier(data["id"]) and not any(e["order"] == data["id"] for e in s["events"]),
            "new order ID required")
    require(data["path"] in s["config"]["paths"], "outside allowed workspace")
    require(number(data["limit"], s["config"]["budget"] - s["spent"]), "over budget")
    for key in ("contains", "excludes"):
        values = data[key]
        require(type(values) is list and all(type(x) is str and x.strip() and len(x) <= 500
                                            for x in values), "invalid check")
    require(data["contains"] and not any(b in a for a in data["contains"]
                                        for b in data["excludes"]), "empty or conflicting checks")
    try:
        if "checks" in data:
            evidence.validate_checks(data["checks"])
        return policy.select_mode(data, s["config"])
    except ValueError as exc:
        raise Refused(str(exc)) from exc


def decide(s, d):
    choice, phase = d["choice"], s["phase"]
    require(not any(e["action"] == "decide" and e["data"]["reference"] == d["reference"]
                    for e in s["events"]), "duplicate decision reference")
    if phase == "vision":
        require(choice in {"adopt", "decline"}, "decide on the vision first")
        if choice == "adopt":
            s["charter"] = {k: s["proposed_charter"][k] for k in s["charter"]}
            s["charter_decision"] = d
        s.update(proposed_charter=None, phase="closed" if s["results"] else "planning")
    elif choice == "authorize":
        require(phase == "proposed", "scope is not pending")
        s.update(phase="ready", authorization=d)
    elif choice == "stop":
        require(phase not in {"planning", "closed"}, "nothing open")
        close(s, "stopped", d)
    else:
        require(phase == "decision", "architect assessment required")
        direction = (s["assessment"] or {}).get("direction")
        if choice == "accept":
            require(policy.can_accept(s, digest((s["artifact"] or {}).get("text", ""))),
                    "acceptance lacks supporting evidence")
            close(s, "accepted", d)
        elif choice == "resume":
            require(direction == "continue" and s["return_to"] != "reviewed",
                    "change scope through a new proposal")
            s.update(phase=s["return_to"], assessment=None, interruption=None)
        else:
            raise Refused("use authorize, stop, resume or accept")


def close(s, outcome, decision):
    s["results"].append(dict(id=s["order"]["id"], outcome=outcome, decision=decision,
                             assessment=s["assessment"], verification=s["verification"],
                             mode=s["mode"], check_status=checks(s), revision=s["revision"] + 1))
    s.update(phase="closed", lease=None, ticket=None, quarantine=None, resume_required=False)


def reflect(s, target):
    s.update(phase="reflection", return_to=target, assessment=None)


def receive_evidence(s, action, data, actor):
    repeat = action == "reproduce"
    required = "awaiting_reproduction" if repeat else "awaiting_attestation"
    require(s["phase"] == required, "no pending verification of this kind")
    artifact = s["artifact"]
    if "checks" in s["order"]:
        try:
            outcome = evidence.validate_report(
                data, artifact["ticket"], artifact["sha256"], s["order"]["checks"],
                actor, artifact["author"], snapshot(s))
        except ValueError as exc:
            raise Refused(str(exc)) from exc
        require(not any(e["action"] in {"reproduce", "attest"} and e["data"].get("run") == data["run"]
                        for e in s["events"]), "use a fresh verifier run ID")
    else:
        require(repeat, "no external checks declared")
        form(data, "evidence")
        outcome = policy.verify_text(s, digest(artifact["text"]))
        outcome.update(verifier=actor, evidence=data["evidence"])
    if repeat:
        require(actor != (s["attestation"] or {}).get("verifier"), "separate reproducer required")
        s["reproduction"] = outcome
    else:
        s["attestation"] = outcome
    policy.after_check(s, outcome["status"], action)


def promote_submission(s, artifact):
    s.update(artifact=artifact, ticket=None, phase="submitted", quarantine=None)


def transition(s, actor, action, d, now, epoch):
    require(action in FIELDS, "unknown action")
    optional = {"propose": policy.PLAN_OPTIONS, "assess": policy.ASSESS_OPTIONS}
    if action not in {"attest", "reproduce"}:
        form(d, FIELDS[action], optional.get(action, ()))
    role = next((r for r, a in s["roles"].items() if a == actor), None)
    require(role and role == PERMISSION.get(action, role), "role not authorized")
    phase, lease, order = s["phase"], s["lease"], s["order"]
    active = phase not in {"planning", "closed", "vision"}
    if active and order["path"].endswith(".py") and not order.get("checks"):
        require(action == "decide" and d["choice"] == "stop",
                "retire the legacy code order and propose one with external checks")
    recovering = policy.recovery_required(s, now)
    if recovering and action not in {"claim", "resume", "release", "assign", "signal",
                                     "research", "escalate", "submit", "checkpoint"}:
        require(action == "decide" and d["choice"] == "stop", "lead recovery required")
    if role == "orchestrator" and action not in {"claim", "signal", "escalate"}:
        require(lease and lease["actor"] == actor and now < lease["until"] and
                type(epoch) is int and epoch == s["epoch"], "expired or fenced lead")
        require(not s["resume_required"] or action in {"resume", "release"}, "resume first")
    if action == "reframe":
        require(phase in {"planning", "closed"}, "finish the pending decision first")
        s.update(proposed_charter=d, phase="vision")
    elif action == "propose":
        require(phase in {"planning", "closed"}, "close current order first")
        mode, reasons = validate_plan(s, d)
        s.update(order=d, phase="proposed", used=0, authorization=None, artifact=None,
                 verification_retired=False,
                 review=None, assessment=None, verification=None, checkpoint=None,
                 mode=mode, mode_reasons=reasons, failures=0, execution=None,
                 attestation=None, reproduction=None, quarantine=None, interruption=None,
                 risks=[], participants=s["roles"].copy(), return_to=None)
    elif action == "assign":
        target, replacement = d["role"], d["to"]
        require(target in ROLES - {"owner"} and replacement in s["fingerprints"] and
                replacement not in s["roles"].values(), "invalid transfer")
        if active:
            require(not any(e["order"] == order["id"] and (
                            (e["actor"] == replacement and e["role"] != target) or
                            (e["action"] == "assign" and e["data"]["to"] == replacement and
                             e["data"]["role"] != target)) for e in s["events"]) and
                    all(v != replacement or k == target for k, v in s["participants"].items()),
                    "preserve independence across handoffs")
        if target == "orchestrator":
            s.update(lease=None, resume_required=active and bool(s["authorization"]))
        s["roles"][target] = replacement
    elif action == "research":
        s["research"].append(d)
        if active:
            policy.reconsider(s, "New research")
    elif action == "decide":
        decide(s, d)
    elif action == "claim":
        require(active and s["authorization"], "authorization required")
        require(not lease or now >= lease["until"], "another lease is active")
        s["epoch"] += 1
        s.update(lease=dict(actor=actor, until=now + s["config"]["lease_seconds"]),
                 resume_required=s["resume_required"] or bool(lease))
    elif action == "release":
        s.update(lease=None, resume_required=True)
    elif action in {"resume", "checkpoint", "beat"}:
        require(active, "no open order")
        if action == "resume":
            require(s["resume_required"], "no recovery pending")
        if action != "beat":
            require(role in {"implementer", "orchestrator"}, "use signal to report a risk")
            require(role != "implementer" or phase == "working", "no active assignment")
            s["checkpoint"] = dict(actor=actor, revision=s["revision"] + 1, at=now, **d)
        if role == "orchestrator":
            lease["until"] = now + s["config"]["lease_seconds"]
            s["resume_required"] = False
            if action == "resume" and s["quarantine"]:
                if phase == "working":
                    promote_submission(s, s["quarantine"])
                else:
                    # A signal arrived while the lead was away. Preserve the strategic pause.
                    require(s["return_to"] == "working", "unknown recovery target")
                    s.update(artifact=s["quarantine"], ticket=None, quarantine=None,
                             return_to="submitted")
    elif action == "dispatch":
        require(phase == "ready" and not s["ticket"], "work already issued or on hold")
        require(identifier(d["ticket"]) and not any(e["action"] == "dispatch" and
                e["data"]["ticket"] == d["ticket"] for e in s["events"]), "ticket already used")
        require(number(d["units"], min(order["limit"] - s["used"],
                                       s["config"]["budget"] - s["spent"])), "budget exhausted")
        s["spent"] += d["units"]
        s["used"] += d["units"]
        s.update(ticket=d, phase="working", verification=None, review=None, artifact=None,
                 verification_retired=False,
                 checkpoint=None, attestation=None, reproduction=None, execution=None)
    elif action == "begin":
        require(phase == "working" and d["ticket"] == s["ticket"]["ticket"], "wrong ticket")
        require(order.get("binding") and order["binding"] == d["binding"], "wrong method binding")
        require(not s["execution"], "ticket already started")
        s["execution"] = dict(ticket=d["ticket"], epoch=epoch, at=now, actor=actor)
    elif action == "reconcile":
        require(phase == "working" and d["ticket"] == s["ticket"]["ticket"], "no matching ticket")
        s.update(ticket=None, phase="ready")
    elif action == "submit":
        require(phase == "working" and d["ticket"] == s["ticket"]["ticket"], "stale ticket")
        require(d["path"] == order["path"], "unauthorized path")
        require(not order.get("binding") or s["execution"], "method has not claimed ticket")
        require(not s["quarantine"], "submission already quarantined")
        if "commit" in order:
            require(order["commit"] in d["text"].split(), "include exact commit as a separate word")
        artifact = dict(**d, sha256=digest(d["text"]), author=actor)
        if recovering:
            s.update(quarantine=artifact, resume_required=True)
        else:
            promote_submission(s, artifact)
    elif action == "verify":
        require(phase == "submitted", "submission required")
        s["attestation"] = s["reproduction"] = None
        s["verification_retired"] = False
        s["verification"] = policy.verify_text(s, digest(s["artifact"]["text"]))
        policy.after_check(s, s["verification"]["status"], action)
    elif action in {"attest", "reproduce"}:
        receive_evidence(s, action, d, actor)
    elif action == "review":
        require(phase == "verified" and d["verdict"] in {"pass", "revise"}, "verified work required")
        s["review"] = dict(**d, sha256=s["verification"]["sha256"], reviewer=actor)
        if d["verdict"] == "revise":
            s["failures"] += 1
            if s["failures"] >= 2:
                policy.escalate(s, "strategic", "Repeated revisions")
        reflect(s, "reviewed" if d["verdict"] == "pass" else "ready")
    elif action in {"signal", "escalate"}:
        require(active, "no open order")
        s["risks"].append(dict(**d, actor=actor))
        policy.reconsider(s, d.get("reason", "New risk"), action == "escalate")
    elif action == "assess":
        require(phase == "reflection" and d["direction"] in {"continue", "pivot", "stop"},
                "a reflection gate is required")
        require(s["mode"] != "strategic" or policy.ASSESS_OPTIONS <= set(d),
                "strategic review requires failure_scenario and experiment")
        s.update(phase="decision", assessment=dict(**d, architect=actor))
    s["revision"] += 1
    if action != "beat":
        s["material_revision"] = s["revision"]
    event = dict(revision=s["revision"], at=now, actor=actor, role=role, action=action,
                 order=s["order"]["id"] if active or action == "propose" else None,
                 data=d, phase=s["phase"],
                 epoch=s["epoch"], next=NEXT[s["phase"]])
    if action == "verify":
        event["evidence"] = s["verification"]
    s["events"].append(event)


def read_state(record):
    state = decode(record.read_text(encoding="utf-8"))
    if state["version"] == 1:
        state.update(version=2, material_revision=state["revision"], mode="standard",
                     mode_reasons=[], failures=0, execution=None, attestation=None,
                     reproduction=None, quarantine=None, interruption=None)
        if state["phase"] not in {"planning", "vision", "closed"}:
            state.update(resume_required=bool(state["authorization"]), lease=None)
            policy.reconsider(state, "Revalidate this open order after the controller upgrade")
            if state["order"]["path"].endswith(".py") and not state["order"].get("checks"):
                state["interruption"] = "Owner must stop this legacy code order and require external checks."
    require(state["version"] == 2, "unsupported record")
    return state


def run(root, action, data=None, *, key=None, at=None, epoch=None):
    store = store_for(root)
    require(store.is_dir() and not store.is_symlink(), "missing or unsafe store")
    fd = os.open(store, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        record = store / "tracker.json"
        require(record.is_file() and not record.is_symlink(), "invalid tracker")
        state = read_state(record)
        now = int(time.time())
        if action == "packet":
            return packet(state, now, store.name)
        if action == "gate":
            form(data, "order sha256", {"commit"})
            result = policy.acceptance(state)
            require(result and result == data, "no current acceptance for that exact target")
            return dict(result, accepted=True, revision=state["revision"])
        if action == "status-preview":
            from integrations.github.status import preview
            return preview(state)
        if action == "refresh":
            for name, view in render(state, now, store.name).items():
                atomic(store, name, view)
            return packet(state, now, store.name)
        if action == "reply":
            require(type(data) is dict and set(data) == {"revision", "snapshot", "action", "data"},
                    "expected revision, snapshot, action and data")
            require(data["snapshot"] == snapshot(state), "wrong project or stale reply")
            require(data["action"] in {"propose", "reframe", "assess", "review", "signal",
                                       "research", "escalate", "submit", "checkpoint", "attest",
                                       "reproduce"}, "offline action forbidden")
            require(at is None or at == data["revision"], "revision mismatch")
            at, action, data = data["revision"], data["action"], data["data"]
            if action != "checkpoint":
                require(type(at) is int and state["material_revision"] <= at <= state["revision"],
                        "stale revision, reload packet")
                at = state["revision"]
        require(type(at) is int and at == state["revision"], "stale revision, reload packet")
        actor = actor_for(state, key)
        if action in {"publish", "publish-status"}:
            require(state["roles"]["owner"] == actor, "owner only")
            form(data, "sha256")
            if action == "publish-status":
                from integrations.github.status import publish
                return publish(state, data["sha256"])
            from integrations.github.sync import sync
            return sync(state, data["sha256"])
        transition(state, actor, action, {} if data is None else data, now, epoch)
        save(store, state, now)
        os.fsync(fd)
        return packet(state, now, store.name)
    finally:
        os.close(fd)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=f"PIVOT for AI Teams {VERSION}")
    parser.add_argument("project", type=Path)
    parser.add_argument("action", choices=["init", "packet", "refresh", "publish", "reply",
                                           "gate", "status-preview", "publish-status", *FIELDS])
    parser.add_argument("payload", nargs="?", default="{}", help="JSON or @file")
    parser.add_argument("--keys", type=Path, help="new external key directory for init")
    parser.add_argument("--key", type=Path)
    parser.add_argument("--at", type=int, help="expected revision")
    parser.add_argument("--epoch", type=int, help="current lead lease generation")
    args = parser.parse_args()
    value = args.payload
    data = decode(Path(value[1:]).read_text(encoding="utf-8") if value.startswith("@") else value)
    if args.action == "init":
        require(args.keys, "provide --keys")
        result = packet(initialize(args.project, args.keys, data), int(time.time()))
    else:
        result = run(args.project, args.action, data, key=args.key, at=args.at, epoch=args.epoch)
    print(encode(result), end="")


def cli():
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError) as exc:
        sys.exit(f"Stopped: {exc}")


if __name__ == "__main__":
    cli()
