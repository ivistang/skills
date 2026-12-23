#!/usr/bin/env python3
"""Local ticket store for execution tickets under changes/<change>/tickets/.

The store keeps one directory per active ticket (main.md plus comment-<slug>.md
files) and supports a compacted layout with one <ticket-id>.md file per ticket.
Read commands accept both layouts and archived changes; write commands mutate
the active layout and serialize on a git-dir lock. Ticket files stay uncommitted
until `spec-change archive` commits them with the archive.
"""

from __future__ import annotations

import argparse
import fcntl
import heapq
import os
import re
import shutil
import subprocess
import sys
import time
import tomllib
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Iterator, NoReturn

try:
    import yaml
except ImportError:
    raise SystemExit(
        "ticket_tracker: PyYAML is required; install it for this python3 "
        "(for example `python3 -m pip install pyyaml`)"
    )

CHANGES = Path("changes")
ARCHIVE = CHANGES / "archive"
SPECS = Path("specs")
TICKETS = "tickets"

CHANGE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
TICKET_SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
COMMENT_SLUG = re.compile(r"^[a-z0-9][a-z0-9-]*$")
COMMENT_BODY_PLACEHOLDER = "<!-- Comment body: conclusions, findings, and pointers. -->\n"
COORD_ID = re.compile(r"^spec--implement-(\d+)$")
IMPL_ID = re.compile(r"^impl--(\d{2,})-([a-z0-9]+(?:-[a-z0-9]+)*)$")
FIX_ID = re.compile(r"^fix--(\d{2,})-([a-z0-9]+(?:-[a-z0-9]+)*)$")
TICKET_TYPES = {
    "implementation": ("impl", IMPL_ID),
    "fix": ("fix", FIX_ID),
}
COMMENT_FILE = re.compile(r"^comment-([a-z0-9][a-z0-9-]*)\.md$")
PLAN_KEY = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
FRONTMATTER = re.compile(r"\A---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)", re.S)
MARKER = re.compile(
    r"(?m)^<!-- ([a-z0-9][a-z0-9-]*) \| created ([^\n]+?) -->\n(?=---[ \t]*\r?\n)"
)

KINDS = (
    "coordination-record",
    "contract-decision",
    "trivial-change",
    "decomposition",
    "pre-merge-review",
    "merge-verification",
    "final-review",
)
STATUSES = ("open", "closed", "withdrawn")

MAIN_FIELDS = ("title", "status", "blocked_by", "parent", "created")
COMMENT_FIELDS = ("kind", "created")

LOCK_RETRY_SECONDS = 10.0
LOCK_RETRY_SLEEP = 0.2


class Fail(Exception):
    """A user-facing failure."""


def fail(message: str) -> NoReturn:
    raise Fail(message)


def ticket_kind(ticket_id: str) -> str | None:
    if COORD_ID.fullmatch(ticket_id):
        return "coordination"
    if IMPL_ID.fullmatch(ticket_id):
        return "implementation"
    if FIX_ID.fullmatch(ticket_id):
        return "fix"
    return None


def ticket_order_key(ticket_id: str) -> tuple[int, int, str, str]:
    match = COORD_ID.fullmatch(ticket_id)
    if match:
        return (0, int(match.group(1)), "", ticket_id)
    match = IMPL_ID.fullmatch(ticket_id)
    if match:
        return (1, int(match.group(1)), match.group(2), ticket_id)
    match = FIX_ID.fullmatch(ticket_id)
    if match:
        return (2, int(match.group(1)), match.group(2), ticket_id)
    return (3, 0, "", ticket_id)


def derive_slug(key: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", key.lower()).strip("-")


def now_iso() -> str:
    return datetime.now().astimezone().replace(microsecond=0).isoformat()


def atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        temporary.write_text(text, encoding="utf-8")
        os.replace(temporary, path)
    except Exception:
        try:
            temporary.unlink()
        except OSError:
            pass
        raise


def read_text_file(path: Path, label: str) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except OSError as error:
        fail(f"{label}: cannot read file: {error}")
    except UnicodeDecodeError as error:
        fail(f"{label}: file is not valid UTF-8: {error}")


# --- git and project home -------------------------------------------------


def run_git(
    args: list[str],
    *,
    retry_lock: bool = False,
    check: bool = True,
) -> subprocess.CompletedProcess[str]:
    deadline = time.monotonic() + LOCK_RETRY_SECONDS
    while True:
        result = subprocess.run(["git", *args], capture_output=True, text=True)
        if result.returncode == 0:
            return result
        combined = (result.stderr or "") + (result.stdout or "")
        if retry_lock and "index.lock" in combined.lower() and time.monotonic() < deadline:
            time.sleep(LOCK_RETRY_SLEEP)
            continue
        if check:
            detail = result.stderr.strip() or result.stdout.strip() or "git failed"
            fail(f"git {' '.join(args)}: {detail}")
        return result


def project_home() -> Path:
    result = run_git(["rev-parse", "--show-toplevel"], check=False)
    if result.returncode != 0:
        fail("not inside a git repository")
    root = Path(result.stdout.strip()).resolve()
    if root != Path.cwd().resolve():
        fail("run from the project home root")
    if not (root / CHANGES).is_dir() or not (root / SPECS).is_dir():
        fail("run from the project home root (changes/ and specs/ required)")
    return root


@contextmanager
def write_lock(home: Path) -> Iterator[None]:
    result = run_git(["rev-parse", "--git-dir"])
    git_dir = Path(result.stdout.strip())
    if not git_dir.is_absolute():
        git_dir = (home / git_dir).resolve()
    lock_path = git_dir / "ticket-tracker.lock"
    with lock_path.open("a+", encoding="utf-8") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)


# --- change resolution ----------------------------------------------------


def validate_change_name(name: str) -> str:
    if not CHANGE_NAME.fullmatch(name) or name == "archive":
        fail(f"invalid change name: {name!r}")
    return name


def active_change_dir(home: Path, name: str) -> Path:
    validate_change_name(name)
    path = home / CHANGES / name
    if not path.is_dir():
        fail(f"change {name!r} does not exist under changes/")
    return path


def resolve_change(home: Path, name: str, *, write: bool = False) -> Path:
    validate_change_name(name)
    active = home / CHANGES / name
    if active.is_dir():
        return active
    if write:
        fail(f"change {name!r} does not exist under changes/")
    archived = home / ARCHIVE / name
    if archived.is_dir():
        return archived
    fail(
        f"change {name!r} not found under changes/ or changes/archive/ "
        "(archived changes use <date>-<change>)"
    )


def tickets_root(change_path: Path) -> Path:
    return change_path / TICKETS


def has_compacted_tickets(root: Path) -> bool:
    if not root.is_dir():
        return False
    for entry in root.iterdir():
        if entry.is_file() and entry.name.endswith(".md"):
            if ticket_kind(entry.name[:-3]) is not None:
                return True
    return False


# --- parsing and rendering ------------------------------------------------


def validate_title(value: object, label: str) -> str:
    if not isinstance(value, str):
        fail(f"{label} must be a non-empty single-line string")
    title = value.strip()
    if not title:
        fail(f"{label} must not be empty")
    if "\n" in title or "\r" in title:
        fail(f"{label} must be a single line")
    return title


def normalize_body(text: str, label: str) -> str:
    if not text.strip():
        fail(f"{label} must not be empty")
    return text.rstrip() + "\n"


def parse_created(value: object, label: str) -> datetime:
    if not isinstance(value, str):
        fail(f"{label}: created must be an ISO 8601 datetime string, got {value!r}")
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        fail(f"{label}: created is not an ISO 8601 datetime: {value!r}")
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        fail(f"{label}: created must include a timezone offset: {value!r}")
    return parsed


class FrontmatterLoader(yaml.BaseLoader):
    """Load frontmatter scalars as strings and reject duplicate keys."""

    def construct_mapping(self, node: yaml.Node, deep: bool = False) -> dict[str, object]:
        if not isinstance(node, yaml.MappingNode):
            raise yaml.constructor.ConstructorError(
                None, None, f"expected a mapping, got {node.id}", node.start_mark
            )
        mapping: dict[str, object] = {}
        for key_node, value_node in node.value:
            key = self.construct_object(key_node, deep=deep)
            if not isinstance(key, str):
                raise yaml.constructor.ConstructorError(
                    None, None, "frontmatter keys must be strings", key_node.start_mark
                )
            if key in mapping:
                raise yaml.constructor.ConstructorError(
                    None, None, f"duplicate key {key!r}", key_node.start_mark
                )
            mapping[key] = self.construct_object(value_node, deep=deep)
        return mapping


def yaml_error_text(error: yaml.YAMLError) -> str:
    problem = getattr(error, "problem", None) or str(error).strip().splitlines()[0]
    mark = getattr(error, "problem_mark", None)
    if mark is not None:
        return f"{problem} (line {mark.line + 1}, column {mark.column + 1})"
    return problem


def yaml_scalar(value: str) -> str:
    dumped = yaml.safe_dump(value, allow_unicode=True, width=1_000_000)
    if dumped.endswith("\n...\n"):
        dumped = dumped[:-5]
    return dumped.rstrip("\n")


def split_frontmatter(text: str, label: str) -> tuple[dict[str, object], str]:
    match = FRONTMATTER.match(text)
    if match is None:
        fail(f"{label}: missing frontmatter")
    try:
        data = yaml.load(match.group(1), Loader=FrontmatterLoader)
    except yaml.YAMLError as error:
        fail(f"{label}: invalid frontmatter: {yaml_error_text(error)}")
    if data is None:
        data = {}
    if not isinstance(data, dict):
        fail(f"{label}: frontmatter must be a mapping")
    body = text[match.end() :]
    if body.startswith("\r\n"):
        body = body[2:]
    elif body.startswith("\n"):
        body = body[1:]
    return data, body


@dataclass
class TicketMeta:
    title: str
    status: str
    blocked_by: list[str]
    parent: str | None
    created: str
    created_dt: datetime
    body: str


@dataclass
class Comment:
    slug: str
    filename: str
    raw: str
    fields: dict[str, object]
    kind: str
    created: str
    created_dt: datetime
    body: str


@dataclass
class Ticket:
    id: str
    kind: str
    layout: str
    path: Path
    main_raw: str
    title: str
    status: str
    blocked_by: list[str]
    parent: str | None
    created: str
    created_dt: datetime
    body: str
    comments: list[Comment]


@dataclass
class RawComment:
    slug: str
    created_header: str | None
    raw: str
    filename: str
    path: Path


@dataclass
class RawTicket:
    id: str
    layout: str
    path: Path
    main_raw: str
    comments: list[RawComment]


def parse_main(text: str, ticket_id: str, label: str) -> TicketMeta:
    fields, body = split_frontmatter(text, label)
    unknown = [key for key in fields if key not in MAIN_FIELDS]
    if unknown:
        fail(f"{label}: unsupported frontmatter field(s): {', '.join(unknown)}")
    kind = ticket_kind(ticket_id)
    if kind is None:
        fail(f"{label}: invalid ticket id {ticket_id!r}")
    title = validate_title(fields.get("title"), f"{label}: title")
    if "status" not in fields:
        fail(f"{label}: missing frontmatter field status")
    status = fields["status"]
    if not isinstance(status, str) or status not in STATUSES:
        fail(f"{label}: status must be one of {', '.join(STATUSES)}, got {status!r}")
    if "blocked_by" not in fields:
        fail(f"{label}: missing frontmatter field blocked_by")
    raw_blockers = fields["blocked_by"]
    if not isinstance(raw_blockers, list) or any(
        not isinstance(blocker, str) or not blocker for blocker in raw_blockers
    ):
        fail(f"{label}: blocked_by must be a YAML list of ticket ids")
    blocked_by = raw_blockers
    if len(set(blocked_by)) != len(blocked_by):
        fail(f"{label}: blocked_by contains a duplicate ticket id")
    for blocker in blocked_by:
        if ticket_kind(blocker) is None:
            fail(f"{label}: blocked_by references invalid ticket id {blocker!r}")
    parent: str | None
    if kind == "coordination":
        if "parent" in fields:
            fail(f"{label}: coordination tickets omit the parent field")
        parent = None
    else:
        if "parent" not in fields:
            fail(f"{label}: missing frontmatter field parent")
        parent_value = fields["parent"]
        if not isinstance(parent_value, str) or not COORD_ID.fullmatch(parent_value):
            fail(f"{label}: parent {parent_value!r} must be a spec--implement-<N> ticket id")
        parent = parent_value
    if "created" not in fields:
        fail(f"{label}: missing frontmatter field created")
    created_value = fields["created"]
    created_dt = parse_created(created_value, label)
    assert isinstance(created_value, str)
    created = created_value
    if not body.strip():
        fail(f"{label}: ticket body is empty")
    return TicketMeta(
        title=title,
        status=status,
        blocked_by=blocked_by,
        parent=parent,
        created=created,
        created_dt=created_dt,
        body=body,
    )


def parse_comment(text: str, slug: str, filename: str, label: str) -> Comment:
    fields, body = split_frontmatter(text, label)
    unknown = [key for key in fields if key not in COMMENT_FIELDS]
    if unknown:
        fail(f"{label}: unsupported frontmatter field(s): {', '.join(unknown)}")
    kind = fields.get("kind")
    if kind is None:
        fail(f"{label}: missing frontmatter field kind")
    if not isinstance(kind, str) or kind not in KINDS:
        fail(f"{label}: invalid comment kind {kind!r}")
    if "created" not in fields:
        fail(f"{label}: missing frontmatter field created")
    created_value = fields["created"]
    created_dt = parse_created(created_value, label)
    assert isinstance(created_value, str)
    created = created_value
    if not body.strip():
        fail(f"{label}: comment body is empty")
    return Comment(
        slug=slug,
        filename=filename,
        raw=text,
        fields=fields,
        kind=kind,
        created=created,
        created_dt=created_dt,
        body=body,
    )


def parse_raw_ticket(raw: RawTicket) -> Ticket:
    main_label = f"{raw.id}/main.md" if raw.layout == "active" else f"{raw.id}.md"
    meta = parse_main(raw.main_raw, raw.id, main_label)
    comments: list[Comment] = []
    seen_slugs: set[str] = set()
    for raw_comment in raw.comments:
        label = (
            f"{raw.id}/{raw_comment.filename}"
            if raw.layout == "active"
            else f"{raw.id}.md:{raw_comment.slug}"
        )
        if raw_comment.slug in seen_slugs:
            fail(f"{label}: duplicate comment slug {raw_comment.slug!r}")
        seen_slugs.add(raw_comment.slug)
        comment = parse_comment(raw_comment.raw, raw_comment.slug, raw_comment.filename, label)
        if raw_comment.created_header is not None and raw_comment.created_header != comment.created:
            fail(
                f"{label}: compact marker created {raw_comment.created_header!r} "
                f"does not match comment created {comment.created!r}"
            )
        comments.append(comment)
    comments.sort(key=lambda comment: (comment.created_dt, comment.filename))
    kind = ticket_kind(raw.id)
    assert kind is not None
    return Ticket(
        id=raw.id,
        kind=kind,
        layout=raw.layout,
        path=raw.path,
        main_raw=raw.main_raw,
        title=meta.title,
        status=meta.status,
        blocked_by=meta.blocked_by,
        parent=meta.parent,
        created=meta.created,
        created_dt=meta.created_dt,
        body=meta.body,
        comments=comments,
    )


def render_main(
    title: str,
    status: str,
    blocked_by: list[str],
    parent: str | None,
    created: str,
    body: str,
) -> str:
    lines = [
        "---",
        f"title: {yaml_scalar(title)}",
        f"status: {status}",
    ]
    if blocked_by:
        lines.append("blocked_by:")
        lines.extend(f"  - {blocker}" for blocker in blocked_by)
    else:
        lines.append("blocked_by: []")
    if parent is not None:
        lines.append(f"parent: {parent}")
    lines.extend(["created: " + created, "---"])
    return "\n".join(lines) + "\n\n" + body


def render_comment(fields: list[tuple[str, str]], body: str) -> str:
    lines = ["---", *(f"{key}: {value}" for key, value in fields), "---"]
    return "\n".join(lines) + "\n\n" + body


def render_full(main_raw: str, comments: list[Comment]) -> str:
    if not main_raw.endswith("\n"):
        fail("cannot render full ticket: main.md does not end with a newline")
    parts = [main_raw]
    for comment in sorted(comments, key=lambda item: (item.created_dt, item.filename)):
        if not comment.raw.endswith("\n"):
            fail(f"cannot render full ticket: comment {comment.slug} does not end with a newline")
        parts.append(f"<!-- {comment.slug} | created {comment.created} -->\n")
        parts.append(comment.raw)
    return "".join(parts)


def split_compacted(text: str) -> tuple[str, list[tuple[str, str, str]]]:
    matches = list(MARKER.finditer(text))
    main_raw = text[: matches[0].start()] if matches else text
    chunks: list[tuple[str, str, str]] = []
    for index, match in enumerate(matches):
        slug = match.group(1)
        created = match.group(2).strip()
        start = match.end()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        chunks.append((slug, created, text[start:end]))
    return main_raw, chunks


# --- store discovery and loading -----------------------------------------


def discover_entries(root: Path) -> tuple[dict[str, tuple[str, Path]], list[str]]:
    entries: dict[str, tuple[str, Path]] = {}
    errors: list[str] = []
    if not root.is_dir():
        return entries, errors
    for entry in sorted(root.iterdir(), key=lambda path: path.name):
        if entry.name.startswith("."):
            continue
        if entry.is_dir():
            if ticket_kind(entry.name) is None:
                errors.append(f"unexpected directory under {root.name}/: {entry.name}")
                continue
            if entry.name in entries:
                errors.append(f"ticket {entry.name} exists in both active and compacted layouts")
                continue
            entries[entry.name] = ("active", entry)
        elif entry.is_file():
            if not entry.name.endswith(".md"):
                errors.append(f"unexpected file under {root.name}/: {entry.name}")
                continue
            ticket_id = entry.name[:-3]
            if ticket_kind(ticket_id) is None:
                errors.append(f"unexpected file under {root.name}/: {entry.name}")
                continue
            if ticket_id in entries:
                errors.append(f"ticket {ticket_id} exists in both active and compacted layouts")
                continue
            entries[ticket_id] = ("compacted", entry)
        else:
            errors.append(f"unexpected entry under {root.name}/: {entry.name}")
    return entries, errors


def read_raw_ticket(ticket_id: str, layout: str, path: Path) -> RawTicket:
    if layout == "active":
        main_path = path / "main.md"
        if not main_path.is_file():
            fail(f"{ticket_id}: active ticket directory is missing main.md")
        main_raw = read_text_file(main_path, f"{ticket_id}/main.md")
        comments: list[RawComment] = []
        for entry in sorted(path.iterdir(), key=lambda item: item.name):
            if entry.name == "main.md" or entry.name.startswith("."):
                continue
            if entry.is_dir():
                fail(f"{ticket_id}: unexpected directory in ticket directory: {entry.name}")
            match = COMMENT_FILE.fullmatch(entry.name)
            if match is None:
                fail(f"{ticket_id}: unexpected file in ticket directory: {entry.name}")
            slug = match.group(1)
            raw = read_text_file(entry, f"{ticket_id}/{entry.name}")
            comments.append(
                RawComment(slug=slug, created_header=None, raw=raw, filename=entry.name, path=entry)
            )
        return RawTicket(id=ticket_id, layout="active", path=path, main_raw=main_raw, comments=comments)
    text = read_text_file(path, path.name)
    main_raw, chunks = split_compacted(text)
    comments = [
        RawComment(
            slug=slug,
            created_header=created,
            raw=raw,
            filename=f"comment-{slug}.md",
            path=path,
        )
        for slug, created, raw in chunks
    ]
    return RawTicket(id=ticket_id, layout="compacted", path=path, main_raw=main_raw, comments=comments)


def load_change_tickets(change_path: Path) -> dict[str, Ticket]:
    root = tickets_root(change_path)
    entries, errors = discover_entries(root)
    if errors:
        fail("; ".join(errors))
    tickets: dict[str, Ticket] = {}
    for ticket_id in sorted(entries, key=ticket_order_key):
        layout, path = entries[ticket_id]
        raw = read_raw_ticket(ticket_id, layout, path)
        tickets[ticket_id] = parse_raw_ticket(raw)
    return tickets


def topological_order(tickets: dict[str, Ticket]) -> list[str]:
    indegree = {ticket_id: 0 for ticket_id in tickets}
    dependents: dict[str, list[str]] = {ticket_id: [] for ticket_id in tickets}
    for ticket_id, ticket in tickets.items():
        for blocker in ticket.blocked_by:
            if blocker in tickets and blocker != ticket_id:
                dependents[blocker].append(ticket_id)
                indegree[ticket_id] += 1
    heap: list[tuple[tuple[int, int, str, str], str]] = [
        (ticket_order_key(ticket_id), ticket_id)
        for ticket_id, degree in indegree.items()
        if degree == 0
    ]
    heapq.heapify(heap)
    order: list[str] = []
    while heap:
        _, ticket_id = heapq.heappop(heap)
        order.append(ticket_id)
        for dependent in dependents[ticket_id]:
            indegree[dependent] -= 1
            if indegree[dependent] == 0:
                heapq.heappush(heap, (ticket_order_key(dependent), dependent))
    if len(order) < len(tickets):
        remaining = sorted(set(tickets) - set(order), key=ticket_order_key)
        order.extend(remaining)
    return order


# --- plan.toml ------------------------------------------------------------


@dataclass
class PlanItem:
    key: str
    slug: str
    title: str
    body: str
    blocked_by: list[str]
    index: int


@dataclass
class Plan:
    spec_title: str
    spec_body: str
    items: list[PlanItem]
    order: list[str]


def find_cycle(items: list[PlanItem], source: str) -> NoReturn:
    by_key = {item.key: item for item in items}
    visited: set[str] = set()
    stack: list[str] = []
    on_stack: set[str] = set()

    def visit(key: str) -> list[str] | None:
        visited.add(key)
        stack.append(key)
        on_stack.add(key)
        for blocker in by_key[key].blocked_by:
            if blocker not in visited:
                cycle = visit(blocker)
                if cycle is not None:
                    return cycle
            elif blocker in on_stack:
                return stack[stack.index(blocker) :] + [blocker]
        stack.pop()
        on_stack.remove(key)
        return None

    for item in items:
        if item.key not in visited:
            cycle = visit(item.key)
            if cycle is not None:
                fail(f"{source}: blocked_by cycle: " + " -> ".join(cycle))
    fail(f"{source}: blocked_by cycle detected")


def load_plan(path: Path) -> Plan:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as error:
        fail(f"cannot read plan {path}: {error}")
    except UnicodeDecodeError as error:
        fail(f"{path}: plan is not valid UTF-8: {error}")
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as error:
        fail(f"{path}: invalid TOML: {error}")
    if not isinstance(data, dict):
        fail(f"{path}: plan must be a TOML table")
    for key in data:
        if key in ("spec", "tickets"):
            continue
        if key in ("category", "state", "labels"):
            fail(
                f"{path}: field {key!r} is not allowed; local tickets carry no category or labels, "
                "and status is managed by ticket-tracker"
            )
        fail(f"{path}: unexpected top-level field {key!r}")

    spec = data.get("spec")
    if not isinstance(spec, dict):
        fail(f"{path}: [spec] table is required")
    extra_spec = sorted(set(spec) - {"title", "body"})
    if extra_spec:
        fail(f"{path}: [spec] has unsupported field(s): {', '.join(extra_spec)}")
    spec_title = validate_title(spec.get("title"), f"{path}: [spec] title")
    spec_body_raw = spec.get("body")
    if not isinstance(spec_body_raw, str):
        fail(f"{path}: [spec] body must be a string")
    spec_body = normalize_body(spec_body_raw, f"{path}: [spec] body")

    tickets_data = data.get("tickets")
    if not isinstance(tickets_data, list) or not tickets_data:
        fail(f"{path}: [[tickets]] must be a non-empty array")

    items: list[PlanItem] = []
    keys: set[str] = set()
    slugs: set[str] = set()
    for index, entry in enumerate(tickets_data):
        label = f"{path}: tickets[{index}]"
        if not isinstance(entry, dict):
            fail(f"{label}: expected a table")
        extra = sorted(set(entry) - {"key", "slug", "title", "body", "blocked_by"})
        if extra:
            fail(f"{label}: unsupported field(s): {', '.join(extra)}")
        key = entry.get("key")
        if not isinstance(key, str) or not PLAN_KEY.fullmatch(key):
            fail(f"{label}: key must match {PLAN_KEY.pattern}")
        if key in keys:
            fail(f"{label}: duplicate key {key!r}")
        keys.add(key)
        raw_slug = entry.get("slug")
        if raw_slug is None:
            slug = derive_slug(key)
        else:
            if not isinstance(raw_slug, str):
                fail(f"{label}: slug must be a string")
            slug = raw_slug
        if not TICKET_SLUG.fullmatch(slug):
            fail(f"{label}: slug {slug!r} must match {TICKET_SLUG.pattern}")
        if slug in slugs:
            fail(f"{label}: duplicate slug {slug!r}")
        slugs.add(slug)
        title = validate_title(entry.get("title"), f"{label}: title")
        body_raw = entry.get("body")
        if not isinstance(body_raw, str):
            fail(f"{label}: body must be a string")
        body = normalize_body(body_raw, f"{label}: body")
        blockers_raw = entry.get("blocked_by", [])
        if not isinstance(blockers_raw, list):
            fail(f"{label}: blocked_by must be a list of plan keys")
        blockers: list[str] = []
        for blocker in blockers_raw:
            if not isinstance(blocker, str):
                fail(f"{label}: blocked_by entries must be strings")
            blockers.append(blocker)
        if len(set(blockers)) != len(blockers):
            fail(f"{label}: blocked_by contains a duplicate key")
        items.append(
            PlanItem(key=key, slug=slug, title=title, body=body, blocked_by=blockers, index=index)
        )

    for item in items:
        for blocker in item.blocked_by:
            if blocker == item.key:
                fail(f"{path}: ticket key {item.key!r} is blocked by itself")
            if blocker not in keys:
                fail(f"{path}: ticket key {item.key!r} blocked_by references unknown key {blocker!r}")

    by_key = {item.key: item for item in items}
    indegree = {item.key: len(item.blocked_by) for item in items}
    dependents: dict[str, list[str]] = {item.key: [] for item in items}
    for item in items:
        for blocker in item.blocked_by:
            dependents[blocker].append(item.key)
    heap: list[tuple[int, str]] = [
        (by_key[key].index, key) for key, degree in indegree.items() if degree == 0
    ]
    heapq.heapify(heap)
    order: list[str] = []
    while heap:
        _, key = heapq.heappop(heap)
        order.append(key)
        for dependent in dependents[key]:
            indegree[dependent] -= 1
            if indegree[dependent] == 0:
                heapq.heappush(heap, (by_key[dependent].index, dependent))
    if len(order) != len(items):
        find_cycle(items, str(path))
    return Plan(spec_title=spec_title, spec_body=spec_body, items=items, order=order)


# --- apply plan -----------------------------------------------------------


def create_ticket_dir(ticket_dir: Path, main_text: str) -> None:
    if ticket_dir.exists():
        fail(f"ticket directory already exists: {ticket_dir.name}")
    ticket_dir.mkdir(parents=True)
    try:
        atomic_write(ticket_dir / "main.md", main_text)
    except Exception:
        shutil.rmtree(ticket_dir, ignore_errors=True)
        raise


def verify_publish_readback(
    tickets: dict[str, Ticket],
    plan: Plan,
    coord_id: str,
    key_to_id: dict[str, str],
) -> None:
    coord = tickets.get(coord_id)
    if coord is None:
        fail(f"readback failed: coordination ticket {coord_id} is missing")
    if coord.kind != "coordination":
        fail(f"readback failed: {coord_id} is not a coordination ticket")
    if coord.status != "open":
        fail(f"readback failed: {coord_id} status is {coord.status!r}, expected 'open'")
    if coord.title != plan.spec_title:
        fail(f"readback failed: {coord_id} title differs from the plan")
    if coord.body != plan.spec_body:
        fail(f"readback failed: {coord_id} body differs from the plan")
    if coord.blocked_by:
        fail(f"readback failed: {coord_id} unexpectedly has blocked_by")
    for item in plan.items:
        ticket_id = key_to_id[item.key]
        ticket = tickets.get(ticket_id)
        if ticket is None:
            fail(f"readback failed: ticket {ticket_id} for key {item.key!r} is missing")
        if ticket.kind != "implementation":
            fail(f"readback failed: {ticket_id} is not an implementation ticket")
        if ticket.status != "open":
            fail(f"readback failed: {ticket_id} status is {ticket.status!r}, expected 'open'")
        if ticket.title != item.title:
            fail(f"readback failed: {ticket_id} title differs from the plan")
        if ticket.body != item.body:
            fail(f"readback failed: {ticket_id} body differs from the plan")
        if ticket.parent != coord_id:
            fail(f"readback failed: {ticket_id} parent is {ticket.parent!r}, expected {coord_id}")
        expected_blockers = [key_to_id[key] for key in item.blocked_by]
        if ticket.blocked_by != expected_blockers:
            fail(
                f"readback failed: {ticket_id} blocked_by is {ticket.blocked_by!r}, "
                f"expected {expected_blockers!r}"
            )


def cmd_apply_plan(args: argparse.Namespace) -> int:
    home = project_home()
    with write_lock(home):
        change = validate_change_name(args.change)
        change_path = active_change_dir(home, change)
        root = tickets_root(change_path)
        if has_compacted_tickets(root):
            fail(f"tickets for change {change} are compacted; publication is disabled")
        tickets = load_change_tickets(change_path)
        plan = load_plan(Path(args.plan))
        round_number = args.round
        if round_number < 0:
            fail("--round must be a non-negative integer")
        coord_id = f"spec--implement-{round_number}"
        existing_rounds = sorted(
            int(COORD_ID.fullmatch(ticket_id).group(1))
            for ticket_id in tickets
            if COORD_ID.fullmatch(ticket_id)
        )
        creating_coord = False
        if round_number in existing_rounds:
            existing_coord = tickets.get(coord_id)
            if existing_coord is None or existing_coord.kind != "coordination":
                fail(f"round {round_number} has an invalid coordination ticket {coord_id}")
            if existing_coord.title != plan.spec_title:
                fail(
                    f"existing coordination ticket {coord_id} title differs from the plan; "
                    "retry only with the original plan"
                )
            if existing_coord.body != plan.spec_body:
                fail(
                    f"existing coordination ticket {coord_id} body differs from the plan; "
                    "retry only with the original plan"
                )
            if existing_coord.status != "open":
                fail(
                    f"existing coordination ticket {coord_id} status is {existing_coord.status!r}; "
                    "retry only an open publication"
                )
        else:
            expected_round = existing_rounds[-1] + 1 if existing_rounds else 0
            if round_number != expected_round:
                fail(f"new round must be {expected_round}, got {round_number}")
            creating_coord = True

        existing_by_slug: dict[str, list[str]] = {}
        for ticket_id, ticket in tickets.items():
            if ticket.kind == "implementation" and ticket.parent == coord_id:
                match = IMPL_ID.fullmatch(ticket_id)
                assert match is not None
                existing_by_slug.setdefault(match.group(2), []).append(ticket_id)
        next_nn = (
            max(
                (
                    int(IMPL_ID.fullmatch(ticket_id).group(1))
                    for ticket_id in tickets
                    if IMPL_ID.fullmatch(ticket_id)
                ),
                default=0,
            )
            + 1
        )

        key_to_id: dict[str, str] = {}
        reused: dict[str, str] = {}
        for item in plan.items:
            matches = existing_by_slug.get(item.slug, [])
            if len(matches) > 1:
                fail(
                    f"ticket slug {item.slug!r} matches multiple existing tickets in "
                    f"round {round_number}: {', '.join(sorted(matches))}"
                )
            if matches:
                ticket_id = matches[0]
                existing = tickets[ticket_id]
                if existing.title != item.title:
                    fail(
                        f"existing ticket {ticket_id} title {existing.title!r} differs from "
                        f"plan title {item.title!r}"
                    )
                key_to_id[item.key] = ticket_id
                reused[item.key] = ticket_id
            else:
                ticket_id = f"impl--{next_nn:02d}-{item.slug}"
                while ticket_id in tickets or ticket_id in key_to_id.values():
                    next_nn += 1
                    ticket_id = f"impl--{next_nn:02d}-{item.slug}"
                next_nn += 1
                key_to_id[item.key] = ticket_id

        for item in plan.items:
            if item.key not in reused:
                continue
            ticket = tickets[reused[item.key]]
            expected_blockers = [key_to_id[key] for key in item.blocked_by]
            if ticket.parent != coord_id:
                fail(f"existing ticket {ticket.id} parent is not {coord_id}")
            if ticket.blocked_by != expected_blockers:
                fail(
                    f"existing ticket {ticket.id} blocked_by is {ticket.blocked_by!r}, "
                    f"expected {expected_blockers!r}"
                )
            if ticket.body != item.body:
                fail(
                    f"existing ticket {ticket.id} body differs from the plan; "
                    "retry only with the original plan"
                )
            if ticket.status != "open":
                fail(
                    f"existing ticket {ticket.id} status is {ticket.status!r}; "
                    "retry only an open publication"
                )

        created = now_iso()
        try:
            if creating_coord:
                main_text = render_main(plan.spec_title, "open", [], None, created, plan.spec_body)
                create_ticket_dir(root / coord_id, main_text)
            by_key = {item.key: item for item in plan.items}
            for key in plan.order:
                if key in reused:
                    continue
                item = by_key[key]
                ticket_id = key_to_id[key]
                blockers = [key_to_id[blocker] for blocker in item.blocked_by]
                main_text = render_main(item.title, "open", blockers, coord_id, created, item.body)
                create_ticket_dir(root / ticket_id, main_text)
        except OSError as error:
            fail(f"apply-plan failed while writing tickets; created tickets were preserved: {error}")

        readback = load_change_tickets(change_path)
        verify_publish_readback(readback, plan, coord_id, key_to_id)

        print(f"coordination: {coord_id}")
        for key in plan.order:
            print(f"key={key} -> {key_to_id[key]}")
        return 0


# --- new ticket -----------------------------------------------------------


def parse_blocked_by_cli(value: str | None, tickets: dict[str, Ticket]) -> list[str]:
    if value is None:
        return []
    raw = value.strip()
    if not raw:
        fail("--blocked-by must not be empty")
    blockers = [item.strip() for item in raw.split(",")]
    if any(not blocker for blocker in blockers):
        fail("--blocked-by contains an empty ticket id")
    if len(set(blockers)) != len(blockers):
        fail("--blocked-by contains a duplicate ticket id")
    for blocker in blockers:
        if ticket_kind(blocker) is None:
            fail(f"--blocked-by references invalid ticket id {blocker!r}")
        if blocker not in tickets:
            fail(f"--blocked-by references unknown ticket {blocker}")
    return blockers


def cmd_new(args: argparse.Namespace) -> int:
    home = project_home()
    with write_lock(home):
        change = validate_change_name(args.change)
        change_path = active_change_dir(home, change)
        root = tickets_root(change_path)
        if has_compacted_tickets(root):
            fail(f"tickets for change {change} are compacted; writing is disabled")
        tickets = load_change_tickets(change_path)
        coordination = [
            (int(COORD_ID.fullmatch(ticket_id).group(1)), ticket_id)
            for ticket_id in tickets
            if COORD_ID.fullmatch(ticket_id)
        ]
        if not coordination:
            fail("no coordination ticket exists; apply a plan first")
        parent = max(coordination)[1]
        slug = args.slug
        if not TICKET_SLUG.fullmatch(slug):
            fail(f"--slug {slug!r} must match {TICKET_SLUG.pattern}")
        title = validate_title(args.title, "--title")
        body_raw = read_text_file(Path(args.body_file), args.body_file)
        body = normalize_body(body_raw, "--body-file")
        blockers = parse_blocked_by_cli(args.blocked_by, tickets)
        prefix, pattern = TICKET_TYPES[args.ticket_type]
        next_nn = (
            max(
                (
                    int(pattern.fullmatch(ticket_id).group(1))
                    for ticket_id in tickets
                    if pattern.fullmatch(ticket_id)
                ),
                default=0,
            )
            + 1
        )
        ticket_id = f"{prefix}--{next_nn:02d}-{slug}"
        while ticket_id in tickets:
            next_nn += 1
            ticket_id = f"{prefix}--{next_nn:02d}-{slug}"
        created = now_iso()
        main_text = render_main(title, "open", blockers, parent, created, body)
        create_ticket_dir(root / ticket_id, main_text)
        readback = load_change_tickets(change_path)
        ticket = readback.get(ticket_id)
        if ticket is None:
            fail(f"readback failed: new ticket {ticket_id} is missing")
        if (
            ticket.title != title
            or ticket.status != "open"
            or ticket.body != body
            or ticket.blocked_by != blockers
            or ticket.parent != parent
        ):
            fail(f"readback failed: new ticket {ticket_id} does not match the requested content")
        print(f"ticket: {ticket_id}")
        return 0


# --- comment add ----------------------------------------------------------


def cmd_comment_add(args: argparse.Namespace) -> int:
    home = project_home()
    with write_lock(home):
        change = validate_change_name(args.change)
        change_path = active_change_dir(home, change)
        root = tickets_root(change_path)
        if has_compacted_tickets(root):
            fail(f"tickets for change {change} are compacted; writing is disabled")
        tickets = load_change_tickets(change_path)
        ticket_id = args.ticket_id
        ticket = tickets.get(ticket_id)
        if ticket is None:
            fail(f"unknown ticket {ticket_id!r}")
        if ticket.layout != "active":
            fail(f"ticket {ticket_id} is compacted; comments are added only to active tickets")
        if ticket.status == "withdrawn":
            fail(f"ticket {ticket_id} is withdrawn and cannot receive comments")
        slug = args.slug
        if not COMMENT_SLUG.fullmatch(slug):
            fail(f"--slug {slug!r} must match {COMMENT_SLUG.pattern}")
        comment_filename = f"comment-{slug}.md"
        comment_path = ticket.path / comment_filename
        if comment_path.exists() or any(comment.slug == slug for comment in ticket.comments):
            fail(f"comment {ticket_id}/{slug} already exists; comments are append-only")
        kind = args.kind
        if kind not in KINDS:
            fail(f"invalid comment kind {kind!r}; expected one of {', '.join(KINDS)}")

        body = COMMENT_BODY_PLACEHOLDER
        content = render_comment([("kind", kind), ("created", now_iso())], body)
        atomic_write(comment_path, content)
        readback_raw = read_raw_ticket(ticket_id, "active", ticket.path)
        readback_ticket = parse_raw_ticket(readback_raw)
        if not any(comment.slug == slug for comment in readback_ticket.comments):
            fail(f"readback failed: comment {ticket_id}/{slug} is missing")
        print(f"comment: {ticket_id}/{slug}")
        print(f"path: {comment_path.relative_to(home).as_posix()}")
        print(f"edit the file above to replace the placeholder body (comments are append-only: revise by adding a new slug)")
        return 0


# --- path and show --------------------------------------------------------


def cmd_path(args: argparse.Namespace) -> int:
    home = project_home()
    change_path = resolve_change(home, args.change, write=False)
    entries, errors = discover_entries(tickets_root(change_path))
    if errors:
        fail("; ".join(errors))
    entry = entries.get(args.ticket_id)
    if entry is None:
        fail(f"unknown ticket {args.ticket_id!r}")
    layout, path = entry
    target = path / "main.md" if layout == "active" else path
    print(target.relative_to(home).as_posix())
    return 0


def cmd_show(args: argparse.Namespace) -> int:
    home = project_home()
    change_path = resolve_change(home, args.change, write=False)
    tickets = load_change_tickets(change_path)
    if args.ticket_id is None:
        order = topological_order(tickets)
        for ticket_id in order:
            ticket = tickets[ticket_id]
            blockers = ", ".join(ticket.blocked_by) if ticket.blocked_by else "none"
            parent = ticket.parent if ticket.parent is not None else "-"
            print(
                f"{ticket_id} [{ticket.status}] parent={parent} blocked_by={blockers} "
                f"title={ticket.title}"
            )
        frontier = [
            ticket_id
            for ticket_id in order
            if tickets[ticket_id].kind != "coordination"
            and tickets[ticket_id].status == "open"
            and all(
                blocker in tickets
                and tickets[blocker].status in ("closed", "withdrawn")
                for blocker in tickets[ticket_id].blocked_by
            )
        ]
        print("frontier: " + (", ".join(frontier) if frontier else "(none)"))
        return 0

    ticket = tickets.get(args.ticket_id)
    if ticket is None:
        fail(f"unknown ticket {args.ticket_id!r}")
    if args.full:
        if ticket.layout == "compacted":
            sys.stdout.write(read_text_file(ticket.path, ticket.path.name))
        else:
            sys.stdout.write(render_full(ticket.main_raw, ticket.comments))
        return 0
    if args.kind is not None:
        if args.kind not in KINDS:
            fail(f"invalid comment kind {args.kind!r}; expected one of {', '.join(KINDS)}")
        selected = [comment for comment in ticket.comments if comment.kind == args.kind]
        sys.stdout.write(render_full(ticket.main_raw, selected))
        return 0

    sys.stdout.write(ticket.main_raw)
    if not ticket.main_raw.endswith("\n"):
        sys.stdout.write("\n")
    for comment in ticket.comments:
        parts = [f"comment {comment.slug}", f"kind={comment.kind}", f"created={comment.created}"]
        print(" ".join(parts))
    return 0


# --- CLI ------------------------------------------------------------------


class Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:  # type: ignore[override]
        fail(message)


def build_parser() -> Parser:
    parser = Parser(
        prog="ticket_tracker.py",
        description="Manage local execution tickets under changes/<change>/tickets/.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    apply_plan = sub.add_parser(
        "apply-plan",
        help="apply a plan.toml as a round coordination ticket and implementation tickets",
    )
    apply_plan.add_argument("--change", required=True)
    apply_plan.add_argument("--round", type=int, required=True)
    apply_plan.add_argument("--plan", required=True)
    apply_plan.set_defaults(func=cmd_apply_plan)

    new = sub.add_parser("new", help="create an implementation or fix ticket in the current round")
    new.add_argument(
        "--type",
        dest="ticket_type",
        required=True,
        choices=tuple(TICKET_TYPES),
        help="ticket type",
    )
    new.add_argument("--change", required=True)
    new.add_argument("--title", required=True)
    new.add_argument("--slug", required=True)
    new.add_argument("--body-file", required=True)
    new.add_argument("--blocked-by")
    new.set_defaults(func=cmd_new)

    comment_add = sub.add_parser("comment-add", help="create a comment file with frontmatter and a placeholder body; edit the file in place to fill the body")
    comment_add.add_argument("ticket_id")
    comment_add.add_argument("--change", required=True)
    comment_add.add_argument("--slug", required=True)
    comment_add.add_argument("--kind", required=True)
    comment_add.set_defaults(func=cmd_comment_add)

    path = sub.add_parser(
        "path", aliases=["get-path"], help="print a ticket's path in the project home"
    )
    path.add_argument("ticket_id")
    path.add_argument("--change", required=True)
    path.set_defaults(func=cmd_path)

    show = sub.add_parser("show", help="show the ticket graph or one ticket")
    show.add_argument("ticket_id", nargs="?")
    show.add_argument("--change", required=True)
    show_group = show.add_mutually_exclusive_group()
    show_group.add_argument("--full", action="store_true")
    show_group.add_argument("--kind")
    show.set_defaults(func=cmd_show)

    return parser


def main() -> int:
    parser = build_parser()
    try:
        args = parser.parse_args()
        return args.func(args)
    except Fail as error:
        print(f"ticket-tracker: {error}", file=sys.stderr)
        return 1
    except OSError as error:
        print(f"ticket-tracker: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
