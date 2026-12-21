#!/usr/bin/env python3
"""Close a Gitea issue: flip acceptance checkboxes, post the closing note, close."""

import argparse
import json
import re
import subprocess
from pathlib import Path
from typing import NoReturn

CHECKBOX = re.compile(r"^(\s*)- \[ \]", re.MULTILINE)
REPO_OVERRIDE: str | None = None


def fail(message: str) -> NoReturn:
    raise SystemExit(f"close_issue: {message}")


def run_tea(args: list[str]) -> subprocess.CompletedProcess[str]:
    command = ["tea", *args]
    if REPO_OVERRIDE:
        command += ["--repo", REPO_OVERRIDE]
    try:
        return subprocess.run(command, capture_output=True, text=True)
    except FileNotFoundError:
        fail("tea CLI not found on PATH")


def check(result: subprocess.CompletedProcess[str], action: str) -> None:
    if result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip()
        fail(f"{action} failed (exit {result.returncode}): {detail}")


def read_issue(number: int) -> dict:
    result = run_tea(["issues", str(number), "-o", "json"])
    check(result, f"read issue #{number}")
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError as error:
        fail(f"cannot parse issue #{number} JSON: {error}")


def read_comment(args: argparse.Namespace) -> str:
    if args.comment is not None:
        return args.comment
    path = Path(args.comment_file).expanduser()
    try:
        return path.read_text(encoding="utf-8")
    except OSError as error:
        fail(f"cannot read --comment-file {path}: {error}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Close a Gitea issue in the fixed order: flip checkboxes, post the closing comment, close.",
        epilog="Fails without closing when a checkbox cannot be flipped or the issue is already closed.",
    )
    parser.add_argument("number", type=int, help="issue number")
    comment_source = parser.add_mutually_exclusive_group(required=True)
    comment_source.add_argument("-c", "--comment", help="closing comment body")
    comment_source.add_argument("--comment-file", help="file holding the closing comment")
    parser.add_argument(
        "--repo",
        help="Gitea repository slug or local repository path passed to tea; default infers from the current Git remote",
    )
    args = parser.parse_args()
    global REPO_OVERRIDE
    REPO_OVERRIDE = args.repo
    if args.number < 1:
        fail("issue number must be positive")
    comment = read_comment(args)
    if not comment.strip():
        fail("closing comment must not be empty")

    issue = read_issue(args.number)
    if issue.get("state") == "closed":
        fail(f"issue #{args.number} is already closed")

    body = issue.get("body") or ""
    flipped = len(CHECKBOX.findall(body))
    if flipped:
        updated = CHECKBOX.sub(lambda match: f"{match.group(1)}- [x]", body)
        check(
            run_tea(["issues", "edit", str(args.number), "-d", updated]),
            "write the flipped body",
        )
        reread = read_issue(args.number)
        remaining = CHECKBOX.findall(reread.get("body") or "")
        if remaining:
            fail(
                f"issue #{args.number} still holds {len(remaining)} unchecked criteria; not closing"
            )

    check(run_tea(["comment", str(args.number), comment]), "post the closing comment")
    check(run_tea(["issues", "close", str(args.number)]), "close issue")

    final = read_issue(args.number)
    if final.get("state") != "closed":
        fail(f"issue #{args.number} still reports state {final.get('state')!r} after close")

    noun = "checkbox" if flipped == 1 else "checkboxes"
    print(f"flipped: {flipped} {noun}")
    print(f"state: {final.get('state')}")


if __name__ == "__main__":
    main()
