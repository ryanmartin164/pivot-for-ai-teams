"""Offline publication audit and reproducible source archive. Run from a Git checkout."""
import ast
import hashlib
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import urlsplit
from zipfile import ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
NAME = "pivot-for-ai-teams-1.1.0"
# Only these exact pre-rename commits may use their retired filenames.
# Keep inspecting every historical blob and message, including these commits.
PRE_RENAME_COMMITS = {
    "91d976958cef2bfacd112e330032448d7a2b850c",
    "e2b57ccc66577456a87eb6c923d2862d092d0c8d",
    "f159e8e1a4f75bed5a831480924dae078c15a7f4",
}
SOURCES = {"AgentWorkforce/relay", "github/spec-kit", "bmad-code-org/BMAD-METHOD",
           "bmad-code-org/bmad-loop", "haha-systems/ariadne", "actions/checkout",
           "actions/setup-python"}
DOMAINS = {"agent-plugins.org", "agentskills.io", "opensource.org", "docs.python.org",
           "github.github.io", "docs.bmad-method.org",
           "git-scm.com", "developers.openai.com", "learn.chatgpt.com", "help.openai.com",
           "code.claude.com", "docs.openclaw.ai", "hermesagent.com", "docs.github.com"}
PATTERNS = [
    r"(?i)(?:gh[pousr]_|github_pat_|sk-[a-z]*-?|AKIA|xox[baprs]-)[a-zA-Z0-9_-]{16,}",
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----", r"[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}",
    r"\b\d{3}-\d{2}-\d{4}\b", r"\b\d{3}[-. ]\d{3}[-. ]\d{4}\b",
    r"(?i)(?:password|api_key|secret|token)\s*[:=]\s*['\"][^'\"]{12,}",
    r"(?i)(?:/Users/|/home/|file://|ssh://|git@)[a-z0-9._/-]+|localhost:\d+",
]
LOCAL = {"pivot", "relay", "views", "tools", "examples", "integrations", "governance", "evidence"}


def check(ok, why):
    if not ok:
        raise ValueError(why)


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def scan(name, data):
    check(len(data) <= 300000 and b"\0" not in data, "size or binary: " + name)
    text = data.decode("utf-8")
    for pattern in PATTERNS:
        check(not re.search(pattern, text), "sensitive pattern: " + name)
    for url in re.findall(r"https?://[^\s\"'<>)]+" , text):
        target = urlsplit(url)
        github = (target.netloc == "github.com" and not target.query and
                  ".." not in target.path and "%" not in target.path and
                  "/".join(target.path.split("/")[1:3]) in SOURCES)
        check(target.scheme == "https" and (target.netloc in DOMAINS or github),
              "unreviewed URL: " + name)
    if name.endswith(".py"):
        for node in ast.walk(ast.parse(text)):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                modules = [node.module] if isinstance(node, ast.ImportFrom) else [a.name for a in node.names]
                for module in modules:
                    check(module.split(".")[0] in sys.stdlib_module_names | LOCAL,
                          "review dependency: " + module)


def release():
    check(not git("status", "--porcelain"), "clean tracked and untracked worktree required")
    check(git("rev-parse", "--is-shallow-repository").strip() == b"false",
          "full Git history required for publication review")
    names = (ROOT / "release-files.txt").read_text().splitlines()
    check(names == sorted(set(names)), "inventory must be unique and sorted")
    check(all(re.fullmatch(r"[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*", n) and
              ".." not in n and not n.endswith((".key", ".env")) for n in names), "unsafe path")
    check(git("ls-files").decode().splitlines() == names, "inventory differs from checkout")
    revisions = git("rev-list", "--all").decode().splitlines()
    blobs = set()
    for rev in revisions:
        scan("commit", git("show", "-s", "--format=%B", rev))
        for row in git("ls-tree", "-r", rev).decode().splitlines():
            header, name = row.split("\t", 1)
            mode, kind, oid = header.split()
            check(mode == "100644" and kind == "blob" and
                  (name in names or rev in PRE_RENAME_COMMITS), "unapproved history: " + name)
            if (name, oid) not in blobs:
                scan(name, git("cat-file", "blob", oid))
                blobs.add((name, oid))
    contents = {name: git("show", "HEAD:" + name) for name in names}
    for name, data in contents.items():
        check((ROOT / name).read_bytes() == data, "local file changed: " + name)
    output = ROOT / "dist"
    output.mkdir(exist_ok=True)
    archive = output / (NAME + ".zip")
    with ZipFile(archive, "w") as z:
        for name, data in contents.items():
            item = ZipInfo(NAME + "/" + name)
            item.external_attr = 0o100644 << 16
            z.writestr(item, data)
    with ZipFile(archive) as z:
        check(z.namelist() == [NAME + "/" + n for n in names], "archive inventory mismatch")
        for name, data in contents.items():
            check(z.read(NAME + "/" + name) == data, "ZIP mismatch")
    value = hashlib.sha256(archive.read_bytes()).hexdigest()
    archive.with_suffix(".zip.sha256").write_text(value + "  " + archive.name + "\n")
    print(f"PASS {len(revisions)} commits, {len(blobs)} historical file versions, {len(names)} archive files")
    print(value, archive.name)


if __name__ == "__main__":
    release()
