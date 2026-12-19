#!/usr/bin/env python3
"""Track vibe-mode workflow efforts and compute change-dependency frontier guidance."""

import argparse
import fcntl
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from typing import NoReturn

CHANGES = Path("changes")
ARCHIVE = CHANGES / "archive"
REPOS_ROOT = Path("repos")
STATE_ROOT = Path("progress/vibe")
STAGES = ("explore", "propose", "tickets", "implement", "rework", "integrating", "retro", "done")
PRE_IMPLEMENT = {"explore", "propose", "tickets"}
STATUSES = ("active", "paused", "interrupted", "blocked", "done")
TRIAGE_OUTCOMES = ("current", "deferred", "wontfix")
TRIAGE_STATUSES = ("pending", *TRIAGE_OUTCOMES)
TRIAGE_SUMMARY_LIMIT = 240
STAGE_REFERENCE = {
    "explore": "reference/EXPLORE.md",
    "propose": "reference/PROPOSE.md",
    "tickets": "reference/TICKETS.md",
    "implement": "reference/IMPLEMENT.md",
    "rework": "reference/REWORK.md",
    "integrating": "reference/INTEGRATING.md",
    "retro": "reference/RETRO.md",
    "done": "none",
}
LEGACY_STAGES = {"after-merged": "integrating"}
CHANGE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
DEPENDENCY_LINE = re.compile(r"(?mi)^\s*Change dependencies:\s*(.*?)\s*$")
BACKTICK = re.compile(r"`([^`\n]+)`")
HEADING = re.compile(r"^##\s+(.+?)\s*$", re.MULTILINE)
FRONTMATTER = re.compile(r"\A---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)", re.S)
TRIAGE_RECORD = re.compile(
    r"- (pending|current|deferred|wontfix) \| (c[1-9][0-9]*) \| "
    r"(#[1-9][0-9]*|none) \| (c[1-9][0-9]*(?:,[ ]?c[1-9][0-9]*)*|none) \| ([^|]+)"
)
LESSON_LIMIT_EFFORT = 3
LESSON_LIMIT_TOTAL = 5
HISTORY_LIMIT = 20


def fail(message: str) -> NoReturn:
    raise SystemExit(f"vibe_state: {message}")


def atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.tmp")
    temporary.write_text(text, encoding="utf-8")
    os.replace(temporary, path)


def git(*args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(["git", *args], capture_output=True, text=True)
    if check and result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip() or "git failed"
        fail(" ".join(args) + f": {detail}")
    return result


def project_home() -> Path:
    root = Path(git("rev-parse", "--show-toplevel").stdout.strip()).resolve()
    if root != Path.cwd().resolve():
        fail("run from the project home root")
    if not (root / REPOS_ROOT).is_dir() or not (root / CHANGES).is_dir():
        fail(f"run from the project home root ({REPOS_ROOT}/ and {CHANGES}/ required)")
    return root


def valid_change(name: str) -> str:
    if not CHANGE_NAME.match(name):
        fail(f"invalid change name: {name!r}")
    return name


def valid_effort(name: str) -> str:
    if not CHANGE_NAME.match(name):
        fail(f"invalid effort id: {name!r}")
    return name


def state_path(home: Path, effort: str) -> Path:
    return home / STATE_ROOT / effort / "state.md"


def lessons_path(home: Path, effort: str) -> Path:
    return home / STATE_ROOT / effort / "lessons.json"


def retro_path(home: Path, effort: str) -> Path:
    return home / STATE_ROOT / effort / "retro.json"


def triage_record_path(home: Path, effort: str) -> Path:
    return home / STATE_ROOT / effort / "triage-record.md"


def active_changes(home: Path) -> list[str]:
    root = home / CHANGES
    if not root.is_dir():
        return []
    return sorted(
        path.name for path in root.iterdir() if path.is_dir() and path.name != "archive"
    )


def archived_changes(home: Path) -> set[str]:
    root = home / ARCHIVE
    if not root.is_dir():
        return set()
    names = set()
    for path in root.iterdir():
        if path.is_dir():
            names.add(re.sub(r"^\d{4}-\d{2}-\d{2}-", "", path.name))
    return names


def section(text: str, heading: str) -> str | None:
    match = re.search(rf"^## {re.escape(heading)}\s*$", text, re.MULTILINE)
    if match is None:
        return None
    rest = text[match.end() :]
    next_heading = HEADING.search(rest.lstrip("\n"))
    if next_heading is not None:
        rest = rest.lstrip("\n")[: next_heading.start()]
    return rest


def declared_dependencies(home: Path, change: str) -> tuple[list[str], list[str]]:
    path = home / CHANGES / change / "proposal.md"
    if not path.is_file():
        return [], []
    text = path.read_text(encoding="utf-8")
    dep_section = section(text, "Dependencies")
    if dep_section is None:
        return [], []
    matches = DEPENDENCY_LINE.findall(dep_section)
    if not matches:
        return [], [
            f"{change}: proposal.md '## Dependencies' needs a 'Change dependencies:' line (use 'none' when empty)"
        ]
    if len(matches) > 1:
        return [], [f"{change}: proposal.md has more than one 'Change dependencies:' line"]
    value = matches[0].strip()
    if value.lower() == "none":
        return [], []
    if not value:
        return [], [f"{change}: 'Change dependencies:' line is empty (use 'none')"]
    names = [token.strip() for token in BACKTICK.findall(value)]
    leftover = BACKTICK.sub("", value).replace(",", "").strip()
    if leftover:
        return [], [
            f"{change}: unexpected text in 'Change dependencies:': {leftover!r}; use backticked change names separated by commas"
        ]
    if not names:
        return [], [f"{change}: 'Change dependencies:' has no backticked change names"]
    ordered: list[str] = []
    for name in names:
        if name not in ordered:
            ordered.append(name)
    return ordered, []


def build_dependency_graph(home: Path) -> tuple[dict[str, list[str]], dict[str, list[str]], list[str]]:
    active = active_changes(home)
    active_set = set(active)
    archived = archived_changes(home)
    errors: list[str] = []
    active_deps: dict[str, list[str]] = {}
    broken: set[str] = set()
    for change in active:
        deps, dep_errors = declared_dependencies(home, change)
        errors.extend(dep_errors)
        if dep_errors:
            broken.add(change)
        blockers: list[str] = []
        for dep in deps:
            if dep == change:
                errors.append(f"{change}: depends on itself")
                broken.add(change)
            elif dep in active_set:
                blockers.append(dep)
            elif dep in archived:
                pass
            else:
                errors.append(f"{change}: unknown change dependency {dep!r}")
                broken.add(change)
        active_deps[change] = blockers

    state: dict[str, int] = {}
    stack: list[str] = []

    def visit(node: str) -> None:
        state[node] = 1
        stack.append(node)
        for dep in active_deps.get(node, []):
            if state.get(dep, 0) == 0:
                visit(dep)
            elif state.get(dep, 1) == 1:
                cycle = stack[stack.index(dep) :] + [dep]
                errors.append("dependency cycle: " + " -> ".join(cycle))
        stack.pop()
        state[node] = 2

    for change in active:
        if state.get(change, 0) == 0:
            visit(change)
    return active_deps, {name: blockers for name, blockers in active_deps.items()}, errors


def parse_state(path: Path) -> dict[str, str]:
    text = path.read_text(encoding="utf-8")
    match = FRONTMATTER.match(text)
    if match is None:
        fail(f"{path}: missing frontmatter")
    fields: dict[str, str] = {}
    for raw_line in match.group(1).splitlines():
        if not raw_line.strip():
            continue
        if ":" not in raw_line:
            fail(f"{path}: malformed frontmatter line {raw_line!r}")
        key, value = raw_line.split(":", 1)
        fields[key.strip()] = value.strip()
    for required in ("change", "stage", "status", "updated_at", "next"):
        if required not in fields:
            fail(f"{path}: missing frontmatter field {required}")
    fields.setdefault("effort", path.parent.name)
    fields.setdefault("parent", "none")
    fields["stage"] = LEGACY_STAGES.get(fields["stage"], fields["stage"])
    if not CHANGE_NAME.match(fields["effort"]):
        fail(f"{path}: invalid effort id {fields['effort']!r}")
    if fields["stage"] not in STAGES:
        fail(f"{path}: invalid stage {fields['stage']!r}")
    if fields["status"] not in STATUSES:
        fail(f"{path}: invalid status {fields['status']!r}")
    fields.setdefault("goal", "(none)")
    fields.setdefault("interruption", "none")
    return fields


def write_state(path: Path, fields: dict[str, str], body: str) -> None:
    order = (
        "effort",
        "change",
        "parent",
        "goal",
        "stage",
        "status",
        "updated_at",
        "next",
        "interruption",
    )
    lines = ["---"]
    for key in order:
        lines.append(f"{key}: {fields.get(key, '(none)')}")
    lines.append("---")
    atomic_write(path, "\n".join(lines) + "\n" + body)


def split_state_text(text: str) -> tuple[dict[str, str], str]:
    match = FRONTMATTER.match(text)
    if match is None:
        fail("state file missing frontmatter")
    fields: dict[str, str] = {}
    for raw_line in match.group(1).splitlines():
        if raw_line.strip() and ":" in raw_line:
            key, value = raw_line.split(":", 1)
            fields[key.strip()] = value.strip()
    body = text[match.end() :]
    return fields, body


def tracked_states(home: Path) -> dict[str, tuple[Path, dict[str, str]]]:
    root = home / STATE_ROOT
    result: dict[str, tuple[Path, dict[str, str]]] = {}
    if not root.is_dir():
        return result
    for path in sorted(root.glob("*/state.md")):
        effort = path.parent.name
        fields = parse_state(path)
        if fields.get("effort") != effort:
            fail(f"{path}: effort {fields.get('effort')!r} does not match directory {effort!r}")
        result[effort] = (path, fields)
    return result


def resolve_target(
    home: Path, change: str | None = None, effort: str | None = None
) -> tuple[str, Path, dict[str, str]]:
    if change and effort:
        fail("specify either --change or --effort, not both")
    if not change and not effort:
        fail("specify --change <change> or --effort <effort>")
    if effort:
        effort_id = valid_effort(effort)
        path = state_path(home, effort_id)
        if not path.exists():
            fail(f"no tracked state for effort {effort_id}")
        return effort_id, path, parse_state(path)
    name = valid_change(change or "")
    matches = [
        (effort_id, path, fields)
        for effort_id, (path, fields) in tracked_states(home).items()
        if fields.get("change") == name
    ]
    if not matches:
        fail(
            f"no tracked effort for change {name}; creating one requires explicit user authorization: "
            f"run init --change {name} --stage <stage> after the user authorizes tracking"
        )
    if len(matches) > 1:
        ids = ", ".join(sorted(effort_id for effort_id, _, _ in matches))
        fail(f"multiple tracked efforts reference change {name}: {ids}; use --effort <effort-id>")
    return matches[0]


def resolve_parent(home: Path, value: str) -> str:
    value = value.strip()
    if not value or value == "none":
        return "none"
    states = tracked_states(home)
    if value in states:
        return value
    matches = [effort_id for effort_id, (_, fields) in states.items() if fields.get("change") == value]
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        ids = ", ".join(sorted(matches))
        fail(f"multiple tracked efforts reference parent change {value}: {ids}; use an effort id")
    fail(f"parent {value!r} is not a tracked effort or change; initialize the parent first")


def generate_effort_id(home: Path, change: str) -> str:
    root = home / STATE_ROOT
    for _ in range(100):
        candidate = f"{change}-{secrets.token_hex(2)}"
        if not (root / candidate).exists():
            return candidate
    fail(f"could not allocate a unique effort id for {change}")


def validate_transition(old: str, new: str) -> None:
    if old == new:
        return
    if old in PRE_IMPLEMENT:
        if new in PRE_IMPLEMENT:
            return
        if new == "implement" and old == "tickets":
            return
        fail(
            f"cannot transition from {old} to {new}; enter implement only from tickets, and never return from implement to explore/propose/tickets"
        )
    if old == "implement":
        if new == "rework":
            return
        fail(
            f"cannot transition from implement to {new}; implement moves to rework at the first PR push (interrupt and resume implement instead)"
        )
    if old == "rework":
        if new == "integrating":
            return
        fail(
            f"cannot transition from rework to {new}; rework closes to integrating at merge (interrupt and resume rework instead)"
        )
    if old == "integrating":
        if new == "retro":
            return
        fail(f"cannot transition from integrating to {new}; finish post-merge operations, spec-archive, and cleanup before retro")
    if old == "retro":
        if new == "done":
            return
        fail(f"cannot transition from retro to {new}; retro closes only to done")
    fail(f"cannot transition from done to {new}")


def print_status(home: Path) -> int:
    active = active_changes(home)
    active_set = set(active)
    archived = archived_changes(home)
    dependencies, _, graph_errors = build_dependency_graph(home)
    errors = list(graph_errors)
    broken = set()
    for error in errors:
        match = re.match(r"^([A-Za-z0-9._-]+):", error)
        if match:
            broken.add(match.group(1))
    if "dependency cycle:" in " ".join(errors):
        broken.update(active)

    states = tracked_states(home)
    by_change: dict[str, list[str]] = {}
    tracked: list[tuple[str, str, dict[str, str]]] = []
    for effort, (_, fields) in states.items():
        change = fields["change"]
        by_change.setdefault(change, []).append(effort)
        if change in active_set or change in archived:
            tracked.append((change, effort, fields))
        else:
            errors.append(
                f"effort {effort}: change {change!r} not found in active or archived changes"
            )
    for change, efforts in sorted(by_change.items()):
        if len(efforts) > 1:
            errors.append(
                f"change {change!r} is referenced by multiple efforts: {', '.join(sorted(efforts))}"
            )

    tracked.sort(key=lambda item: (item[0], item[1]))

    frontier = [
        change
        for change in active
        if change not in broken and not dependencies.get(change)
    ]
    blocked = [
        (change, dependencies[change])
        for change in active
        if change not in broken and dependencies.get(change)
    ]

    print("tracked:")
    if tracked:
        for change, effort, fields in tracked:
            print(
                f"  {change} [effort={effort}]: stage={fields['stage']} status={fields['status']} "
                f"updated={fields['updated_at']} next={fields['next']}"
            )
            if fields.get("interruption", "none") != "none":
                print(f"    interruption: {fields['interruption']}")
    else:
        print("  (none)")
    print("frontier:")
    if frontier:
        for change in frontier:
            print(f"  {change}")
    else:
        print("  (none)")
    print("blocked:")
    if blocked:
        for change, blockers in blocked:
            print(f"  {change} <- {', '.join(blockers)}")
    else:
        print("  (none)")
    if errors:
        print("errors:")
        for error in errors:
            print(f"  {error}")

    current = [
        (change, effort, fields)
        for change, effort, fields in tracked
        if fields["stage"] != "done" and fields["status"] != "done"
    ]
    if current:
        if len(current) == 1:
            change, effort, fields = current[0]
            reference = STAGE_REFERENCE[fields["stage"]]
            print(
                f"recommendation: continue {change} [effort={effort}] via {reference} "
                f"(stage={fields['stage']}, status={fields['status']})"
            )
        else:
            names = ", ".join(
                f"{change} [effort={effort}] ({fields['stage']}/{fields['status']})"
                for change, effort, fields in current
            )
            print(f"recommendation: choose a tracked change: {names}")
    elif frontier:
        if len(frontier) == 1:
            print(f"recommendation: start {frontier[0]} (dependency frontier)")
        else:
            print(f"recommendation: start one of frontier: {', '.join(frontier)}")
    else:
        print("recommendation: none (no active tracked or frontier changes)")
    return 1 if errors else 0


def cmd_status(args: argparse.Namespace) -> None:
    raise SystemExit(print_status(project_home()))


def cmd_init(args: argparse.Namespace) -> None:
    home = project_home()
    change = valid_change(args.change)
    change_dir = home / CHANGES / change
    if not change_dir.is_dir():
        fail(f"change directory does not exist: {CHANGES / change}; create it through spec-explore/spec-propose first")
    check = git("cat-file", "-e", f"HEAD:{(CHANGES / change).as_posix()}", check=False)
    if check.returncode != 0:
        fail(
            f"change {change} is not committed in HEAD; finish and commit explore before tracking (unfinished explore is not recorded)"
        )
    for effort_id, (_, fields) in tracked_states(home).items():
        if fields.get("change") == change:
            fail(
                f"change {change} is already tracked by effort {effort_id}; use set --change {change} to update it"
            )
    parent = resolve_parent(home, args.parent) if args.parent else "none"
    status = args.status
    interruption = "none"
    if status == "interrupted":
        fail("initial status cannot be interrupted; use set to record an interruption")
    goal = args.goal.strip() if args.goal else "(none)"
    nxt = args.next.strip() if args.next else "(none)"
    today = date.today().isoformat()
    effort = generate_effort_id(home, change)
    path = state_path(home, effort)
    fields = {
        "effort": effort,
        "change": change,
        "parent": parent,
        "goal": goal,
        "stage": args.stage,
        "status": status,
        "updated_at": today,
        "next": nxt,
        "interruption": interruption,
    }
    body = (
        f"\n## Pointers\n\n- triage_record: {(STATE_ROOT / effort / 'triage-record.md').as_posix()}\n\n"
        f"## History\n\n- {today} init: stage={args.stage} status={status}\n"
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    write_state(path, fields, body)
    print(f"initialized: change={change} effort={effort} stage={args.stage} status={status}")
    print(f"state: {path}")


def cmd_set(args: argparse.Namespace) -> None:
    home = project_home()
    effort, path, fields = resolve_target(home, args.change, args.effort)
    _, body = split_state_text(path.read_text(encoding="utf-8"))

    new_stage = args.stage or fields["stage"]
    new_status = args.status or fields["status"]
    new_next = args.next if args.next is not None else fields["next"]
    new_interruption = fields.get("interruption", "none")
    notes: list[str] = []

    if args.stage and args.stage != fields["stage"]:
        old_stage = fields["stage"]
        validate_transition(old_stage, args.stage)
        if old_stage == "retro" and args.stage == "done":
            pending = pending_retro_candidates(home, effort)
            if pending:
                fail(
                    f"{len(pending)} retro candidate(s) are still pending; complete the modification or reject it before closing to done"
                )
            if not args.confirm_done:
                fail(
                    "retro -> done requires explicit user confirmation after the retrospective; rerun with --confirm-done after the user confirms"
                )
            notes.append(f"stage {old_stage} -> {args.stage} (user-confirmed)")
        else:
            if not args.confirm_transition:
                fail(
                    f"stage transition {old_stage} -> {args.stage} requires explicit user approval; "
                    "rerun with --confirm-transition after the user approves"
                )
            notes.append(f"stage {old_stage} -> {args.stage} (user-approved)")
    if args.status and args.status != fields["status"]:
        notes.append(f"status {fields['status']} -> {args.status}")

    if args.interrupt is not None:
        text = args.interrupt.strip()
        if not text:
            fail("--interrupt requires a non-empty reason")
        if args.status and args.status != "interrupted":
            fail("--interrupt requires status interrupted")
        new_status = "interrupted"
        new_interruption = text
        notes.append(f"interrupted: {text}")

    if new_status == "interrupted":
        if new_interruption == "none":
            fail("status interrupted requires --interrupt with a reason")
    else:
        new_interruption = "none"

    if args.note:
        notes.append(args.note.strip())

    pointer_updates = args.pointer or []
    if pointer_updates:
        notes.append("pointers updated")

    fields.update(
        {
            "effort": effort,
            "stage": new_stage,
            "status": new_status,
            "updated_at": date.today().isoformat(),
            "next": new_next,
            "interruption": new_interruption,
        }
    )
    if args.goal is not None:
        fields["goal"] = args.goal.strip() or "(none)"
    body = apply_pointer_updates(body, pointer_updates)
    if notes:
        line = f"- {date.today().isoformat()} " + "; ".join(notes) + "\n"
        body = append_history(body, line)
    write_state(path, fields, body)
    print(
        f"updated: {fields['change']} [effort={effort}] stage={new_stage} status={new_status} "
        f"updated={fields['updated_at']}"
    )
    if new_interruption != "none":
        print(f"interruption: {new_interruption}")


def apply_pointer_updates(body: str, updates: list[str]) -> str:
    pairs: list[tuple[str, str]] = []
    for item in updates:
        if "=" not in item:
            fail(f"--pointer expects key=value, got {item!r}")
        key, value = item.split("=", 1)
        key = key.strip()
        value = value.strip()
        if not key or not value:
            fail(f"--pointer expects non-empty key and value, got {item!r}")
        pairs.append((key, value))
    marker = "## Pointers"
    start = body.find(marker)
    if start == -1:
        body = body.rstrip() + "\n\n## Pointers\n\n(none)\n"
        start = body.find(marker)
    section_start = start + len(marker)
    next_match = re.search(r"^## ", body[section_start:], re.MULTILINE)
    end = section_start + next_match.start() if next_match else len(body)
    block = body[section_start:end]
    lines = [line for line in block.splitlines() if line.strip() and line.strip() != "(none)"]
    for key, value in pairs:
        prefix = f"- {key}: "
        replaced = False
        for index, line in enumerate(lines):
            if line.startswith(prefix):
                lines[index] = prefix + value
                replaced = True
                break
        if not replaced:
            lines.append(prefix + value)
    new_block = "\n\n" + "\n".join(lines) + "\n\n" if lines else "\n\n(none)\n\n"
    if next_match is None:
        new_block = new_block.rstrip() + "\n"
    return body[:section_start] + new_block + body[end:]


def validate_triage_summary(summary: str) -> str:
    summary = summary.strip()
    if not summary:
        fail("triage summary must be non-empty")
    if "\n" in summary or "\r" in summary or "|" in summary:
        fail("triage summary must be one line without '|'")
    if len(summary) > TRIAGE_SUMMARY_LIMIT:
        fail(f"triage summary exceeds {TRIAGE_SUMMARY_LIMIT} characters")
    return summary


TriageRecord = dict[str, object]


def validate_triage_graph(records: list[TriageRecord]) -> None:
    by_id = {str(record["id"]): record for record in records}
    for record in records:
        candidate_id = str(record["id"])
        blockers = record["blocked_by"]
        assert isinstance(blockers, list)
        if record["disposition"] != "current" and blockers:
            fail(f"{candidate_id}: only current candidates may have blocked_by")
        for blocker_id in blockers:
            if blocker_id == candidate_id:
                fail(f"{candidate_id}: cannot be blocked by itself")
            blocker = by_id.get(blocker_id)
            if blocker is None:
                fail(f"{candidate_id}: unknown blocker {blocker_id}")
            if blocker["disposition"] in ("deferred", "wontfix"):
                fail(f"{candidate_id}: blocker {blocker_id} is {blocker['disposition']}")

    visiting: set[str] = set()
    visited: set[str] = set()

    def visit(candidate_id: str) -> None:
        if candidate_id in visited:
            return
        if candidate_id in visiting:
            fail(f"triage blocked_by cycle includes {candidate_id}")
        visiting.add(candidate_id)
        blockers = by_id[candidate_id]["blocked_by"]
        assert isinstance(blockers, list)
        for blocker_id in blockers:
            visit(blocker_id)
        visiting.remove(candidate_id)
        visited.add(candidate_id)

    for record in records:
        if record["disposition"] == "current":
            visit(str(record["id"]))


def parse_triage_records(document: str) -> list[TriageRecord]:
    triage_section = section(document, "Triage")
    if triage_section is None:
        return []
    records: list[TriageRecord] = []
    seen_ids: set[str] = set()
    seen_issues: set[int] = set()
    for raw_line in triage_section.splitlines():
        line = raw_line.strip()
        if not line or line == "(none)":
            continue
        match = TRIAGE_RECORD.fullmatch(line)
        if match is None:
            fail(f"malformed Triage record {line!r}")
        disposition, candidate_id, issue_text, blocked_text, raw_summary = match.groups()
        summary = validate_triage_summary(raw_summary)
        issue = None if issue_text == "none" else int(issue_text[1:])
        blocked_by = [] if blocked_text == "none" else blocked_text.split(",")
        if candidate_id in seen_ids:
            fail(f"duplicate triage candidate {candidate_id}")
        seen_ids.add(candidate_id)
        if issue is not None:
            if issue in seen_issues:
                fail(f"duplicate triage issue #{issue}")
            seen_issues.add(issue)
        records.append(
            {
                "id": candidate_id,
                "disposition": disposition,
                "issue": issue,
                "blocked_by": blocked_by,
                "summary": summary,
            }
        )
    validate_triage_graph(records)
    return records


def render_triage_record(record: TriageRecord) -> str:
    issue = record["issue"]
    issue_text = "none" if issue is None else f"#{issue}"
    blockers = record["blocked_by"]
    assert isinstance(blockers, list)
    blocked_text = ",".join(blockers) or "none"
    return (
        f"- {record['disposition']} | {record['id']} | {issue_text} | "
        f"{blocked_text} | {record['summary']}"
    )


def replace_triage_records(document: str, records: list[TriageRecord]) -> str:
    validate_triage_graph(records)
    lines = "\n".join(render_triage_record(record) for record in records) or "(none)"
    block = f"## Triage\n\n{lines}\n"
    marker = "## Triage"
    start = document.find(marker)
    if start == -1:
        return document.rstrip() + "\n\n" + block
    section_start = start + len(marker)
    next_match = re.search(r"^## ", document[section_start:], re.MULTILINE)
    end = section_start + next_match.start() if next_match else len(document)
    return document[:start] + block + document[end:]


def apply_triage_intake(
    document: str, requirements: list[str], issues: list[int]
) -> tuple[str, list[TriageRecord]]:
    if not requirements and not issues:
        fail("triage-intake requires at least one --requirement or --issue")
    summaries = [validate_triage_summary(summary) for summary in requirements]
    if any(issue <= 0 for issue in issues):
        fail("--issue must be a positive issue number")
    records = parse_triage_records(document)
    next_id = max((int(str(record["id"])[1:]) for record in records), default=0) + 1
    accepted: list[TriageRecord] = []

    def append_candidate(issue: int | None, summary: str) -> None:
        nonlocal next_id
        for record in records:
            if issue is not None and record["issue"] == issue:
                accepted.append(record)
                return
            if issue is None and record["issue"] is None and record["summary"] == summary:
                accepted.append(record)
                return
        record: TriageRecord = {
            "id": f"c{next_id}",
            "disposition": "pending",
            "issue": issue,
            "blocked_by": [],
            "summary": summary,
        }
        next_id += 1
        records.append(record)
        accepted.append(record)

    for summary in summaries:
        append_candidate(None, summary)
    for issue in issues:
        append_candidate(issue, f"Issue #{issue}")
    return replace_triage_records(document, records), accepted


def parse_blocked_by(value: str | None) -> list[str] | None:
    if value is None:
        return None
    value = value.strip()
    if not value or value == "none":
        return []
    blockers = [item.strip() for item in value.split(",")]
    if any(not re.fullmatch(r"c[1-9][0-9]*", item) for item in blockers):
        fail("--blocked-by expects comma-separated candidate IDs or 'none'")
    if len(blockers) != len(set(blockers)):
        fail("--blocked-by contains a duplicate candidate")
    return blockers


def apply_triage_decision(
    document: str,
    candidate_id: str,
    creating: bool,
    disposition: str | None,
    issue: int | None,
    summary: str | None,
    blocked_by: list[str] | None,
) -> tuple[str, TriageRecord]:
    """Record a pending candidate's first outcome, or revise an already decided one."""
    if disposition is not None and disposition not in TRIAGE_OUTCOMES:
        fail(f"invalid triage disposition {disposition!r}")
    if issue is not None and issue <= 0:
        fail("--issue must be a positive issue number")
    records = parse_triage_records(document)
    by_id = {str(record["id"]): record for record in records}
    record = by_id.get(candidate_id)
    if record is None:
        fail(f"unknown triage candidate {candidate_id!r}; register it with triage-intake first")
    is_pending = record["disposition"] == "pending"
    if creating and not is_pending:
        fail(
            f"{candidate_id} already has outcome {record['disposition']}; "
            "use triage-update to revise it"
        )
    if not creating and is_pending:
        fail(f"{candidate_id} is still pending; use triage-record to record its first outcome")
    if creating and disposition is None:
        fail("triage-record requires --disposition")
    if not creating and disposition is None and issue is None and summary is None and blocked_by is None:
        fail("triage-update requires at least one of --disposition, --issue, --blocked-by, --summary")
    if issue is not None:
        for other in records:
            if other["id"] != candidate_id and other["issue"] == issue:
                fail(f"triage issue #{issue} is already associated with {other['id']}")
    resolved = disposition if disposition is not None else str(record["disposition"])
    if resolved != "current" and blocked_by:
        fail("blocked_by is meaningful only for current candidates")
    if resolved == "current":
        blockers = blocked_by if blocked_by is not None else record["blocked_by"]
    else:
        blockers = []
    replacement: TriageRecord = {
        "id": candidate_id,
        "disposition": resolved,
        "issue": issue if issue is not None else record["issue"],
        "blocked_by": blockers,
        "summary": validate_triage_summary(summary) if summary is not None else record["summary"],
    }
    records[records.index(record)] = replacement
    return replace_triage_records(document, records), replacement


def build_triage_export(records: list[TriageRecord], candidate_id: str | None = None) -> dict:
    """Project the ledger as provider-neutral JSON for the repository blocker-sync script."""
    by_id = {str(record["id"]): record for record in records}
    selected = records if candidate_id is None else [by_id[candidate_id]]
    candidates = []
    for record in selected:
        blockers = record["blocked_by"]
        assert isinstance(blockers, list)
        candidates.append(
            {
                "id": record["id"],
                "disposition": record["disposition"],
                "issue": record["issue"],
                "summary": record["summary"],
                "blocked_by": list(blockers),
                "blockers": [
                    {"id": blocker_id, "issue": by_id[blocker_id]["issue"]} for blocker_id in blockers
                ],
            }
        )
    return {"candidates": candidates}


def append_history(body: str, line: str) -> str:
    if "## History" not in body:
        body = body.rstrip() + "\n\n## History\n\n"
    before, after = body.split("## History", 1)
    lines = [entry.rstrip() for entry in after.splitlines() if entry.strip()]
    lines.append(line.rstrip())
    if len(lines) > HISTORY_LIMIT:
        dropped = len(lines) - HISTORY_LIMIT
        lines = lines[-HISTORY_LIMIT:]
        lines.insert(0, f"- history trimmed: {dropped} older entry(ies) omitted")
    return before + "## History\n\n" + "\n".join(lines) + "\n"


def read_triage_document(path: Path) -> str:
    if not path.exists():
        return "# Triage record\n\n## Triage\n\n(none)\n"
    return path.read_text(encoding="utf-8")


@contextmanager
def triage_lock(record_path: Path) -> Iterator[None]:
    """Serialize ledger writers so parallel loops cannot allocate duplicate IDs or lose updates."""
    record_path.parent.mkdir(parents=True, exist_ok=True)
    with record_path.with_name(".triage-record.lock").open("a+", encoding="utf-8") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def print_triage_decision(
    change: str, effort: str, record: TriageRecord, record_path: Path
) -> None:
    issue_text = "none" if record["issue"] is None else f"#{record['issue']}"
    blockers = record["blocked_by"]
    assert isinstance(blockers, list)
    blocked_text = ",".join(blockers) or "none"
    print(
        f"triage: {change} [effort={effort}] {record['id']} "
        f"{record['disposition']} issue={issue_text} blocked_by={blocked_text}"
    )
    print(f"triage record: {record_path}")


def cmd_triage_intake(args: argparse.Namespace) -> None:
    home = project_home()
    effort, _, fields = resolve_target(home, args.change, args.effort)
    if fields["stage"] != "rework":
        fail("triage-intake is available only during the rework stage")
    record_path = triage_record_path(home, effort)
    with triage_lock(record_path):
        document = read_triage_document(record_path)
        document, records = apply_triage_intake(document, args.requirement or [], args.issue or [])
        atomic_write(record_path, document)
    for record in records:
        issue_text = "none" if record["issue"] is None else f"#{record['issue']}"
        print(f"triage intake: {record['id']} issue={issue_text} summary={record['summary']}")
    print(f"triage record: {record_path}")


def write_triage_decision(args: argparse.Namespace, creating: bool) -> None:
    home = project_home()
    effort, _, fields = resolve_target(home, args.change, args.effort)
    command = "triage-record" if creating else "triage-update"
    if fields["stage"] != "rework":
        fail(f"{command} is available only during the rework stage")
    record_path = triage_record_path(home, effort)
    with triage_lock(record_path):
        document = read_triage_document(record_path)
        document, record = apply_triage_decision(
            document,
            args.candidate_id,
            creating,
            args.disposition,
            args.issue,
            args.summary,
            parse_blocked_by(args.blocked_by),
        )
        atomic_write(record_path, document)
    print_triage_decision(fields["change"], effort, record, record_path)


def cmd_triage_list(args: argparse.Namespace) -> None:
    home = project_home()
    effort, _, fields = resolve_target(home, args.change, args.effort)
    records = parse_triage_records(read_triage_document(triage_record_path(home, effort)))
    if args.disposition:
        records = [record for record in records if record["disposition"] == args.disposition]
    if not records:
        print(f"triage: {fields['change']} [none]")
        return
    for record in records:
        print(render_triage_record(record))


def cmd_triage_export(args: argparse.Namespace) -> None:
    home = project_home()
    effort, _, _ = resolve_target(home, args.change, args.effort)
    records = parse_triage_records(read_triage_document(triage_record_path(home, effort)))
    if args.candidate_id is not None and args.candidate_id not in {
        str(record["id"]) for record in records
    }:
        fail(f"unknown triage candidate {args.candidate_id!r}")
    print(json.dumps(build_triage_export(records, args.candidate_id), indent=2))


def cmd_show(args: argparse.Namespace) -> None:
    home = project_home()
    _, path, _ = resolve_target(home, args.change, args.effort)
    print(path.read_text(encoding="utf-8"), end="")


def cmd_list(args: argparse.Namespace) -> None:
    home = project_home()
    states = tracked_states(home)
    if not states:
        print("no tracked efforts")
        return
    for effort, (_, fields) in states.items():
        print(
            f"{fields['change']} [effort={effort}]: stage={fields['stage']} status={fields['status']} "
            f"updated={fields['updated_at']} next={fields['next']}"
        )


def remove_state_dir(home: Path, effort: str) -> Path:
    target = state_path(home, effort).parent.resolve()
    root = (home / STATE_ROOT).resolve()
    if root not in target.parents:
        fail(f"refusing to remove state outside {STATE_ROOT}: {target}")
    shutil.rmtree(target)
    return target


def cmd_prune(args: argparse.Namespace) -> None:
    home = project_home()
    states = tracked_states(home)
    removed: list[str] = []
    for effort, (_, fields) in sorted(states.items()):
        if fields["stage"] != "done":
            continue
        remove_state_dir(home, effort)
        removed.append(effort)
        print(f"removed: {fields['change']} [effort={effort}] (stage=done)")
    if not removed:
        print("no done states to prune")


def cmd_remove(args: argparse.Namespace) -> None:
    home = project_home()
    effort, _, fields = resolve_target(home, args.change, args.effort)
    pending = pending_lessons(home, effort)
    if not args.force:
        if fields["stage"] != "done":
            fail(
                f"{fields['change']} [effort={effort}] is stage={fields['stage']} status={fields['status']}; "
                "finish it or pass --force to discard local scheduling state"
            )
        if pending:
            fail(
                f"{fields['change']} [effort={effort}] still has {len(pending)} pending lesson(s); "
                "resolve or hand them off before removing state (or --force)"
            )
    target = remove_state_dir(home, effort)
    print(f"removed: {fields['change']} [effort={effort}] ({target})")
    if pending:
        print(f"discarded pending lessons: {len(pending)}")


def cmd_rename(args: argparse.Namespace) -> None:
    home = project_home()
    old = valid_change(args.old)
    new = valid_change(args.new)
    if old == new:
        fail("--old and --new must differ")
    effort, path, fields = resolve_target(home, change=old)
    if not (home / CHANGES / new).is_dir():
        fail(f"renamed change directory does not exist: {CHANGES / new}")
    for other_effort, (_, other_fields) in tracked_states(home).items():
        if other_effort != effort and other_fields.get("change") == new:
            fail(f"change {new} is already tracked by effort {other_effort}")
    fields["change"] = new
    _, body = split_state_text(path.read_text(encoding="utf-8"))
    body = body.replace(f"changes/{old}", f"changes/{new}")
    body = append_history(
        body,
        f"- {date.today().isoformat()} rename: change {old} -> {new} (effort {effort})\n",
    )
    write_state(path, fields, body)
    print(f"renamed: change {old} -> {new} [effort={effort}]")
    print(f"state: {path}")


def load_lessons(path: Path) -> list[dict]:
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        fail(f"cannot read {path}: {error}")
    lessons = data.get("lessons") if isinstance(data, dict) else None
    if not isinstance(lessons, list):
        fail(f"{path}: expected a JSON object with a lessons list")
    return lessons


def save_lessons(path: Path, lessons: list[dict]) -> None:
    atomic_write(path, json.dumps({"lessons": lessons}, ensure_ascii=False, indent=2) + "\n")


def pending_lessons(home: Path, effort: str | None = None) -> list[tuple[str, dict]]:
    root = home / STATE_ROOT
    result: list[tuple[str, dict]] = []
    if not root.is_dir():
        return result
    efforts = [effort] if effort else [p.name for p in sorted(root.iterdir()) if p.is_dir()]
    for name in efforts:
        for lesson in load_lessons(lessons_path(home, name)):
            if lesson.get("status") == "pending":
                result.append((name, lesson))
    return result


def cmd_lesson_add(args: argparse.Namespace) -> None:
    home = project_home()
    effort, _, fields = resolve_target(home, args.change, args.effort)
    title = args.title.strip()
    if not title:
        fail("--title must not be empty")
    occurrences: list[str] = []
    for item in args.occurrence or []:
        value = item.strip()
        if not value:
            fail("--occurrence must not be empty")
        if value not in occurrences:
            occurrences.append(value)
    if len(occurrences) < 2:
        fail("a lesson needs at least two distinct occurrence evidence pointers; a single occurrence stays a normal ticket/defect record")

    path = lessons_path(home, effort)
    lessons = load_lessons(path)
    existing = next(
        (lesson for lesson in lessons if lesson.get("status") == "pending" and lesson.get("title", "").lower() == title.lower()),
        None,
    )
    today = date.today().isoformat()
    if existing is not None:
        before = set(existing.get("occurrences", []))
        added = [item for item in occurrences if item not in before]
        if not added:
            fail(f"pending lesson {existing['id']} already has all of these occurrences")
        existing.setdefault("occurrences", []).extend(added)
        save_lessons(path, lessons)
        print(f"lesson: {fields['change']} [effort={effort}] #{existing['id']} updated ({len(existing['occurrences'])} occurrence(s))")
        return

    if len(pending_lessons(home, effort)) >= LESSON_LIMIT_EFFORT:
        fail(
            f"{fields['change']} [effort={effort}] already has {LESSON_LIMIT_EFFORT} pending lessons; "
            "triage one before adding another"
        )
    if len(pending_lessons(home)) >= LESSON_LIMIT_TOTAL:
        fail(f"global pending lessons reached {LESSON_LIMIT_TOTAL}; triage before adding another")
    next_id = max((int(lesson.get("id", 0)) for lesson in lessons), default=0) + 1
    lessons.append(
        {
            "id": next_id,
            "title": title,
            "candidate": args.candidate,
            "occurrences": occurrences,
            "status": "pending",
            "resolution": None,
            "created_at": today,
        }
    )
    save_lessons(path, lessons)
    print(f"lesson: {fields['change']} [effort={effort}] #{next_id} recorded ({len(occurrences)} occurrences, candidate={args.candidate})")


def cmd_lesson_list(args: argparse.Namespace) -> None:
    home = project_home()
    if args.change or args.effort:
        effort, _, fields = resolve_target(home, args.change, args.effort)
        entries = [(effort, fields["change"])]
    else:
        entries = [
            (effort, fields["change"])
            for effort, (_, fields) in tracked_states(home).items()
        ]
    found = False
    for effort, change in entries:
        lessons = load_lessons(lessons_path(home, effort))
        for lesson in lessons:
            if args.status and lesson.get("status") != args.status:
                continue
            found = True
            print(
                f"{change} [effort={effort}] #{lesson.get('id')} [{lesson.get('status')}] {lesson.get('title')} "
                f"candidate={lesson.get('candidate')} occurrences={len(lesson.get('occurrences', []))}"
            )
            if lesson.get("resolution"):
                print(f"  resolution: {lesson.get('resolution')}")
    if not found:
        print("no lessons")


def cmd_lesson_resolve(args: argparse.Namespace) -> None:
    home = project_home()
    effort, _, fields = resolve_target(home, args.change, args.effort)
    path = lessons_path(home, effort)
    lessons = load_lessons(path)
    lesson = next((item for item in lessons if item.get("id") == args.id), None)
    if lesson is None:
        fail(f"{fields['change']} [effort={effort}] has no lesson #{args.id}")
    # handed-off is a legal source too: the fix PR merged (-> encoded) or was
    # rejected (-> dismissed) closes out a handed-off lesson.
    if lesson.get("status") not in ("pending", "handed-off"):
        fail(f"lesson #{args.id} is already {lesson.get('status')}")
    if lesson.get("status") == "handed-off" and args.status == "handed-off":
        fail(f"lesson #{args.id} is already handed-off; resolve to encoded or dismissed")
    resolution = args.resolution.strip()
    if not resolution:
        fail("--resolution must not be empty")
    lesson["status"] = args.status
    lesson["resolution"] = resolution
    lesson["resolved_at"] = date.today().isoformat()
    save_lessons(path, lessons)
    print(f"lesson: {fields['change']} [effort={effort}] #{args.id} {args.status}: {resolution}")


RETRO_DESTINATIONS = ("repo-verifier", "project-docs", "skill-maintenance")
RETRO_STATUSES = ("pending", "completed", "rejected")


def load_retro(path: Path) -> list[dict]:
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        fail(f"cannot read {path}: {error}")
    candidates = data.get("candidates") if isinstance(data, dict) else None
    if not isinstance(candidates, list):
        fail(f"{path}: expected a JSON object with a candidates list")
    return candidates


def save_retro(path: Path, candidates: list[dict]) -> None:
    atomic_write(path, json.dumps({"candidates": candidates}, ensure_ascii=False, indent=2) + "\n")


def pending_retro_candidates(home: Path, effort: str) -> list[dict]:
    return [
        candidate
        for candidate in load_retro(retro_path(home, effort))
        if candidate.get("status") == "pending"
    ]


def require_retro_stage(effort: str, fields: dict[str, str]) -> None:
    if fields["stage"] != "retro":
        fail(
            f"{fields['change']} [effort={effort}] is stage={fields['stage']}; "
            "retro candidates are recorded only in the retro stage"
        )


def cmd_retro_add(args: argparse.Namespace) -> None:
    home = project_home()
    effort, _, fields = resolve_target(home, args.change, args.effort)
    require_retro_stage(effort, fields)
    title = args.title.strip()
    if not title:
        fail("--title must not be empty")
    path = retro_path(home, effort)
    candidates = load_retro(path)
    existing = next(
        (
            candidate
            for candidate in candidates
            if candidate.get("status") == "pending"
            and candidate.get("title", "").lower() == title.lower()
            and candidate.get("destination") == args.destination
        ),
        None,
    )
    if existing is not None:
        if args.evidence:
            existing.setdefault("evidence", [])
            if args.evidence not in existing["evidence"]:
                existing["evidence"].append(args.evidence)
        save_retro(path, candidates)
        print(f"retro: {fields['change']} [effort={effort}] #{existing['id']} updated")
        return
    next_id = max((int(candidate.get("id", 0)) for candidate in candidates), default=0) + 1
    candidate = {
        "id": next_id,
        "title": title,
        "destination": args.destination,
        "evidence": [args.evidence] if args.evidence else [],
        "status": "pending",
        "resolution": None,
        "created_at": date.today().isoformat(),
    }
    candidates.append(candidate)
    save_retro(path, candidates)
    print(f"retro: {fields['change']} [effort={effort}] #{next_id} recorded ({args.destination})")


def cmd_retro_list(args: argparse.Namespace) -> None:
    home = project_home()
    effort, _, fields = resolve_target(home, args.change, args.effort)
    found = False
    for candidate in load_retro(retro_path(home, effort)):
        if args.status and candidate.get("status") != args.status:
            continue
        found = True
        print(
            f"{fields['change']} [effort={effort}] #{candidate.get('id')} [{candidate.get('status')}] "
            f"{candidate.get('title')} destination={candidate.get('destination')}"
        )
        if candidate.get("resolution"):
            print(f"  resolution: {candidate.get('resolution')}")
    if not found:
        print("no retro candidates")


def cmd_retro_resolve(args: argparse.Namespace) -> None:
    home = project_home()
    effort, _, fields = resolve_target(home, args.change, args.effort)
    require_retro_stage(effort, fields)
    path = retro_path(home, effort)
    candidates = load_retro(path)
    candidate = next((item for item in candidates if item.get("id") == args.id), None)
    if candidate is None:
        fail(f"{fields['change']} [effort={effort}] has no retro candidate #{args.id}")
    if candidate.get("status") != "pending":
        fail(f"retro candidate #{args.id} is already {candidate.get('status')}")
    resolution = args.resolution.strip()
    if not resolution:
        fail("--resolution must not be empty")
    candidate["status"] = args.status
    candidate["resolution"] = resolution
    candidate["resolved_at"] = date.today().isoformat()
    save_retro(path, candidates)
    print(f"retro: {fields['change']} [effort={effort}] #{args.id} {args.status}: {resolution}")


def add_target_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--change", help="current change name; resolves the effort tracking it")
    parser.add_argument("--effort", help="immutable effort id; optional alternative to --change")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Track vibe-mode effort state, dependency frontier, and bounded lessons in the project home progress area.",
        epilog=(
            "State is stored under <project-home>/progress/vibe/<effort-id>/; "
            "commands resolve an effort from its current change name, and creating an effort requires explicit authorization. "
            "Use prune for done states or remove --change <change>."
        ),
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("status", help="show tracked efforts, dependency frontier, blocked changes, and recommendation")
    sub.add_parser("list", help="list tracked effort states")
    sub.add_parser("prune", help="remove state directories whose stage is done")

    remove = sub.add_parser("remove", help="remove one local state directory")
    add_target_args(remove)
    remove.add_argument("--force", action="store_true", help="discard non-done state or pending lessons")

    rename = sub.add_parser("rename", help="update a tracked change pointer after its directory is renamed")
    rename.add_argument("--old", required=True, help="current tracked change name")
    rename.add_argument("--new", required=True, help="new change directory name")

    show = sub.add_parser("show", help="print one tracked effort state")
    add_target_args(show)

    init = sub.add_parser("init", help="initialize tracking for a committed change")
    init.add_argument("--change", required=True)
    init.add_argument("--stage", required=True, choices=STAGES)
    init.add_argument("--status", default="active", choices=STATUSES)
    init.add_argument("--goal")
    init.add_argument("--next")
    init.add_argument("--parent", help="parent change name or effort id for a split successor")

    update = sub.add_parser("set", help="update stage, status, next action, interruption, or pointers")
    add_target_args(update)
    update.add_argument("--stage", choices=STAGES)
    update.add_argument("--status", choices=STATUSES)
    update.add_argument("--next")
    update.add_argument("--goal")
    update.add_argument("--interrupt", help="reason for an implement interruption; implies status interrupted")
    update.add_argument("--pointer", action="append", help="key=value pointer update; repeatable")
    update.add_argument("--note", help="history note")
    update.add_argument(
        "--confirm-transition",
        action="store_true",
        help="record explicit user approval for a stage transition",
    )
    update.add_argument(
        "--confirm-done",
        action="store_true",
        help="explicitly confirm closing a completed retrospective workflow to done",
    )

    triage_intake = sub.add_parser(
        "triage-intake", help="batch-register pending requirements and existing triage issues"
    )
    add_target_args(triage_intake)
    triage_intake.add_argument(
        "--requirement", action="append", help="one-sentence unfiled requirement; repeatable"
    )
    triage_intake.add_argument(
        "--issue", action="append", type=int, help="existing triage issue number; repeatable"
    )

    triage_record = sub.add_parser(
        "triage-record", help="record a pending candidate's first triage outcome"
    )
    add_target_args(triage_record)
    triage_record.add_argument("--id", dest="candidate_id", required=True, help="candidate ID from triage-intake")
    triage_record.add_argument("--disposition", required=True, choices=TRIAGE_OUTCOMES)
    triage_record.add_argument("--issue", type=int, help="optional issue link, added now or later")
    triage_record.add_argument("--summary", help="refined one-sentence candidate summary")
    triage_record.add_argument(
        "--blocked-by", help="comma-separated current candidate IDs, or 'none'"
    )

    triage_update = sub.add_parser(
        "triage-update", help="revise a decided candidate's issue, blockers, summary, or disposition"
    )
    add_target_args(triage_update)
    triage_update.add_argument("--id", dest="candidate_id", required=True, help="candidate ID from triage-intake")
    triage_update.add_argument("--disposition", choices=TRIAGE_OUTCOMES)
    triage_update.add_argument("--issue", type=int, help="issue link to add or replace")
    triage_update.add_argument("--summary", help="refined one-sentence candidate summary")
    triage_update.add_argument(
        "--blocked-by", help="comma-separated current candidate IDs, or 'none'"
    )

    triage_list = sub.add_parser("triage-list", help="list triage candidates in triage-record.md")
    add_target_args(triage_list)
    triage_list.add_argument("--disposition", choices=TRIAGE_STATUSES)

    triage_export = sub.add_parser(
        "triage-export", help="print the ledger as a provider-neutral JSON export"
    )
    add_target_args(triage_export)
    triage_export.add_argument("--id", dest="candidate_id", help="restrict the export to one candidate")

    lesson_add = sub.add_parser("lesson-add", help="record a qualified lesson (>=2 distinct occurrences)")
    add_target_args(lesson_add)
    lesson_add.add_argument("--title", required=True)
    lesson_add.add_argument("--candidate", required=True, choices=("guard", "rule"))
    lesson_add.add_argument("--occurrence", action="append", help="evidence pointer; repeat at least twice")

    lesson_list = sub.add_parser("lesson-list", help="list lessons")
    add_target_args(lesson_list)
    lesson_list.add_argument("--status", choices=("pending", "encoded", "dismissed", "handed-off"))

    lesson_resolve = sub.add_parser("lesson-resolve", help="resolve a pending lesson")
    add_target_args(lesson_resolve)
    lesson_resolve.add_argument("--id", type=int, required=True)
    lesson_resolve.add_argument("--status", required=True, choices=("encoded", "dismissed", "handed-off"))
    lesson_resolve.add_argument("--resolution", required=True)

    retro_add = sub.add_parser("retro-add", help="record a retro candidate during the retro stage")
    add_target_args(retro_add)
    retro_add.add_argument("--title", required=True)
    retro_add.add_argument("--destination", required=True, choices=RETRO_DESTINATIONS)
    retro_add.add_argument("--evidence")

    retro_list = sub.add_parser("retro-list", help="list retro candidates")
    add_target_args(retro_list)
    retro_list.add_argument("--status", choices=RETRO_STATUSES)

    retro_resolve = sub.add_parser("retro-resolve", help="complete or reject a retro candidate")
    add_target_args(retro_resolve)
    retro_resolve.add_argument("--id", type=int, required=True)
    retro_resolve.add_argument("--status", required=True, choices=("completed", "rejected"))
    retro_resolve.add_argument("--resolution", required=True)

    args = parser.parse_args()
    if args.command == "status":
        cmd_status(args)
    elif args.command == "list":
        cmd_list(args)
    elif args.command == "prune":
        cmd_prune(args)
    elif args.command == "remove":
        cmd_remove(args)
    elif args.command == "rename":
        cmd_rename(args)
    elif args.command == "show":
        cmd_show(args)
    elif args.command == "init":
        cmd_init(args)
    elif args.command == "set":
        cmd_set(args)
    elif args.command == "triage-intake":
        cmd_triage_intake(args)
    elif args.command == "triage-record":
        write_triage_decision(args, creating=True)
    elif args.command == "triage-update":
        write_triage_decision(args, creating=False)
    elif args.command == "triage-list":
        cmd_triage_list(args)
    elif args.command == "triage-export":
        cmd_triage_export(args)
    elif args.command == "lesson-add":
        cmd_lesson_add(args)
    elif args.command == "lesson-list":
        cmd_lesson_list(args)
    elif args.command == "lesson-resolve":
        cmd_lesson_resolve(args)
    elif args.command == "retro-add":
        cmd_retro_add(args)
    elif args.command == "retro-list":
        cmd_retro_list(args)
    elif args.command == "retro-resolve":
        cmd_retro_resolve(args)
    else:  # pragma: no cover - argparse enforces choices
        fail(f"unknown command: {args.command}")


if __name__ == "__main__":
    main()
