#!/usr/bin/env python3
"""Print Gitea issue comments in full through the tea CLI JSON output."""

import argparse
import json
import subprocess
import sys
from typing import NoReturn

REPO_OVERRIDE: str | None = None


def fail(message: str) -> NoReturn:
    raise SystemExit(f"read_comments: {message}")


def run_tea(args: list[str]) -> subprocess.CompletedProcess[str]:
    command = ["tea", *args]
    if REPO_OVERRIDE:
        command += ["--repo", REPO_OVERRIDE]
    try:
        return subprocess.run(command, capture_output=True, text=True)
    except FileNotFoundError:
        fail("tea CLI not found on PATH")


def load_comments(number: int) -> list[dict]:
    result = run_tea(["issues", str(number), "--comments", "-o", "json"])
    if result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip()
        fail(f"read issue #{number} failed (exit {result.returncode}): {detail}")
    try:
        issue = json.loads(result.stdout)
    except json.JSONDecodeError as error:
        fail(f"cannot parse issue #{number} JSON: {error}")
    return issue.get("comments") or []


def author(comment: dict) -> str:
    user = comment.get("user") or {}
    return user.get("login") or user.get("username") or "unknown"


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Print issue comments in full; list previews truncate bodies around 64 characters.",
        epilog="Exit 0 with a stderr note when the issue has no comments.",
    )
    parser.add_argument("number", type=int, help="issue number")
    parser.add_argument("--id", type=int, help="print only the comment with this id")
    parser.add_argument("--body-only", action="store_true", help="print bodies only, for piping")
    parser.add_argument(
        "--repo",
        help="Gitea repository slug or local repository path passed to tea; default infers from the current Git remote",
    )
    args = parser.parse_args()
    global REPO_OVERRIDE
    REPO_OVERRIDE = args.repo
    if args.number < 1:
        fail("issue number must be positive")

    comments = load_comments(args.number)
    if args.id is not None:
        comments = [comment for comment in comments if comment.get("id") == args.id]
        if not comments:
            fail(f"issue #{args.number} has no comment with id {args.id}")
    if not comments:
        print(f"read_comments: issue #{args.number} has no comments", file=sys.stderr)
        return

    if args.body_only:
        for comment in comments:
            print(comment.get("body") or "")
        return

    for index, comment in enumerate(comments):
        if index:
            print()
        print(f"# {comment.get('id')} by {author(comment)} at {comment.get('created_at') or 'unknown'}")
        print()
        print(comment.get("body") or "")


if __name__ == "__main__":
    main()
