#!/usr/bin/env python3
"""Track recurring failure-class lessons and check the durable runbook lesson set."""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path
from typing import Any, NoReturn

sys.dont_write_bytecode = True

try:
    import yaml
except ImportError:
    raise SystemExit(
        "lesson_tracker: PyYAML is required; install it for this python3 "
        "(for example `python3 -m pip install pyyaml`)"
    )

STATE_ROOT = Path("progress/vibe")
RUNBOOK_LESSONS = Path("runbook/lessons")
LESSONS_COLLECTION = "lessons"
LESSON_LIMIT_EFFORT = 3
LESSON_LIMIT_TOTAL = 5
RUNBOOK_ACTIVE_LIMIT = 25
RUNBOOK_REVIEW_DAYS = 90
LESSON_STATUSES = ("pending", "encoded", "documented", "dismissed", "handed-off")
RESOLVE_STATUSES = ("encoded", "documented", "dismissed", "handed-off")
CANDIDATES = ("guard", "rule", "runbook")
EFFORT_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
FRONTMATTER = re.compile(r"\A---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)", re.S)
H1 = re.compile(r"^#\s+(.+?)\s*$", re.M)
HEADING = re.compile(r"^##\s+(.+?)\s*$", re.M)
CJK = re.compile("[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uac00-\ud7af]")
SHA = re.compile(r"^[0-9a-fA-F]{7,40}$")
DATE_TEXT = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")


def fail(message: str) -> NoReturn:
    print(f"lesson_tracker: error: {message}", file=sys.stderr)
    raise SystemExit(1)


def project_home() -> Path:
    cwd = Path.cwd().resolve()
    for candidate in (cwd, *cwd.parents):
        if (candidate / ".vibe" / "config.toml").is_file():
            return candidate
    fail(
        "cannot locate the project home: .vibe/config.toml not found in "
        f"{cwd} or any parent directory"
    )


def atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.tmp")
    temporary.write_text(text, encoding="utf-8")
    temporary.replace(path)


def load_yaml(block: str, label: str) -> Any:
    try:
        return yaml.load(block, Loader=yaml.BaseLoader)
    except yaml.YAMLError as error:
        fail(f"{label}: invalid frontmatter: {error}")


def parse_state(path: Path) -> dict[str, str]:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as error:
        fail(f"cannot read {path}: {error}")
    match = FRONTMATTER.match(text)
    if match is None:
        fail(f"{path}: missing frontmatter")
    data = load_yaml(match.group(1), str(path))
    if data is None:
        data = {}
    if not isinstance(data, dict):
        fail(f"{path}: frontmatter must be a mapping")
    fields: dict[str, str] = {}
    for key, value in data.items():
        if not isinstance(key, str) or not isinstance(value, str):
            fail(f"{path}: frontmatter field {key!r} must be a string")
        fields[key] = value.strip()
    fields.setdefault("effort", path.parent.name)
    for required in ("change", "stage"):
        if required not in fields:
            fail(f"{path}: missing frontmatter field {required}")
    if not EFFORT_NAME.match(fields["effort"]):
        fail(f"{path}: invalid effort id {fields['effort']!r}")
    return fields


def tracked_states(home: Path) -> dict[str, tuple[Path, dict[str, str]]]:
    root = home / STATE_ROOT
    result: dict[str, tuple[Path, dict[str, str]]] = {}
    if not root.is_dir():
        return result
    for path in sorted(root.glob("*/state.md")):
        effort = path.parent.name
        fields = parse_state(path)
        if fields.get("effort") != effort:
            fail(
                f"{path}: effort {fields.get('effort')!r} does not match directory {effort!r}"
            )
        result[effort] = (path, fields)
    return result


def resolve_target(
    home: Path, change: str | None, effort: str | None
) -> tuple[str, dict[str, str]]:
    if change and effort:
        fail("specify either --change or --effort, not both")
    if not change and not effort:
        fail("specify --change <change> or --effort <effort>")
    states = tracked_states(home)
    if effort:
        if not EFFORT_NAME.match(effort):
            fail(f"invalid effort id: {effort!r}")
        if effort not in states:
            fail(f"no tracked state for effort {effort}")
        return effort, states[effort][1]
    matches = [
        (effort_id, fields)
        for effort_id, (_, fields) in states.items()
        if fields.get("change") == change
    ]
    if not matches:
        fail(f"no tracked effort for change {change}")
    if len(matches) > 1:
        ids = ", ".join(sorted(effort_id for effort_id, _ in matches))
        fail(f"multiple tracked efforts reference change {change}: {ids}; use --effort <effort-id>")
    return matches[0]


def ledger_path(home: Path, effort: str) -> Path:
    return home / STATE_ROOT / effort / "lessons.json"


def load_lessons(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        fail(f"cannot read {path}: {error}")
    lessons = data.get("lessons") if isinstance(data, dict) else None
    if not isinstance(lessons, list) or any(not isinstance(item, dict) for item in lessons):
        fail(f"{path}: expected a JSON object with a lessons list")
    return lessons


def save_lessons(path: Path, lessons: list[dict[str, Any]]) -> None:
    atomic_write(
        path, json.dumps({"lessons": lessons}, ensure_ascii=False, indent=2) + "\n"
    )


def pending_lessons(
    home: Path, effort: str | None = None
) -> list[tuple[str, dict[str, Any]]]:
    states = tracked_states(home)
    names = [effort] if effort else sorted(states)
    result: list[tuple[str, dict[str, Any]]] = []
    for name in names:
        if name not in states:
            continue
        for lesson in load_lessons(ledger_path(home, name)):
            if lesson.get("status") == "pending":
                result.append((name, lesson))
    return result


def single_line(value: str, label: str) -> str:
    text = value.strip()
    if not text:
        fail(f"{label} must not be empty")
    if "\n" in text or "\r" in text:
        fail(f"{label} must be a single line")
    return text


def cmd_add(args: argparse.Namespace) -> None:
    home = project_home()
    effort, fields = resolve_target(home, args.change, args.effort)
    title = single_line(args.title, "--title")
    occurrences: list[str] = []
    for item in args.occurrence or []:
        pointer = single_line(item, "--occurrence")
        if pointer not in occurrences:
            occurrences.append(pointer)
    if len(occurrences) < 2:
        fail(
            "a lesson needs at least two distinct occurrence evidence pointers; "
            "a single occurrence stays a normal ticket or defect record"
        )

    path = ledger_path(home, effort)
    lessons = load_lessons(path)
    existing = next(
        (
            lesson
            for lesson in lessons
            if lesson.get("status") == "pending"
            and str(lesson.get("title", "")).lower() == title.lower()
        ),
        None,
    )
    if existing is not None:
        if existing.get("candidate") != args.candidate:
            fail(
                f"pending lesson #{existing.get('id')} exists with candidate "
                f"{existing.get('candidate')!r}; use that candidate or resolve it first"
            )
        before = set(existing.get("occurrences", []))
        added = [pointer for pointer in occurrences if pointer not in before]
        if not added:
            fail(f"pending lesson #{existing.get('id')} already has all of these occurrences")
        existing.setdefault("occurrences", []).extend(added)
        save_lessons(path, lessons)
        print(
            f"lesson: {fields.get('change')} [effort={effort}] #{existing.get('id')} updated "
            f"({len(existing.get('occurrences', []))} occurrence(s))"
        )
        return

    if len(pending_lessons(home, effort)) >= LESSON_LIMIT_EFFORT:
        fail(
            f"{fields.get('change')} [effort={effort}] already has {LESSON_LIMIT_EFFORT} "
            "pending lessons; resolve or hand off one before adding another"
        )
    if len(pending_lessons(home)) >= LESSON_LIMIT_TOTAL:
        fail(
            f"global pending lessons reached {LESSON_LIMIT_TOTAL}; "
            "resolve or hand off one before adding another"
        )
    next_id = max((int(lesson.get("id", 0)) for lesson in lessons), default=0) + 1
    lessons.append(
        {
            "id": next_id,
            "title": title,
            "candidate": args.candidate,
            "occurrences": occurrences,
            "status": "pending",
            "resolution": None,
            "created_at": date.today().isoformat(),
        }
    )
    save_lessons(path, lessons)
    print(
        f"lesson: {fields.get('change')} [effort={effort}] #{next_id} recorded "
        f"({len(occurrences)} occurrence(s), candidate={args.candidate})"
    )


def iter_lesson_targets(
    home: Path, change: str | None, effort: str | None
) -> list[tuple[str, str]]:
    if change or effort:
        effort_id, fields = resolve_target(home, change, effort)
        return [(effort_id, fields.get("change", "(unknown)"))]
    return [
        (effort_id, fields.get("change", "(unknown)"))
        for effort_id, (_, fields) in tracked_states(home).items()
    ]


def cmd_list(args: argparse.Namespace) -> None:
    home = project_home()
    found = False
    for effort, change in iter_lesson_targets(home, args.change, args.effort):
        for lesson in load_lessons(ledger_path(home, effort)):
            if args.status and lesson.get("status") != args.status:
                continue
            found = True
            print(
                f"{change} [effort={effort}] #{lesson.get('id')} [{lesson.get('status')}] "
                f"{lesson.get('title')} candidate={lesson.get('candidate')} "
                f"occurrences={len(lesson.get('occurrences', []))}"
            )
            if lesson.get("resolution"):
                print(f"  resolution: {lesson.get('resolution')}")
    if not found:
        print("no lessons")


def cmd_pending(args: argparse.Namespace) -> int:
    home = project_home()
    targets = iter_lesson_targets(home, args.change, args.effort)
    found = False
    for effort, change in targets:
        for lesson in load_lessons(ledger_path(home, effort)):
            if lesson.get("status") != "pending":
                continue
            found = True
            print(
                f"{change} [effort={effort}] #{lesson.get('id')} {lesson.get('title')} "
                f"candidate={lesson.get('candidate')} "
                f"occurrences={len(lesson.get('occurrences', []))}"
            )
    if not found:
        print("no pending lessons")
        return 0
    return 1


def parse_date_field(value: Any, label: str, issues: list[str]) -> date | None:
    if not isinstance(value, str) or not DATE_TEXT.match(value):
        issues.append(f"{label} must be a YYYY-MM-DD date")
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        issues.append(f"{label} must be a valid YYYY-MM-DD date")
        return None


def section_body(body: str, heading: str) -> str | None:
    match = re.search(rf"^##\s+{re.escape(heading)}\s*$", body, re.MULTILINE)
    if match is None:
        return None
    rest = body[match.end() :]
    next_heading = HEADING.search(rest)
    if next_heading is not None:
        rest = rest[: next_heading.start()]
    return rest


def runbook_title(text: str) -> str | None:
    match = FRONTMATTER.match(text)
    body = text[match.end() :] if match else text
    heading = H1.search(body)
    return heading.group(1).strip() if heading else None


def validate_runbook_entry(
    path: Path, home: Path, today: date
) -> tuple[list[str], str | None]:
    issues: list[str] = []
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as error:
        return [f"cannot read: {error}"], None
    if CJK.search(text):
        issues.append("runbook lessons must be written in English")
    match = FRONTMATTER.match(text)
    if match is None:
        return issues + ["missing frontmatter"], None
    try:
        data = yaml.load(match.group(1), Loader=yaml.BaseLoader)
    except yaml.YAMLError as error:
        return issues + [f"invalid frontmatter: {error}"], None
    if data is None:
        data = {}
    if not isinstance(data, dict):
        return issues + ["frontmatter must be a mapping"], None
    for required in ("areas", "verified_at", "verified_commit", "review_by", "source", "guard"):
        if required not in data:
            issues.append(f"missing frontmatter field {required}")
    areas = data.get("areas")
    if "areas" in data and (
        not isinstance(areas, list)
        or not areas
        or any(not isinstance(item, str) or not item.strip() for item in areas)
    ):
        issues.append("areas must be a non-empty list of strings")
    verified = parse_date_field(data.get("verified_at"), "verified_at", issues) if "verified_at" in data else None
    review = parse_date_field(data.get("review_by"), "review_by", issues) if "review_by" in data else None
    if verified and review:
        if review <= verified:
            issues.append("review_by must be after verified_at")
        elif (review - verified).days > RUNBOOK_REVIEW_DAYS:
            issues.append(
                f"review_by must be within {RUNBOOK_REVIEW_DAYS} days of verified_at"
            )
    if verified and verified > today:
        issues.append("verified_at cannot be in the future")
    if review and review < today:
        issues.append(f"review overdue since {review.isoformat()}")
    commit = data.get("verified_commit")
    if "verified_commit" in data and (
        not isinstance(commit, str) or not (commit == "none" or SHA.match(commit))
    ):
        issues.append("verified_commit must be a commit SHA or 'none'")
    source = data.get("source")
    if "source" in data and (
        not isinstance(source, str) or not source.strip() or "\n" in source or "\r" in source
    ):
        issues.append("source must be a non-empty single-line pointer")
    guard = data.get("guard")
    if "guard" in data:
        if not isinstance(guard, str) or not guard.strip() or "\n" in guard or "\r" in guard:
            issues.append("guard must be a path or 'none'")
        elif guard != "none":
            guard_path = Path(guard)
            if guard_path.is_absolute() or ".." in guard_path.parts:
                issues.append("guard must be a relative path inside the project home")
            elif not (home / guard_path).exists():
                issues.append(f"guard path does not exist: {guard}")
    body = text[match.end() :]
    title = runbook_title(text)
    if not title:
        issues.append("missing H1 failure class")
    for heading in ("Check", "Action"):
        content = section_body(body, heading)
        if content is None:
            issues.append(f"missing section: ## {heading}")
        elif not content.strip():
            issues.append(f"empty section: ## {heading}")
    return issues, title


def runbook_issues(home: Path, today: date) -> list[str]:
    issues: list[str] = []
    root = home / RUNBOOK_LESSONS
    files: list[Path] = []
    if root.is_dir():
        files = sorted(
            path
            for path in root.iterdir()
            if path.is_file() and path.suffix == ".md" and path.name != "README.md"
        )
    if len(files) > RUNBOOK_ACTIVE_LIMIT:
        issues.append(
            f"active runbook has {len(files)} lessons; budget is {RUNBOOK_ACTIVE_LIMIT}; "
            "retire or merge one"
        )
    titles: dict[str, str] = {}
    for path in files:
        entry_issues, title = validate_runbook_entry(path, home, today)
        for message in entry_issues:
            issues.append(f"{RUNBOOK_LESSONS / path.name}: {message}")
        if title:
            key = " ".join(title.lower().split())
            if key in titles:
                issues.append(
                    f"{RUNBOOK_LESSONS / path.name}: duplicate failure class with {titles[key]}"
                )
            else:
                titles[key] = path.name
    return issues


def cmd_runbook_check(_args: argparse.Namespace) -> int:
    home = project_home()
    issues = runbook_issues(home, date.today())
    if issues:
        for issue in issues:
            print(f"runbook issue: {issue}")
        return 1
    root = home / RUNBOOK_LESSONS
    count = 0
    if root.is_dir():
        count = len(
            [
                path
                for path in root.iterdir()
                if path.is_file() and path.suffix == ".md" and path.name != "README.md"
            ]
        )
    print(f"runbook ok: {count} active lesson(s)")
    return 0


def validate_documented_resolution(home: Path, resolution: str) -> str:
    path_text = single_line(resolution, "--resolution")
    if " " in path_text:
        fail("documented --resolution must be a single runbook lesson path")
    relative = Path(path_text)
    if relative.is_absolute() or ".." in relative.parts:
        fail("documented --resolution must be a relative path under runbook/lessons/")
    if relative.parts[:2] != ("runbook", "lessons") or relative.suffix != ".md" or relative.name == "README.md":
        fail("documented --resolution must name runbook/lessons/<slug>.md")
    target = home / relative
    if not target.is_file():
        fail(f"runbook lesson does not exist: {path_text}")
    issues, _ = validate_runbook_entry(target, home, date.today())
    if issues:
        fail(f"runbook lesson {path_text} is invalid: " + "; ".join(issues))
    return path_text


def cmd_resolve(args: argparse.Namespace) -> None:
    home = project_home()
    effort, fields = resolve_target(home, args.change, args.effort)
    if fields.get("stage") != "retro":
        fail(
            f"{fields.get('change')} [effort={effort}] is stage={fields.get('stage')}; "
            "lessons resolve only in the retro stage"
        )
    path = ledger_path(home, effort)
    lessons = load_lessons(path)
    lesson = next((item for item in lessons if item.get("id") == args.id), None)
    if lesson is None:
        fail(f"{fields.get('change')} [effort={effort}] has no lesson #{args.id}")
    current = lesson.get("status")
    if current not in ("pending", "handed-off"):
        fail(f"lesson #{args.id} is already {current}")
    if current == "handed-off" and args.status == "handed-off":
        fail(f"lesson #{args.id} is already handed-off; resolve it to encoded, documented, or dismissed")
    resolution = args.resolution.strip()
    if args.status == "documented":
        resolution = validate_documented_resolution(home, resolution)
    else:
        resolution = single_line(resolution, "--resolution")
    lesson["status"] = args.status
    lesson["resolution"] = resolution
    lesson["resolved_at"] = date.today().isoformat()
    save_lessons(path, lessons)
    print(
        f"lesson: {fields.get('change')} [effort={effort}] #{args.id} "
        f"{args.status}: {resolution}"
    )


def cmd_collection(_args: argparse.Namespace) -> None:
    print(LESSONS_COLLECTION)


def add_target_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--change", help="current change name; resolves the effort tracking it")
    parser.add_argument("--effort", help="immutable effort id; optional alternative to --change")


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Track recurring failure-class lessons in the effort ledger and check the "
            "durable runbook lesson set."
        ),
        epilog=(
            "Run inside the project home or any descendant; .vibe/config.toml is discovered "
            "upward. The lesson ledger is progress/vibe/<effort-id>/lessons.json; durable "
            "lessons live under runbook/lessons/ and are written only in the retro stage. "
            "The qmd collection name is 'lessons' over the project's runbook/lessons/ directory. "
            "Lesson resolution happens in retro; pending exits nonzero while a lesson is "
            "pending, and runbook-check reports overdue or invalid runbook lessons."
        ),
    )
    sub = parser.add_subparsers(dest="command", required=True)

    add = sub.add_parser("add", help="record a lesson (>=2 distinct occurrences)")
    add_target_args(add)
    add.add_argument("--title", required=True, help="failure class")
    add.add_argument("--candidate", required=True, choices=CANDIDATES, help="proposed durable form")
    add.add_argument(
        "--occurrence", action="append", help="evidence pointer; repeat at least twice"
    )
    add.set_defaults(handler=cmd_add)

    list_command = sub.add_parser("list", help="list lessons in one or all tracked efforts")
    add_target_args(list_command)
    list_command.add_argument("--status", choices=LESSON_STATUSES)
    list_command.set_defaults(handler=cmd_list)

    pending = sub.add_parser(
        "pending", help="list pending lessons and exit nonzero when any remain"
    )
    add_target_args(pending)
    pending.set_defaults(handler=cmd_pending)

    resolve = sub.add_parser("resolve", help="resolve a pending or handed-off lesson in retro")
    add_target_args(resolve)
    resolve.add_argument("--id", type=int, required=True, help="lesson ID from list")
    resolve.add_argument("--status", required=True, choices=RESOLVE_STATUSES)
    resolve.add_argument("--resolution", required=True, help="verifier path, runbook path, reason, or pointer")
    resolve.set_defaults(handler=cmd_resolve)

    runbook_check = sub.add_parser(
        "runbook-check", help="validate the active runbook lesson files"
    )
    runbook_check.set_defaults(handler=cmd_runbook_check)

    collection = sub.add_parser(
        "collection", help="print the lessons qmd collection name"
    )
    collection.set_defaults(handler=cmd_collection)

    args = parser.parse_args()
    return int(args.handler(args) or 0)


if __name__ == "__main__":
    raise SystemExit(main())
