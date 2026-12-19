#!/usr/bin/env python3
"""Publish a validated ticket graph to Gitea, or verify a published graph."""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import NoReturn

NUMBER_PATTERN = re.compile(r"# #([0-9]+)")
HEADING_PATTERN = re.compile(r"^## (.+?)\s*$", re.MULTILINE)
CATEGORIES = {"bug", "enhancement"}
STATES = {"needs-triage", "needs-info", "ready-for-agent", "ready-for-human", "wontfix"}
PLAN_FIELDS = {"category", "state", "spec", "tickets"}
KEY_PATTERN = re.compile(r"^[A-Za-z][A-Za-z0-9._-]*$")
SPEC_FIELDS = {"title", "body", "category", "state"}
TICKET_FIELDS = {"key", "title", "body", "blocked_by", "category", "state"}


def fail(message: str) -> NoReturn:
    raise SystemExit(f"publish_spec_tickets: {message}")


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


def check_label_fields(issue: dict, expected_type: str) -> list[str]:
    labels = set(label_names(issue))
    errors = []
    types = labels & {"spec", "impl"}
    if types != {expected_type}:
        errors.append(
            f"labels must carry only the '{expected_type}' type label, found: {sorted(types) or '(none)'}"
        )
    categories = labels & CATEGORIES
    if len(categories) != 1:
        errors.append(
            f"labels must include exactly one category ({'/'.join(sorted(CATEGORIES))}), found: {sorted(categories) or '(none)'}"
        )
    states = labels & STATES
    if len(states) != 1:
        errors.append(
            f"labels must include exactly one triage state, found: {sorted(states) or '(none)'}"
        )
    return errors


def heading_present(body: str, heading: str) -> bool:
    return any(match.group(1).strip() == heading for match in HEADING_PATTERN.finditer(body))


def validate_text(container: dict, field: str, where: str) -> str:
    value = container.get(field)
    if not isinstance(value, str) or not value.strip():
        fail(f"{where}.{field} must be a non-empty string")
    return value


def validate_choice(container: dict, field: str, choices: set[str], where: str) -> str:
    value = container.get(field)
    if not isinstance(value, str) or value not in choices:
        fail(f"{where}.{field} must be one of: {', '.join(sorted(choices))}")
    return value


def decode_plan(text: str, path: Path) -> object:
    if path.suffix.lower() != ".toml":
        try:
            return json.loads(text)
        except json.JSONDecodeError as error:
            fail(f"cannot parse --plan {path} JSON: {error}")
    import tomllib  # stdlib since Python 3.11; JSON plans never need it

    try:
        return tomllib.loads(text)
    except tomllib.TOMLDecodeError as error:
        fail(f"cannot parse --plan {path} TOML: {error}")


def load_plan(path_text: str) -> dict:
    path = Path(path_text).expanduser()
    try:
        raw = decode_plan(path.read_text(encoding="utf-8"), path)
    except OSError as error:
        fail(f"cannot read --plan {path}: {error}")
    if not isinstance(raw, dict):
        fail("plan root must be an object")
    unknown = set(raw) - PLAN_FIELDS
    if unknown:
        fail(f"unknown plan field(s): {', '.join(sorted(unknown))}")
    default_category = validate_choice(raw, "category", CATEGORIES, "plan")
    default_state = raw.get("state", "ready-for-agent")
    validate_choice({"state": default_state}, "state", STATES, "plan")

    spec = raw.get("spec")
    if not isinstance(spec, dict):
        fail("plan.spec must be an object")
    unknown = set(spec) - SPEC_FIELDS
    if unknown:
        fail(f"unknown plan.spec field(s): {', '.join(sorted(unknown))}")
    spec_title = validate_text(spec, "title", "plan.spec")
    spec_body = validate_text(spec, "body", "plan.spec")
    spec_category = validate_choice({**spec, "category": spec.get("category", default_category)}, "category", CATEGORIES, "plan.spec")
    spec_state = validate_choice({**spec, "state": spec.get("state", default_state)}, "state", STATES, "plan.spec")
    if heading_present(spec_body, "Implementation tickets"):
        fail("plan.spec.body must not contain an 'Implementation tickets' heading; the script generates it")

    tickets = raw.get("tickets")
    if not isinstance(tickets, list) or not tickets:
        fail("plan.tickets must be a non-empty list")
    entries = []
    keys = set()
    for index, ticket in enumerate(tickets):
        where = f"plan.tickets[{index}]"
        if not isinstance(ticket, dict):
            fail(f"{where} must be an object")
        unknown = set(ticket) - TICKET_FIELDS
        if unknown:
            fail(f"unknown {where} field(s): {', '.join(sorted(unknown))}")
        key = ticket.get("key")
        if not isinstance(key, str) or not key.strip():
            fail(f"{where}.key must be a non-empty string")
        key = key.strip()
        if not KEY_PATTERN.match(key):
            fail(f"{where}.key {key!r} must be a plan-local name starting with a letter, not an issue number")
        if key in keys:
            fail(f"duplicate ticket key: {key}")
        keys.add(key)
        title = validate_text(ticket, "title", where)
        body = validate_text(ticket, "body", where)
        if heading_present(body, "Parent") or heading_present(body, "Blocked by"):
            fail(f"{where}.body must not contain Parent or Blocked by headings; the script generates them")
        blockers = ticket.get("blocked_by", [])
        if not isinstance(blockers, list):
            fail(f"{where}.blocked_by must be a list")
        blocked_by = []
        for blocker in blockers:
            if not isinstance(blocker, str) or not blocker.strip():
                fail(f"{where}.blocked_by entries must be non-empty strings")
            blocker = blocker.strip()
            if blocker.startswith("#") or blocker.isdigit():
                fail(f"{where}.blocked_by uses {blocker!r}; refer to plan ticket keys, never pre-written issue numbers")
            if not KEY_PATTERN.match(blocker):
                fail(f"{where}.blocked_by key {blocker!r} must start with a letter")
            if blocker not in blocked_by:
                blocked_by.append(blocker)
        if key in blocked_by:
            fail(f"{where} cannot be blocked by itself")
        category = validate_choice({**ticket, "category": ticket.get("category", default_category)}, "category", CATEGORIES, where)
        state = validate_choice({**ticket, "state": ticket.get("state", default_state)}, "state", STATES, where)
        entries.append(
            {
                "key": key,
                "title": title,
                "body": body,
                "blocked_by": blocked_by,
                "category": category,
                "state": state,
            }
        )

    for entry in entries:
        for blocker in entry["blocked_by"]:
            if blocker not in keys:
                fail(f"ticket {entry['key']} is blocked by unknown key {blocker}")

    remaining = {entry["key"]: set(entry["blocked_by"]) for entry in entries}
    ordered = []
    while remaining:
        ready = next((entry for entry in entries if entry["key"] in remaining and not remaining[entry["key"]]), None)
        if ready is None:
            fail(f"ticket graph has a cycle among: {', '.join(sorted(remaining))}")
        ordered.append(ready)
        remaining.pop(ready["key"])
        for blockers in remaining.values():
            blockers.discard(ready["key"])

    return {
        "spec": {
            "title": spec_title,
            "body": spec_body,
            "labels": ["spec", spec_category, spec_state],
        },
        "tickets": ordered,
    }


def create_issue(title: str, body: str, labels: list[str]) -> tuple[int, dict]:
    result = run_tea(["issues", "create", "-t", title, "-d", body, "-L", ",".join(labels)])
    if result.stderr.strip():
        fail(f"create issue {title!r} reported an error: {result.stderr.strip()}")
    check(result, f"create issue {title!r}")
    match = NUMBER_PATTERN.search(result.stdout)
    if match is None:
        fail(f"cannot find the new issue number in create output: {result.stdout.strip()!r}")
    number = int(match.group(1))

    issue = read_issue(number)
    if not (issue.get("body") or "").strip():
        fail(f"issue #{number} read-back has an empty body")
    if issue.get("title") != title:
        fail(f"issue #{number} title mismatch: {issue.get('title')!r} != {title!r}")
    present = label_names(issue)
    missing = [name for name in labels if name not in present]
    if missing:
        check(
            run_tea(["issues", "edit", str(number), "--add-labels", ",".join(missing)]),
            "add missing labels",
        )
        issue = read_issue(number)
        present = label_names(issue)
        missing = [name for name in labels if name not in present]
        if missing:
            fail(f"issue #{number} still missing labels after retry: {', '.join(missing)}")
    return number, issue


def implementation_body(entry: dict, parent: int, blocker_numbers: list[int]) -> str:
    blocked = "\n".join(f"- #{number}" for number in blocker_numbers)
    if not blocked:
        blocked = "- None (can start immediately)"
    return (
        f"## Parent\n\n- #{parent}\n\n"
        f"{entry['body'].strip()}\n\n"
        f"## Blocked by\n\n{blocked}\n"
    )


def checklist_lines(entries: list[dict], numbers: dict[str, int]) -> list[str]:
    lines = []
    for entry in entries:
        blockers = [f"#{numbers[key]}" for key in entry["blocked_by"]]
        suffix = f"blocked by {', '.join(blockers)}" if blockers else "ready immediately"
        lines.append(f"- [ ] #{numbers[entry['key']]} {entry['title']} — {suffix}")
    return lines


def section_body(body: str, heading: str) -> str | None:
    match = re.search(rf"^## {re.escape(heading)}\s*$", body, re.MULTILINE)
    if match is None:
        return None
    rest = body[match.end() :]
    next_heading = HEADING_PATTERN.search(rest.lstrip("\n"))
    if next_heading is not None:
        rest = rest.lstrip("\n")[: next_heading.start()]
    return rest


def parse_checklist(body: str) -> tuple[list[dict], list[str]]:
    content = section_body(body, "Implementation tickets")
    if content is None:
        return [], ["missing '## Implementation tickets' section"]
    entries = []
    errors = []
    seen = set()
    for raw_line in content.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        match = re.match(r"^- \[([ xX])\] #(\d+) (.+)$", line)
        if match is None:
            errors.append(f"malformed checklist line: {line!r}")
            continue
        number = int(match.group(2))
        rest = match.group(3)
        if " — " not in rest:
            errors.append(f"checklist line for #{number} has no ' — ' separator: {line!r}")
            continue
        title, suffix = rest.rsplit(" — ", 1)
        if number in seen:
            errors.append(f"duplicate checklist entry for #{number}")
            continue
        seen.add(number)
        if suffix.strip() == "ready immediately":
            blockers = []
        elif suffix.strip().startswith("blocked by "):
            blockers = [int(value) for value in re.findall(r"#(\d+)", suffix)]
            if not blockers:
                errors.append(f"checklist line for #{number} has no blocker references")
        else:
            errors.append(f"checklist line for #{number} has invalid suffix: {suffix!r}")
            continue
        entries.append({"number": number, "title": title.strip(), "blocked_by": blockers})
    if not entries and not errors:
        errors.append("'## Implementation tickets' section has no tickets")
    return entries, errors


def parse_parent(body: str) -> tuple[list[int], list[str]]:
    content = section_body(body, "Parent")
    if content is None:
        return [], ["missing '## Parent' section"]
    numbers = [int(value) for value in re.findall(r"^- #(\d+)\s*$", content, re.MULTILINE)]
    if len(numbers) != 1:
        return [], [f"'## Parent' must contain exactly one '- #<n>' line, found {len(numbers)}"]
    return numbers, []


def parse_blockers(body: str) -> tuple[list[int], list[str]]:
    content = section_body(body, "Blocked by")
    if content is None:
        return [], ["missing '## Blocked by' section"]
    lines = [line.strip() for line in content.splitlines() if line.strip()]
    if not lines:
        return [], ["'## Blocked by' section is empty"]
    if any("None (can start immediately)" in line for line in lines):
        if len(lines) == 1 and lines[0] == "- None (can start immediately)":
            return [], []
        return [], ["'## Blocked by' mixes 'None (can start immediately)' with blocker lines"]
    numbers = []
    for line in lines:
        if not line.startswith("- "):
            return [], [f"malformed '## Blocked by' line: {line!r}"]
        found = [int(value) for value in re.findall(r"#(\d+)", line)]
        if not found:
            return [], [f"'## Blocked by' line has no ticket reference: {line!r}"]
        numbers.extend(found)
    if len(numbers) != len(set(numbers)):
        return [], ["'## Blocked by' repeats a ticket reference"]
    return numbers, []


def verify_graph(spec_number: int) -> list[str]:
    errors = []
    spec = read_issue(spec_number)
    errors.extend(f"spec ticket #{spec_number}: {error}" for error in check_label_fields(spec, "spec"))

    entries, parse_errors = parse_checklist(spec.get("body") or "")
    errors.extend(f"spec ticket #{spec_number}: {error}" for error in parse_errors)
    if not entries:
        return errors

    listed = {entry["number"] for entry in entries}
    seen: set[int] = set()
    for entry in entries:
        number = entry["number"]
        for blocker in entry["blocked_by"]:
            if blocker == number:
                errors.append(f"spec checklist: ticket #{number} is blocked by itself")
            elif blocker not in listed:
                errors.append(f"spec checklist: ticket #{number} is blocked by unlisted #{blocker}")
            elif blocker not in seen:
                errors.append(f"spec checklist: ticket #{number} appears before its blocker #{blocker}")
        seen.add(number)

    for entry in entries:
        number = entry["number"]
        try:
            issue = read_issue(number)
        except SystemExit as error:
            errors.append(f"cannot read implementation ticket #{number}: {error}")
            continue
        title = issue.get("title") or ""
        if title != entry["title"]:
            errors.append(f"issue #{number} title mismatch: {title!r} != checklist {entry['title']!r}")
        errors.extend(f"issue #{number}: {error}" for error in check_label_fields(issue, "impl"))

        parent_numbers, parent_errors = parse_parent(issue.get("body") or "")
        for error in parent_errors:
            errors.append(f"issue #{number}: {error}")
        if parent_numbers and parent_numbers != [spec_number]:
            errors.append(
                f"issue #{number} Parent is {parent_numbers} instead of [#{spec_number}]"
            )
        blocker_numbers, blocker_errors = parse_blockers(issue.get("body") or "")
        for error in blocker_errors:
            errors.append(f"issue #{number}: {error}")
        if not blocker_errors and blocker_numbers != entry["blocked_by"]:
            errors.append(
                f"issue #{number} Blocked by is {blocker_numbers} but checklist says {entry['blocked_by']}"
            )
    return errors


def publish(plan: dict, dry_run: bool) -> None:
    spec = plan["spec"]
    entries = plan["tickets"]
    if dry_run:
        print(f"dry-run: spec: {spec['title']} labels: {', '.join(spec['labels'])}")
        for index, entry in enumerate(entries, start=1):
            blockers = ", ".join(entry["blocked_by"]) if entry["blocked_by"] else "ready immediately"
            if blockers != "ready immediately":
                blockers = f"blocked by {blockers}"
            print(f"dry-run: {index}. {entry['key']}: {entry['title']} — {blockers} labels: {', '.join(['impl', entry['category'], entry['state']])}")
        print(f"dry-run: {len(entries)} ticket(s) planned; no changes made")
        return

    created: dict[str, int] = {}
    numbers: dict[str, int] = {}
    try:
        placeholder = f"{spec['body'].strip()}\n\n## Implementation tickets\n\nPublishing in progress.\n"
        spec_number, _ = create_issue(spec["title"], placeholder, spec["labels"])
        created["spec"] = spec_number

        for entry in entries:
            blocker_numbers = [numbers[key] for key in entry["blocked_by"]]
            body = implementation_body(entry, spec_number, blocker_numbers)
            labels = ["impl", entry["category"], entry["state"]]
            number, _ = create_issue(entry["title"], body, labels)
            created[entry["key"]] = number
            numbers[entry["key"]] = number

        final_body = (
            f"{spec['body'].strip()}\n\n## Implementation tickets\n\n"
            + "\n".join(checklist_lines(entries, numbers))
            + "\n"
        )
        check(
            run_tea(["issues", "edit", str(spec_number), "-d", final_body]),
            f"update spec ticket #{spec_number} checklist",
        )
        readback = read_issue(spec_number)
        if (readback.get("body") or "").rstrip() != final_body.rstrip():
            fail(f"spec ticket #{spec_number} body read-back differs from the checklist update")

        errors = verify_graph(spec_number)
        if errors:
            for error in errors:
                print(f"publish_spec_tickets: {error}", file=sys.stderr)
            raise SystemExit("published graph failed verification")
    except SystemExit as error:
        if created:
            summary = ", ".join(
                f"{key} #{number}" for key, number in [("spec", created.get("spec"))] if number
            )
            ticket_summary = ", ".join(
                f"{key} #{number}" for key, number in created.items() if key != "spec"
            )
            if ticket_summary:
                summary = f"{summary}; {ticket_summary}" if summary else ticket_summary
            remaining = [entry["key"] for entry in entries if entry["key"] not in created]
            message = str(error)
            message += f"\ncreated: {summary}"
            if remaining:
                message += f"\nremaining: {', '.join(remaining)}"
            raise SystemExit(message)
        raise

    print(f"spec: #{spec_number} {spec['title']}")
    for entry in entries:
        print(f"ticket: {entry['key']} -> #{numbers[entry['key']]} {entry['title']}")
    print(f"verified: spec #{spec_number} with {len(entries)} implementation ticket(s)")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Publish a validated ticket graph (spec coordination ticket plus implementation tickets) to Gitea, or verify an existing graph. Plan keys are placeholders resolved to issue numbers only after creation.",
        epilog="Plan bodies omit Parent, Blocked by, and Implementation tickets; the script generates them with real issue numbers.",
    )
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument(
        "--plan",
        help="plan file for publishing: TOML, or JSON with the same structure (chosen by extension)",
    )
    source.add_argument("--verify", type=int, help="verify the graph rooted at this spec issue number")
    parser.add_argument("--dry-run", action="store_true", help="with --plan, print the publication order without creating issues")
    args = parser.parse_args()
    if args.dry_run and args.plan is None:
        fail("--dry-run requires --plan")
    if args.verify is not None:
        if args.verify < 1:
            fail("--verify issue number must be positive")
        errors = verify_graph(args.verify)
        if errors:
            for error in errors:
                print(f"publish_spec_tickets: {error}", file=sys.stderr)
            raise SystemExit(1)
        spec = read_issue(args.verify)
        entries, _ = parse_checklist(spec.get("body") or "")
        print(f"verified: spec #{args.verify} with {len(entries)} implementation ticket(s)")
        return
    publish(load_plan(args.plan), args.dry_run)


if __name__ == "__main__":
    main()
