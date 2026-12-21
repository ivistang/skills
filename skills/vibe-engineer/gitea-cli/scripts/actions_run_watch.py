#!/usr/bin/env python3
"""Discover, validate, and watch one Gitea Actions run through the tea CLI."""

import argparse
import re
import subprocess
import sys
import time
from typing import NoReturn, Optional

TERMINAL_STATUSES = {"completed", "failed", "failure", "cancelled", "canceled"}
REPO_OVERRIDE: str | None = None


def fail(message: str) -> NoReturn:
    raise SystemExit(f"actions_run_watch: {message}")


def positive_int(value: str) -> int:
    try:
        parsed = int(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("must be an integer") from error
    if parsed < 1:
        raise argparse.ArgumentTypeError("must be positive")
    return parsed


def nonnegative_int(value: str) -> int:
    try:
        parsed = int(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("must be an integer") from error
    if parsed < 0:
        raise argparse.ArgumentTypeError("must be nonnegative")
    return parsed


def run_tea(arguments: list[str]) -> subprocess.CompletedProcess[str]:
    command = ["tea", *arguments]
    if REPO_OVERRIDE:
        command += ["--repo", REPO_OVERRIDE]
    try:
        return subprocess.run(command, capture_output=True, text=True)
    except FileNotFoundError:
        fail("tea CLI not found on PATH")


def read_view(run_id: str, output: str) -> str:
    result = run_tea(["actions", "runs", "view", run_id, "-o", output])
    if result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip()
        fail(f"view run {run_id} ({output}) failed (exit {result.returncode}): {detail}")
    return result.stdout


def root_field(document: str, field: str) -> Optional[str]:
    match = re.search(rf"^{re.escape(field)}:[ \t]*(.*)$", document, re.MULTILINE)
    return match.group(1).strip() if match else None


def emit(document: str) -> None:
    sys.stdout.write(document)
    if document and not document.endswith("\n"):
        sys.stdout.write("\n")


def discover_run(args: argparse.Namespace, commit_sha: str) -> str:
    arguments = [
        "actions",
        "runs",
        "list",
        "--since",
        args.since,
        "--limit",
        str(args.limit),
    ]
    if args.branch is not None:
        arguments += ["--branch", args.branch]
    if args.event is not None:
        arguments += ["--event", args.event]
    arguments += ["-o", "simple"]

    result = run_tea(arguments)
    if result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip()
        fail(f"list runs failed (exit {result.returncode}): {detail}")

    seen = set()
    for line in result.stdout.splitlines():
        columns = line.split(maxsplit=1)
        if not columns or not columns[0].isdigit() or columns[0] in seen:
            continue
        candidate = columns[0]
        seen.add(candidate)
        candidate_view = read_view(candidate, "simple")
        if root_field(candidate_view, "Head SHA") == commit_sha:
            return candidate

    fail(f"no run with exact Head SHA {commit_sha} found in the requested list window")


def validate_explicit_run(run_id: str, commit_sha: str) -> None:
    simple_view = read_view(run_id, "simple")
    actual_sha = root_field(simple_view, "Head SHA")
    if actual_sha != commit_sha:
        emit(simple_view)
        fail(f"run {run_id} Head SHA {actual_sha or '<missing>'} does not match {commit_sha}")


def watch_run(run_id: str, attempts: int, poll_seconds: int) -> int:
    status = None
    conclusion = None
    for attempt in range(1, attempts + 1):
        yaml_view = read_view(run_id, "yaml")
        status = root_field(yaml_view, "Status")
        conclusion = root_field(yaml_view, "Conclusion")
        normalized_status = (status or "").lower()
        print(
            f"run={run_id} attempt={attempt}/{attempts} "
            f"status={status or 'unknown'} conclusion={conclusion or 'unknown'}",
            file=sys.stderr,
        )

        if normalized_status in TERMINAL_STATUSES:
            emit(read_view(run_id, "simple"))
            if normalized_status != "completed":
                fail(f"run {run_id} finished with status={status or 'unknown'}")
            if (conclusion or "").lower() != "success":
                fail(f"run {run_id} finished with conclusion={conclusion or 'unknown'}")
            return 0

        if attempt < attempts:
            time.sleep(poll_seconds)

    emit(read_view(run_id, "simple"))
    fail(
        f"run {run_id} timed out after {attempts} attempts; "
        f"last status={status or 'unknown'}"
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Discover a run by exact full Head SHA, or validate an explicit run ID, then watch it.",
        epilog="The final simple view includes jobs; mismatch, failure, and timeout exit nonzero.",
    )
    parser.add_argument("commit_sha", metavar="commit-sha", help="full commit SHA to match exactly")
    parser.add_argument("run_id", metavar="run-id", nargs="?", type=positive_int)
    parser.add_argument("--branch", help="filter discovery by branch")
    parser.add_argument("--event", help="filter discovery by event")
    parser.add_argument("--since", default="24h", help="discovery window (default: 24h)")
    parser.add_argument("--limit", type=positive_int, default=30, help="discovery limit (default: 30)")
    parser.add_argument("--attempts", type=positive_int, default=30, help="maximum polls (default: 30)")
    parser.add_argument(
        "--poll-seconds",
        type=nonnegative_int,
        default=60,
        help="delay between polls (default: 60)",
    )
    parser.add_argument(
        "--repo",
        help="Gitea repository slug or local repository path passed to tea; default infers from the current Git remote",
    )
    args = parser.parse_args()
    global REPO_OVERRIDE
    REPO_OVERRIDE = args.repo

    if not args.commit_sha:
        fail("commit-sha must not be empty")
    run_id = str(args.run_id) if args.run_id is not None else discover_run(args, args.commit_sha)
    if args.run_id is not None:
        validate_explicit_run(run_id, args.commit_sha)
    return watch_run(run_id, args.attempts, args.poll_seconds)


if __name__ == "__main__":
    raise SystemExit(main())
