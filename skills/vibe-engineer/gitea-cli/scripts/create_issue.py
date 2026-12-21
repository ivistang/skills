#!/usr/bin/env python3
"""Create a Gitea issue through the tea CLI and verify what landed."""

import argparse
import json
import re
import subprocess
from pathlib import Path
from typing import NoReturn

NUMBER_PATTERN = re.compile(r"# #([0-9]+)")
REPO_OVERRIDE: str | None = None


def fail(message: str) -> NoReturn:
    raise SystemExit(f"create_issue: {message}")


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


def label_names(issue: dict) -> list[str]:
    names = []
    for label in issue.get("labels") or []:
        if isinstance(label, str):
            names.append(label)
        elif isinstance(label, dict) and label.get("name"):
            names.append(label["name"])
    return names


def read_body(args: argparse.Namespace) -> str:
    if args.body is not None:
        return args.body
    path = Path(args.body_file).expanduser()
    try:
        return path.read_text(encoding="utf-8")
    except OSError as error:
        fail(f"cannot read --body-file {path}: {error}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Create a Gitea issue and verify the body, title, labels, and milestone.",
        epilog="Success prints the issue number, title, labels, and URL.",
    )
    parser.add_argument("-t", "--title", required=True, help="issue title")
    body_source = parser.add_mutually_exclusive_group(required=True)
    body_source.add_argument("-d", "--body", help="issue body")
    body_source.add_argument("--body-file", help="file holding the issue body")
    parser.add_argument("-L", "--labels", help="comma-separated labels to apply")
    parser.add_argument("--milestone", help="milestone to attach after creation")
    parser.add_argument(
        "--repo",
        help="Gitea repository slug or local repository path passed to tea; default infers from the current Git remote",
    )
    args = parser.parse_args()
    global REPO_OVERRIDE
    REPO_OVERRIDE = args.repo

    title = args.title.strip()
    if not title:
        fail("--title must not be empty")
    body = read_body(args)
    if not body.strip():
        fail("issue body must not be empty")
    requested = [name.strip() for name in (args.labels or "").split(",") if name.strip()]

    create_args = ["issues", "create", "-t", title, "-d", body]
    if requested:
        create_args += ["-L", ",".join(requested)]
    result = run_tea(create_args)
    if result.stderr.strip():
        fail(f"create reported an error: {result.stderr.strip()}")
    check(result, "create issue")
    match = NUMBER_PATTERN.search(result.stdout)
    if match is None:
        fail(f"cannot find the new issue number in create output: {result.stdout.strip()!r}")
    number = int(match.group(1))

    if args.milestone:
        check(
            run_tea(["issues", "edit", str(number), "--milestone", args.milestone]),
            "attach milestone",
        )

    issue = read_issue(number)
    if not (issue.get("body") or "").strip():
        fail(f"issue #{number} read-back has an empty body")
    if issue.get("title") != title:
        fail(f"issue #{number} title mismatch: {issue.get('title')!r} != {title!r}")
    if args.milestone:
        milestone = (issue.get("milestone") or {}).get("title")
        if milestone != args.milestone:
            fail(f"issue #{number} milestone mismatch: {milestone!r} != {args.milestone!r}")

    present = label_names(issue)
    missing = [name for name in requested if name not in present]
    if missing:
        check(
            run_tea(["issues", "edit", str(number), "--add-labels", ",".join(missing)]),
            "add missing labels",
        )
        issue = read_issue(number)
        present = label_names(issue)
        missing = [name for name in requested if name not in present]
        if missing:
            fail(f"issue #{number} still missing labels after retry: {', '.join(missing)}")

    print(f"issue: #{number}")
    print(f"title: {issue.get('title')}")
    print(f"labels: {', '.join(present) if present else '(none)'}")
    if args.milestone:
        print(f"milestone: {args.milestone}")
    print(f"url: {issue.get('html_url') or '(unreported)'}")


if __name__ == "__main__":
    main()
