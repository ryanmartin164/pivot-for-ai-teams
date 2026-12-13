"""Bind a planning snapshot to a proposal, then claim one authorized start."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import relay
from relay import require


def local_file(path):
    """Open each component under the checkout without following links."""
    relative = Path(path).absolute().relative_to(Path.cwd())
    require(relative.parts and ".." not in relative.parts, "unsafe plan path")
    directory = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    parent = os.open(".", directory)
    try:
        for name in relative.parts[:-1]:
            child = os.open(name, directory, dir_fd=parent)
            os.close(parent)
            parent = child
        fd = os.open(relative.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
    finally:
        os.close(parent)
    with os.fdopen(fd, "rb") as f:
        meta = os.fstat(fd)
        require(stat.S_ISREG(meta.st_mode) and meta.st_nlink == 1, "expected plain file")
        raw = f.read(1048577)
    require(len(raw) <= 1048576 and b"\0" not in raw and raw.decode().strip(),
            "expected nonempty UTF-8 file up to 1 MiB")
    return relative.as_posix(), raw


def inspect_plan(method, source, unit=None, request=None):
    if method == "speckit":
        require(unit is None and request and request.strip(), "provide exact workflow request")
        unit = source.name
        files = [source / name for name in ("spec.md", "plan.md", "tasks.md")]
        constitution = Path(".specify/memory/constitution.md")
        if constitution.exists() or constitution.is_symlink():
            files.append(constitution)
    else:
        require(method == "bmad" and unit and source.suffix == ".md" and request is None,
                "provide a Markdown story or ticket and its exact unit key")
        files = [source]

    hashes, headings = {}, {}
    for path in files:
        name, raw = local_file(path)
        hashes[name] = hashlib.sha256(raw).hexdigest()
        headings[name] = [line[:160] for line in raw.decode().splitlines()
                          if line.startswith(("# ", "## "))][:8]
    inputs = dict(files=hashes, request=relay.digest(request) if request else None)
    binding = dict(method=method, unit=unit, sha256=relay.digest(relay.encode(inputs)))
    relay.policy.validate_binding(binding)
    return dict(binding=binding, inputs=inputs, untrusted_headings=headings)


def active(project):
    p = relay.run(project, "packet")
    require(p["phase"] == "working" and p["lease_live"] and not p["resume_required"]
            and p["authorization"]["choice"] == "authorize" and p["order"].get("binding")
            and p["order"].get("checks") and p["ticket"], "no live authorized method ticket")
    require(not p["execution"], "already started, reconcile before retrying")
    return p


def pin(project, key, repo):
    project, key = project.resolve(strict=True), key.resolve(strict=True)
    require(not project.is_relative_to(repo) and not key.is_relative_to(repo) and key.is_file(),
            "keep the controller and lead key outside the checkout")
    p = active(project)
    return dict(repo=str(repo), project=str(project), key=str(key), order=p["order"]["id"],
                ticket=p["ticket"]["ticket"], epoch=p["epoch"], snapshot=p["snapshot"])


def host_plan(method, repo, story, unit):
    env = os.environ
    if story or unit:
        require(method == "bmad" and story and unit and Path.cwd() == repo
                and "BMAD_LOOP_STAGE" not in env, "manual story gate requires source and unit")
        return inspect_plan(method, story, unit)
    if method == "speckit":
        require(Path.cwd() == repo, "wrong checkout")
        path = env.get("SPECIFY_FEATURE_DIRECTORY")
        if not path:
            path = relay.decode(local_file(".specify/feature.json")[1])["feature_directory"]
        return inspect_plan(method, Path(path), request=env["SELDON_REQUEST"])

    require(env["BMAD_LOOP_STAGE"] == "pre_story" and env["BMAD_LOOP_RUN_ID"].strip()
            and env["BMAD_LOOP_REPO_ROOT"].strip() and env["BMAD_LOOP_WORKTREE"].strip()
            and Path(env["BMAD_LOOP_REPO_ROOT"]).resolve(strict=True) == repo
            and Path(env["BMAD_LOOP_WORKTREE"]).resolve(strict=True) == Path.cwd()
            and not env.get("BMAD_LOOP_SWEEP_BUNDLE"), "wrong BMad Loop context")
    if env.get("BMAD_LOOP_TICKET_REF"):
        unit = env["BMAD_LOOP_INITIATIVE"] + "-" + env["BMAD_LOOP_TICKET_REF"]
    else:
        unit = env["BMAD_LOOP_STORY_KEY"]
    return inspect_plan(method, Path(env["BMAD_LOOP_SPEC_FILE"]), unit=unit)


def gate(method, preview, story, unit):
    path = Path(os.environ["SELDON_RUN"])
    require(path.is_absolute() and not path.resolve(strict=True).is_relative_to(Path.cwd()),
            "use an external, absolute run file")
    record = relay.decode(path.read_text(encoding="utf-8"))
    repo, project, key = (Path(record[name]) for name in ("repo", "project", "key"))
    require(repo.is_absolute() and project.is_absolute() and key.is_absolute()
            and not any(x.resolve(strict=True).is_relative_to(base)
                        for x in (project, key, path) for base in (repo, Path.cwd())),
            "keep trusted files outside both checkouts")
    binding = host_plan(method, repo, story, unit)["binding"]
    p = active(project)
    require(p["snapshot"] == record["snapshot"] and p["epoch"] == record["epoch"]
            and p["ticket"]["ticket"] == record["ticket"] and p["order"]["id"] == record["order"]
            and p["order"]["binding"] == binding, "stale pin or different work")
    if preview:
        print("Plan and ticket match. No credential checked or start claimed.")
        return
    result = relay.run(project, "begin", dict(ticket=record["ticket"], binding=binding),
                       key=key, at=p["revision"], epoch=p["epoch"])
    require(result["execution"]["ticket"] == record["ticket"], "uncertain start")
    print("Method start recorded.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    prepare = sub.add_parser("prepare")
    prepare.add_argument("method", choices=("speckit", "bmad"))
    prepare.add_argument("source", type=Path)
    prepare.add_argument("--unit")
    prepare.add_argument("--request")
    prepare.add_argument("--order", type=Path)
    lock = sub.add_parser("pin")
    lock.add_argument("project", type=Path)
    lock.add_argument("--key", type=Path, required=True)
    check = sub.add_parser("gate")
    check.add_argument("method", choices=("speckit", "bmad"))
    check.add_argument("--story", type=Path)
    check.add_argument("--unit")
    check.add_argument("--preview", action="store_true")
    args = parser.parse_args()
    if args.command == "gate":
        return gate(args.method, args.preview, args.story, args.unit)
    if args.command == "pin":
        result = pin(args.project, args.key, Path.cwd())
    else:
        result = inspect_plan(args.method, args.source, args.unit, args.request)
        if args.order:
            order = relay.decode(args.order.read_text(encoding="utf-8"))
            relay.form(order, relay.PLAN, relay.policy.PLAN_OPTIONS - {"binding"})
            relay.evidence.validate_checks(order.setdefault("checks", ["ci"]))
            result = dict(order, binding=result["binding"])
    print(json.dumps(result, ensure_ascii=True, indent=2, allow_nan=False))


if __name__ == "__main__":
    try:
        main()
    except relay.Refused as exc:
        sys.exit(f"Stopped: {exc}")
    except (ValueError, KeyError, OSError, TypeError, RecursionError):
        sys.exit("Stopped: missing or invalid method inputs. Inspect the run file and packet.")
