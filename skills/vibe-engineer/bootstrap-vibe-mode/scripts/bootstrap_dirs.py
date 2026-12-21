#!/usr/bin/env python3
"""Create the fixed project home directories for vibe-mode."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

FIXED_DIRS = [
    "changes",
    "specs",
    "out-of-scope",
    "domains",
    "workflow",
    "runbook",
    "runbook/kb",
    "runbook/lessons",
    "notes",
    "notes/research",
    "notes/idea",
    "progress",
    "progress/handoffs",
    "tmp",
    "repos",
]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".", help="project home root (default: current directory)")
    parser.add_argument("--dry-run", action="store_true", help="print planned directories without creating them")
    args = parser.parse_args(argv)
    try:
        import yaml  # noqa: F401
    except ImportError:
        print(
            "bootstrap-vibe-mode: error: PyYAML is required by the skill scripts; install it "
            "for this python3 (for example `python3 -m pip install pyyaml`)",
            file=sys.stderr,
        )
        return 1
    root = Path(args.root).resolve()
    if not root.is_dir():
        print(f"bootstrap-vibe-mode: error: project home root does not exist: {root}", file=sys.stderr)
        return 1
    created = 0
    for rel in FIXED_DIRS:
        directory = root / rel
        if directory.is_dir():
            continue
        action = "would create dir" if args.dry_run else "create dir"
        print(f"{action}: {rel}/")
        created += 1
        if not args.dry_run:
            directory.mkdir(parents=True, exist_ok=True)
    if created == 0:
        print("directories: up to date")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
