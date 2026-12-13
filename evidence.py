"""Prepare and inspect verification receipts without executing any test commands."""
import argparse
from hashlib import sha256 as hash_bytes
import json
from pathlib import Path
import re
import sys


def require(ok, why):
    if not ok:
        raise ValueError(why)


def identifier(value):
    return type(value) is str and re.fullmatch(r"[a-z][a-z0-9-]{0,47}", value)


def digest(value):
    return type(value) is str and re.fullmatch(r"[a-f0-9]{64}", value)


def validate_checks(checks):
    require(type(checks) is list and 1 <= len(checks) <= 64 and all(map(identifier, checks))
            and len(set(checks)) == len(checks), "freeze 1 to 64 unique check IDs")
    return checks


def result_status(result):
    require(type(result) is dict, "expected one object per check")
    status = result.get("status")
    if status in ("unverified", "inapplicable"):
        fields, description = {"status", "reason"}, result.get("reason")
    else:
        fields = {"status", "command", "count", "exit_code", "evidence_sha256"}
        description = result.get("command")
        code, count = result.get("exit_code"), result.get("count")
        require(type(code) is int and type(count) is int and count >= 0,
                "expected integer exit code and test count")
        require(status == ("fail" if code else "pass") and (code or count),
                "inconsistent result or no checks performed")
        value = result.get("evidence_sha256")
        require(digest(value) and value != hash_bytes(b"").hexdigest(), "invalid or empty evidence")
    require(set(result) == fields and type(description) is str and description.strip()
            and description.isprintable() and len(description.encode()) <= 500,
            "supply a single-line command or reason and the exact result fields")
    return status


def check_receipt(report, ticket, sha256, checks, snapshot):
    fields = {"ticket", "sha256", "snapshot", "run", "results"}
    require(type(report) is dict and set(report) in (fields, fields | {"ariadne"}),
            "invalid receipt fields")
    require(identifier(ticket) and report["ticket"] == ticket and digest(sha256)
            and report["sha256"] == sha256 and digest(snapshot) and report["snapshot"] == snapshot,
            "wrong ticket, artifact or snapshot")
    require(identifier(report["run"]), "invalid run ID")
    results = report["results"]
    require(type(results) is dict and set(results) == set(validate_checks(checks)),
            "results must cover exactly the frozen checks")
    statuses = [result_status(row) for row in results.values()]
    if "ariadne" in report:
        from integrations.ariadne.proof import validate_source
        source = validate_source(report["ariadne"])
        if not source["passed"] or source["failures"]:
            statuses.append("fail")
    return next(s for s in ("fail", "unverified", "inapplicable", "pass") if s in statuses)


def validate_report(report, ticket, sha256, checks, actor, author, snapshot):
    """The controller authenticates the verifier. Identity never comes from the receipt."""
    require(identifier(actor) and identifier(author) and actor != author, "independent verifier required")
    status = check_receipt(report, ticket, sha256, checks, snapshot)
    return dict(passed=status == "pass", status=status, verifier=actor, report=report)


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "duplicate key")
    return obj


def read_json(name):
    path = Path(name)
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= 8 * 1024 * 1024,
            "use a regular JSON file up to 8 MiB")
    raw = path.read_bytes()
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique), hash_bytes(raw).hexdigest()


def log_hash(name):
    path = Path(name)
    require(path.is_file() and not path.is_symlink(), "expected regular log file")
    value = hash_bytes()
    content = False
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(65536), b""):
            value.update(chunk)
            content |= bool(chunk.strip())
    require(content, "empty test log")
    return value.hexdigest()


def prepare(args, artifact, snapshot):
    rows = []

    for key, code, count, command, log in args.result:
        code = int(code)
        rows.append((key, dict(status="fail" if code else "pass", command=command, count=int(count),
                               exit_code=code, evidence_sha256=log_hash(log))))
    for status in ("unverified", "inapplicable"):
        rows.extend((key, dict(status=status, reason=reason)) for key, reason in getattr(args, status))
    return dict(ticket=artifact["ticket"], sha256=artifact["sha256"], snapshot=snapshot,
                run=args.run, results=unique(rows))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("packet")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--run", help="new verifier run ID")
    group.add_argument("--verify", metavar="RECEIPT", help="compare an existing receipt with its logs")
    parser.add_argument("--result", nargs=5, action="append", default=[],
                        metavar=("ID", "EXIT", "COUNT", "COMMAND", "LOG"))
    for flag in ("--unverified", "--inapplicable"):
        parser.add_argument(flag, nargs=2, action="append", default=[], metavar=("ID", "REASON"))
    parser.add_argument("--log", nargs=2, action="append", default=[], metavar=("ID", "LOG"))
    parser.add_argument("--ariadne", nargs=3, metavar=("SUMMARY", "TASK", "RUN"))
    args = parser.parse_args()
    packet, _ = read_json(args.packet)
    artifact, snapshot = packet["artifact"], packet["snapshot"]
    require(hash_bytes(artifact["text"].encode()).hexdigest() == artifact["sha256"],
            "packet artifact digest mismatch")
    source = None
    if args.ariadne:
        from integrations.ariadne.proof import provenance
        path, task, run = args.ariadne
        source = provenance(*read_json(path), task, run)
    if args.verify:
        require(not (args.result or args.unverified or args.inapplicable),
                "use --log with --verify")
        report, _ = read_json(args.verify)
        require(type(report) is dict and report.get("ariadne") == source, "Ariadne proof mismatch")
    else:
        require(not args.log, "use --result to prepare receipts")
        report = prepare(args, artifact, snapshot)
        if source:
            report["ariadne"] = source
    status = check_receipt(report, artifact["ticket"], artifact["sha256"],
                           packet["order"]["checks"], snapshot)
    if args.verify:
        logs = unique([(key, log_hash(path)) for key, path in args.log])
        expected = {key: row["evidence_sha256"] for key, row in report["results"].items()
                    if "evidence_sha256" in row}
        require(expected == logs, "wrong or missing evidence log")
        print(status)
        return 0 if status == "pass" else 1
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        sys.exit(f"Invalid evidence: {exc}")
