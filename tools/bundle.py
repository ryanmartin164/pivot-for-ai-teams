"""Build optional host packages into a new local directory without installing them."""
from pathlib import Path
import shutil
import sys

BASE = Path(__file__).resolve().parents[1]


def build(target):
    target.mkdir(parents=True)
    for host in ("codex", "chatgpt", "claude-code", "openclaw", "hermes"):
        folder = target / host
        shutil.copytree(BASE / "skills", folder / "skills", ignore=shutil.ignore_patterns(".*"))
        if host in {"codex", "chatgpt", "claude-code"}:
            manifest = BASE / "integrations/codex/plugin.json"
            if host == "claude-code":
                manifest = BASE / "integrations/claude-code/plugin.json"
                folder = folder / ".claude-plugin"
                folder.mkdir()
            shutil.copyfile(manifest, folder / "plugin.json")
        if host == "chatgpt":
            shutil.copyfile(BASE / "integrations/chatgpt/PROJECT.md", target / "PROJECT.md")
        if host in {"openclaw", "hermes"}:
            shutil.copyfile(BASE / "integrations" / host / "README.md", folder / "README.md")


if __name__ == "__main__":
    build(Path(sys.argv[1]))
