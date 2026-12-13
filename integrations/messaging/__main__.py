"""Preview, explicitly send or locally check one Agent Relay direct notice."""
import argparse
from pathlib import Path
import sys

from integrations.messaging import bridge
import pivot


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("project", type=Path)
    actions = cli.add_subparsers(dest="action", required=True)
    for name in ("preview", "send", "receive"):
        sub = actions.add_parser(name)
        sub.add_argument("--to", required=True, choices=sorted(pivot.ROLES))
        if name != "receive":
            sub.add_argument("--topic", required=True, choices=sorted(bridge.TOPICS))
        if name == "send":
            sub.add_argument("--confirm", required=True, help="exact confirm value from the preview")
    args = cli.parse_args()
    if args.action == "preview":
        out = bridge.preview(args.project, args.to, args.topic)
    elif args.action == "send":
        out = bridge.send(args.project, args.to, args.topic, args.confirm)
    else:
        out = bridge.receive(args.project, args.to, sys.stdin.buffer.read(513))
    print(pivot.encode(out), end="")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError) as exc:
        sys.exit(f"Stopped: {exc}")
