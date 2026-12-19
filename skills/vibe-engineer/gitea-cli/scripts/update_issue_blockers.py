#!/usr/bin/env python3
"""Sync a Vibe triage export's filed current candidates into Gitea Blocked by sections."""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import NoReturn

HEADING_PATTERN = re.compile(r"^## (.+?)\s*$", re.MULTILINE)
BLOCKED_HEADING = re.compile(r"^## Blocked by\s*$", re.MULTILINE)
DISPOSITIONS = ("pending", "current", "deferred", "wontfix")
EXPORT_FIELDS = {"candidates"}
ENTRY_FIELDS = {"id", "disposition", "issue", "summary", "blocked_by", "blockers"}
BLOCKER_FIELDS = {"id", "issue"}


def fail(message: str) -> NoReturn:
    raise SystemExit(f"update_issue_blockers: {message}")


def run_tea(args: list[str]) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(["tea", *args], capture_output=True, text=True)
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
        document = json.loads(result.stdout)
    except json.JSONDecodeError as error:
        fail(f"cannot parse issue #{number} JSON: {error}")
    if not isinstance(document, dict):
        fail(f"issue #{number} JSON is not an object")
    return document


def positive_issue(value: object, where: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        fail(f"{where} must be a positive issue number")
    return value


def load_export(source: str) -> list[dict]:
    """Read the provider-neutral triage export from a file path, or '-' for stdin."""
    if source == "-":
        text = sys.stdin.read()
    else:
        try:
            text = Path(source).expanduser().read_text(encoding="utf-8")
        except OSError as error:
            fail(f"cannot read --export {source}: {error}")
    try:
        export = json.loads(text)
    except json.JSONDecodeError as error:
        fail(f"cannot parse --export JSON: {error}")
    if not isinstance(export, dict) or set(export) != EXPORT_FIELDS:
        fail("export must be an object with exactly a 'candidates' field")
    candidates = export["candidates"]
    if not isinstance(candidates, list):
        fail("export.candidates must be a list")
    entries = []
    for index, entry in enumerate(candidates):
        where = f"export.candidates[{index}]"
        if not isinstance(entry, dict) or set(entry) != ENTRY_FIELDS:
            fail(f"{where} must be an object with fields {', '.join(sorted(ENTRY_FIELDS))}")
        if not isinstance(entry["id"], str) or not entry["id"]:
            fail(f"{where}.id must be a non-empty string")
        if entry["disposition"] not in DISPOSITIONS:
            fail(f"{where}.disposition must be one of: {', '.join(DISPOSITIONS)}")
        if entry["issue"] is not None:
            positive_issue(entry["issue"], f"{where}.issue")
        if not isinstance(entry["summary"], str):
            fail(f"{where}.summary must be a string")
        if not isinstance(entry["blocked_by"], list) or not all(
            isinstance(item, str) for item in entry["blocked_by"]
        ):
            fail(f"{where}.blocked_by must be a list of candidate IDs")
        if not isinstance(entry["blockers"], list):
            fail(f"{where}.blockers must be a list")
        blockers = []
        for blocker in entry["blockers"]:
            if not isinstance(blocker, dict) or set(blocker) != BLOCKER_FIELDS:
                fail(f"{where}.blockers entries must be objects with fields {', '.join(sorted(BLOCKER_FIELDS))}")
            if not isinstance(blocker["id"], str):
                fail(f"{where}.blockers[].id must be a string")
            if blocker["issue"] is not None:
                positive_issue(blocker["issue"], f"{where}.blockers[].issue")
            blockers.append(blocker)
        entries.append({**entry, "blockers": blockers})
    return entries


def classify(entry: dict) -> tuple[str, str, list[int]]:
    """Decide by candidate type whether its blockers reach a ticket body."""
    if entry["disposition"] != "current":
        return "skip", f"{entry['disposition']} candidates carry no ticket blockers", []
    if entry["issue"] is None:
        return "skip", "unfiled requirement keeps blockers only in the triage ledger", []
    blockers = []
    for blocker in entry["blockers"]:
        if blocker["issue"] is None:
            return "waiting", f"blocker {blocker['id']} is unfiled", []
        number = blocker["issue"]
        if number == entry["issue"]:
            fail(f"{entry['id']}: issue #{number} cannot be blocked by itself")
        if number not in blockers:
            blockers.append(number)
    return "update", "", blockers


def blocked_body(body: str, blockers: list[int]) -> str:
    lines = "\n".join(f"- #{number}" for number in blockers)
    if not lines:
        lines = "- None (can start immediately)"
    match = BLOCKED_HEADING.search(body)
    if match is None:
        return body.rstrip() + f"\n\n## Blocked by\n\n{lines}\n"
    next_heading = HEADING_PATTERN.search(body, match.end())
    if next_heading is None:
        return body[: match.start()] + f"## Blocked by\n\n{lines}\n"
    return body[: match.start()] + f"## Blocked by\n\n{lines}\n\n" + body[next_heading.start() :]


def same_body(left: str, right: str) -> bool:
    """Gitea strips trailing newlines when storing a body; compare modulo exactly that."""
    return left.rstrip("\n") == right.rstrip("\n")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Sync a Vibe triage export into Gitea: only filed current candidates get a "
            "Blocked by section, and only once every blocker is filed."
        )
    )
    parser.add_argument(
        "--export",
        required=True,
        help="vibe_state.py triage-export output path, or '-' to read stdin",
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="report planned writes without editing issues"
    )
    args = parser.parse_args()
    entries = load_export(args.export)
    if not entries:
        print("no candidates in export")
        return

    for entry in entries:
        action, reason, blockers = classify(entry)
        label = ", ".join(f"#{number}" for number in blockers) or "none"
        if action != "update":
            print(f"{entry['id']}: {action} ({reason})")
            continue
        number = entry["issue"]
        issue = read_issue(number)
        for blocker in blockers:
            read_issue(blocker)
        body = issue.get("body") or ""
        updated = blocked_body(body, blockers)
        if same_body(updated, body):
            print(f"{entry['id']}: #{number} unchanged (blocked_by {label})")
            continue
        if args.dry_run:
            print(f"{entry['id']}: #{number} would set blocked_by {label}")
            continue
        check(
            run_tea(["issues", "edit", str(number), "-d", updated]),
            f"write Blocked by for issue #{number}",
        )
        stored = read_issue(number).get("body") or ""
        if not same_body(stored, updated):
            fail(f"issue #{number} read-back body differs from the requested update")
        print(f"{entry['id']}: #{number} blocked_by {label}")


if __name__ == "__main__":
    main()
