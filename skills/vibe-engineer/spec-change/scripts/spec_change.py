#!/usr/bin/env python3
"""Mechanical commands for spec changes in the project home.

Run from the project home root or any directory under it; the project home is
located by searching upward for `.vibe/config.toml` with
`python3 -B <skill-base-dir>/scripts/spec_change.py <command> ...`.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.dont_write_bytecode = True

from specchange import propose
from specchange.common import Fail


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="spec_change.py",
        description="Mechanical commands for spec changes in the project home.",
    )
    propose.add_commands(parser.add_subparsers(dest="command", required=True, metavar="COMMAND"))
    args = parser.parse_args(argv)
    try:
        return propose.run(args)
    except Fail as exc:
        print(f"spec-change: error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
