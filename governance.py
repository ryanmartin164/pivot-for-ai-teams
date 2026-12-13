"""Pure policy for the controller. Providers cannot choose their own exceptions."""

import re


MODES = ("lightweight", "standard", "strategic")
RISKS = {"architecture", "irreversible", "publication", "high-cost", "sensitive-data"}
PLAN_OPTIONS = {"mode", "binding", "checks", "risks", "commit"}
ASSESS_OPTIONS = {"failure_scenario", "experiment"}
COMMIT = re.compile(r"[0-9a-f]{40}")


def ensure(condition, message):
    if not condition:
        raise ValueError(message)


def select_mode(order, policy):
    """The owner's policy and known risk are floors, never hints to downgrade."""
    mode = order.get("mode", "standard")
    ensure(mode in MODES, "unknown mode")
    risks = order.get("risks", [])
    ensure(type(risks) is list and all(type(item) is str and item in RISKS for item in risks),
           "unknown risk")
    if "binding" in order:
        validate_binding(order["binding"])
    if "commit" in order:
        ensure(isinstance(order["commit"], str) and COMMIT.fullmatch(order["commit"]),
               "expected full commit SHA")
    if "binding" in order or "commit" in order or order["path"].endswith(".py"):
        ensure(order.get("checks"), "freeze external checks for integration or code work")
    reasons = []
    if (risks or order["limit"] >= policy.get("strategic_units", 10**9 + 1)):
        reasons.append("Consequence or budget threshold")
        mode = "strategic"
    if mode == "lightweight" and (
        order.get("checks") or order["limit"] != 1 or
        not order["path"].endswith((".txt", ".md")) or
        order["path"] not in policy.get("lightweight_paths", [])
    ):
        reasons.append("Outside the owner's lightweight allowance")
        mode = "standard"
    return mode, reasons


def validate_binding(binding):
    ensure(type(binding) is dict and set(binding) == {"method", "unit", "sha256"} and
           all(isinstance(v, str) for v in binding.values()) and
           binding["method"] in ("speckit", "bmad") and
           re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,95}", binding["unit"]) and
           re.fullmatch(r"[0-9a-f]{64}", binding["sha256"]), "invalid method binding")


def escalate(s, mode, reason):
    if MODES.index(mode) > MODES.index(s["mode"]):
        s["mode"] = mode
        s["mode_reasons"].append(reason)


def reconsider(s, reason, strategic=False):
    """Retire all current proof after material surprises. Preserve prior events."""
    escalate(s, "strategic" if strategic else "standard", reason)
    phase = s["phase"]
    target = s["return_to"] if phase in {"decision", "reflection"} else phase
    if target in {"reviewed", "verified", "awaiting_attestation", "awaiting_reproduction"}:
        target = "submitted"
    s["verification_retired"] = bool(s["verification"] or s.get("verification_retired"))
    s.update(return_to=target, phase="reflection", assessment=None, verification=None,
             review=None, attestation=None, reproduction=None, interruption=reason)


def recovery_required(s, now):
    return bool(s["resume_required"] or (s["lease"] and now >= s["lease"]["until"]))


def verify_text(s, digest):
    text, order = s["artifact"]["text"], s["order"]
    missing = [x for x in order["contains"] if x not in text]
    forbidden = [x for x in order["excludes"] if x in text]
    passed = not (missing or forbidden) and digest == s["artifact"]["sha256"]
    return dict(passed=passed, status="pass" if passed else "fail", missing=missing,
                forbidden=forbidden, sha256=digest)


def after_check(s, status, stage):
    if status != "pass":
        s["failures"] += 1
        escalate(s, "strategic" if s["failures"] >= 2 else "standard", "Verification failed")
        s.update(phase="reflection", assessment=None, return_to="ready" if status == "fail"
                 else "submitted", interruption="Evidence " + status)
    elif s["mode"] == "lightweight":
        s.update(phase="decision", return_to="reviewed")
    elif stage == "verify" and s["order"].get("checks"):
        s["phase"] = "awaiting_attestation"
    elif stage != "reproduce" and s["mode"] == "strategic":
        s["phase"] = "awaiting_reproduction"
    else:
        s["phase"] = "verified"


def can_accept(s, sha):
    if s["return_to"] != "reviewed" or not s["artifact"]:
        return False
    verification = s["verification"] or {}
    if not verification.get("passed") or sha != verification.get("sha256") or sha != s["artifact"]["sha256"]:
        return False
    if s["mode"] == "lightweight":
        return True
    review, assessment = s["review"] or {}, s["assessment"] or {}
    if (review.get("verdict") != "pass" or review.get("sha256") != sha or
            assessment.get("direction") != "continue"):
        return False
    if s["order"].get("checks") and not (s["attestation"] or {}).get("passed"):
        return False
    if s["mode"] == "strategic" and not (s["reproduction"] or {}).get("passed"):
        return False
    return True


def strength(s):
    if s["phase"] == "closed" and s["results"][-1]["outcome"] == "accepted":
        return "accepted"
    if s["review"] and s["review"]["verdict"] == "pass":
        return "reviewed"
    if (s.get("reproduction") or {}).get("passed"):
        return "reproduced"
    if (s.get("attestation") or {}).get("passed") or (s["verification"] or {}).get("passed"):
        return "observed"
    return "reported" if s["artifact"] or s.get("quarantine") else "none"


def acceptance(state):
    """Return the exact current acceptance target, or None for every other state."""
    from hashlib import sha256
    if state["phase"] != "closed" or not state["results"] or not state["artifact"]:
        return None
    last = state["results"][-1]
    order = state["order"]
    digest = sha256(state["artifact"]["text"].encode()).hexdigest()
    if (last.get("revision") != state["revision"] or last["outcome"] != "accepted" or
            last["id"] != order["id"] or last.get("check_status") != "pass" or
            not state["authorization"] or not can_accept(state, digest)):
        return None
    target = dict(order=order["id"], sha256=digest)
    if "commit" in order:
        if not order.get("checks") or order["commit"] not in state["artifact"]["text"].split():
            return None
        target["commit"] = order["commit"]
    return target
