"""Archive helpers for a delivered spec change.

Archive requires a formalized change and refuses unrelated staged work;
uncommitted change and spec inputs are staged by the archive commit. Validation
and clean stale target reconciliation run through the propose module before
archiving. The archive applies sparse target capabilities over the delivered
specs: changed or added requirement files are copied over, an updated spec.md
index replaces the delivered index and removes requirements omitted from its
links, and confirmed retirements are removed. Active ticket directories are
compacted into one file per ticket, a generated spec-delta.md records the
requirement-level delta status, the change moves to
changes/archive/YYYY-MM-DD-<name> without duplicating its sparse target specs,
and the scoped archive commit records the transition.
"""

from __future__ import annotations

import datetime as dt
import re
import shutil
import subprocess
import sys
from pathlib import Path

from . import propose
from .common import (
    CHANGES,
    REPO,
    SPECS,
    SLUG,
    Fail,
    change,
    design_is_draft,
    git,
    parse_frontmatter,
    proposal_source,
    readback,
    rel,
    staged,
    within,
)

ARCHIVE = CHANGES / "archive"
DATE_PREFIX = re.compile(r"^\d{4}-\d{2}-\d{2}-")
RETIRE = re.compile(r"(?ms)^##\s+Retired capabilities\s*$\n(.*?)(?=^##\s+|\Z)")
REQ_SECTION = re.compile(r"(?ms)^##\s+Requirements\s*$\n(.*?)(?=^##\s+|\Z)")
LINK_TARGET = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
TICKET_ID = re.compile(
    r"^(?:spec--implement-\d+|(?:impl|fix)--\d{2,}-[a-z0-9]+(?:-[a-z0-9]+)*)$"
)
COMMENT_FILE = re.compile(r"^comment-([a-z0-9][a-z0-9-]*)\.md$")
COMPACT_MARKER = re.compile(
    r"(?m)^<!-- ([a-z0-9][a-z0-9-]*) \| created ([^\n]+?) -->\n(?=---[ \t]*\r?\n)"
)


def archive_target(name: str, date_text: str) -> Path:
    if not SLUG.fullmatch(name) or name == "archive":
        raise Fail(f"invalid change name: {name}")
    try:
        date = dt.date.fromisoformat(date_text)
    except ValueError as exc:
        raise Fail(f"--date must be YYYY-MM-DD: {date_text}") from exc
    target_name = name if DATE_PREFIX.match(name) else f"{date.isoformat()}-{name}"
    target_path = ARCHIVE / target_name
    try:
        target_path.resolve().relative_to((REPO / ARCHIVE).resolve())
    except ValueError as exc:
        raise Fail("archive path escapes changes/archive") from exc
    return target_path


def linked_requirements(index_text: str) -> set[str]:
    match = REQ_SECTION.search(index_text)
    if not match:
        return set()
    names: set[str] = set()
    for target in LINK_TARGET.findall(match.group(1)):
        raw = target.strip().split("#", 1)[0].split("?", 1)[0]
        if raw.startswith("./"):
            raw = raw[2:]
        if raw and "/" not in raw and raw != "spec.md":
            names.add(raw)
    return names


def sync_capability(target_dir: Path, delivered_dir: Path) -> None:
    delivered_dir.mkdir(parents=True, exist_ok=True)
    for path in sorted(target_dir.iterdir()):
        if not path.is_file() or path.suffix != ".md" or path.name == "spec.md":
            continue
        (delivered_dir / path.name).write_bytes(path.read_bytes())
    target_index = target_dir / "spec.md"
    if target_index.is_file():
        index_text = target_index.read_text(encoding="utf-8")
        (delivered_dir / "spec.md").write_bytes(target_index.read_bytes())
        linked = linked_requirements(index_text)
        for path in sorted(delivered_dir.glob("*.md")):
            if path.name == "spec.md" or path.name in linked:
                continue
            path.unlink()


def requirement_title(path: Path) -> str:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return path.stem
    match = re.search(r"(?m)^#\s+Requirement:\s*(.+?)\s*$", text)
    return match.group(1).strip() if match else path.stem


def capability_delta(cdir: Path, capability: str) -> dict:
    target_dir = cdir / "specs" / capability
    delivered_dir = REPO / SPECS / capability
    target_files = (
        {path.name for path in target_dir.glob("*.md") if path.is_file() and path.name != "spec.md"}
        if target_dir.is_dir()
        else set()
    )
    delivered_files = (
        {path.name for path in delivered_dir.glob("*.md") if path.is_file() and path.name != "spec.md"}
        if delivered_dir.is_dir()
        else set()
    )
    added = sorted(target_files - delivered_files)
    modified = sorted(
        name
        for name in target_files & delivered_files
        if (target_dir / name).read_bytes() != (delivered_dir / name).read_bytes()
    )
    removed: list[str] = []
    target_index = target_dir / "spec.md"
    index_changed = False
    if target_index.is_file():
        index_text = target_index.read_text(encoding="utf-8")
        delivered_index = delivered_dir / "spec.md"
        if delivered_dir.is_dir():
            linked = linked_requirements(index_text)
            removed = sorted(delivered_files - linked)
            index_changed = (
                not delivered_index.is_file()
                or delivered_index.read_text(encoding="utf-8") != index_text
            )
        else:
            index_changed = True
    return {
        "added": [(name, requirement_title(target_dir / name)) for name in added],
        "modified": [(name, requirement_title(target_dir / name)) for name in modified],
        "removed": [(name, requirement_title(delivered_dir / name)) for name in removed],
        "index_changed": index_changed,
    }


def capability_changes(cdir: Path, capability: str) -> tuple[int, int, int]:
    delta = capability_delta(cdir, capability)
    return len(delta["added"]), len(delta["modified"]), len(delta["removed"])


def render_spec_delta(cdir: Path, targets: list[str], retirements: list[str]) -> str:
    lines = [
        "# Spec delta",
        "",
        "Target requirement snapshots are recorded in Git at the archive commit.",
        "",
    ]
    if not targets and not retirements:
        lines.append("No spec-level changes.")
        lines.append("")
    for capability in targets:
        delta = capability_delta(cdir, capability)
        lines.append(f"## {capability}")
        lines.append("")
        lines.append(f"- index: {'changed' if delta['index_changed'] else 'unchanged'}")
        for label in ("added", "modified", "removed"):
            lines.append(f"- {label}:")
            entries = delta[label]
            if entries:
                for slug, title in entries:
                    lines.append(f"  - `{slug}` — Requirement: {title}")
            else:
                lines.append("  - none")
        lines.append("")
    if retirements:
        lines.append("## Retired capabilities")
        lines.append("")
        for capability in retirements:
            lines.append(f"- `{capability}`")
        lines.append("")
    return "\n".join(lines)


def print_capability_summaries(
    summaries: list[tuple[str, tuple[int, int, int]]]
) -> None:
    for capability, (added, modified, removed) in summaries:
        print(
            f"summary: {capability}: {added} added, {modified} modified, {removed} removed"
        )


def run_reconcile(name: str, write: bool) -> tuple[int, str, str]:
    argv = ["reconcile", "--change", name]
    if write:
        argv.append("--write")
    result = propose.invoke(argv)
    out = (result.stdout or "").rstrip()
    err = (result.stderr or "").rstrip()
    if result.returncode not in (0, 1):
        raise Fail(err or out or "target reconciliation failed")
    return result.returncode, out, err


def show_reconcile(result: tuple[int, str, str]) -> int:
    code, out, err = result
    if out:
        print(out)
    if err:
        print(err, file=sys.stderr)
    return code


def comment_created(text: str, label: str) -> tuple[str, dt.datetime]:
    fields = parse_frontmatter(text, label)
    if fields is None:
        raise Fail(f"{label}: missing frontmatter")
    created_value = fields.get("created")
    if created_value is None:
        raise Fail(f"{label}: missing frontmatter field created")
    if not isinstance(created_value, str):
        raise Fail(f"{label}: created must be an ISO 8601 datetime string, got {created_value!r}")
    created = created_value
    try:
        parsed = dt.datetime.fromisoformat(created)
    except ValueError as exc:
        raise Fail(f"{label}: created is not an ISO 8601 datetime: {created!r}") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise Fail(f"{label}: created must include a timezone offset: {created!r}")
    return created, parsed


def split_compacted(text: str) -> tuple[str, list[tuple[str, str, str]]]:
    matches = list(COMPACT_MARKER.finditer(text))
    main_raw = text[: matches[0].start()] if matches else text
    chunks: list[tuple[str, str, str]] = []
    for index, match in enumerate(matches):
        slug = match.group(1)
        created = match.group(2).strip()
        start = match.end()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        chunks.append((slug, created, text[start:end]))
    return main_raw, chunks


def render_compacted_ticket(directory: Path) -> tuple[str, int]:
    ticket_id = directory.name
    main_path = directory / "main.md"
    if not main_path.is_file():
        raise Fail(f"{ticket_id}: active ticket directory is missing main.md")
    try:
        main_raw = main_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise Fail(f"{ticket_id}/main.md: cannot read file: {exc}") from exc
    except UnicodeDecodeError as exc:
        raise Fail(f"{ticket_id}/main.md: file is not valid UTF-8: {exc}") from exc
    if not main_raw.endswith("\n"):
        raise Fail(f"cannot compact ticket {ticket_id}: main.md does not end with a newline")
    comments: list[tuple[dt.datetime, str, str, str, str]] = []
    for entry in sorted(directory.iterdir(), key=lambda path: path.name):
        if entry.name == "main.md" or entry.name.startswith("."):
            continue
        if entry.is_dir():
            raise Fail(f"{ticket_id}: unexpected directory in ticket directory: {entry.name}")
        match = COMMENT_FILE.fullmatch(entry.name)
        if match is None:
            raise Fail(f"{ticket_id}: unexpected file in ticket directory: {entry.name}")
        slug = match.group(1)
        try:
            raw = entry.read_text(encoding="utf-8")
        except OSError as exc:
            raise Fail(f"{ticket_id}/{entry.name}: cannot read file: {exc}") from exc
        except UnicodeDecodeError as exc:
            raise Fail(f"{ticket_id}/{entry.name}: file is not valid UTF-8: {exc}") from exc
        if not raw.endswith("\n"):
            raise Fail(f"cannot compact ticket {ticket_id}: comment {slug} does not end with a newline")
        created, created_dt = comment_created(raw, f"{ticket_id}/{entry.name}")
        comments.append((created_dt, entry.name, slug, created, raw))
    comments.sort(key=lambda item: (item[0], item[1]))
    parts = [main_raw]
    for _created_dt, _filename, slug, created, raw in comments:
        parts.append(f"<!-- {slug} | created {created} -->\n")
        parts.append(raw)
    content = "".join(parts)
    main_part, chunks = split_compacted(content)
    if main_part != main_raw:
        raise Fail(f"{ticket_id}: compacted content does not split back to main.md byte-for-byte")
    if len(chunks) != len(comments):
        raise Fail(f"{ticket_id}: compacted content splits into the wrong number of comments")
    for (slug, created, raw), (_created_dt, _filename, expected_slug, expected_created, expected_raw) in zip(
        chunks, comments
    ):
        if slug != expected_slug or created != expected_created or raw != expected_raw:
            raise Fail(
                f"{ticket_id}: compacted content does not split back to comment {slug} byte-for-byte"
            )
    return content, len(comments)


def compact_tickets(cdir: Path) -> tuple[int, int]:
    root = cdir / "tickets"
    if not root.is_dir():
        return 0, 0
    directories = sorted(
        (
            entry
            for entry in root.iterdir()
            if entry.is_dir() and TICKET_ID.fullmatch(entry.name)
        ),
        key=lambda path: path.name,
    )
    if not directories:
        return 0, 0
    prepared: list[tuple[Path, Path, str, int]] = []
    for directory in directories:
        target = root / f"{directory.name}.md"
        if target.exists():
            raise Fail(f"both active directory and compacted file exist for ticket {directory.name}")
        content, comment_count = render_compacted_ticket(directory)
        prepared.append((directory, target, content, comment_count))
    written: list[Path] = []
    try:
        for _directory, target, content, _comment_count in prepared:
            target.write_text(content, encoding="utf-8")
            written.append(target)
        for _directory, target, content, _comment_count in prepared:
            try:
                disk = target.read_text(encoding="utf-8")
            except OSError as exc:
                raise Fail(f"{target.name}: cannot read back compacted file: {exc}") from exc
            if disk != content:
                raise Fail(f"{target.name}: compacted file readback differs from rendered content")
    except Exception:
        for path in written:
            try:
                path.unlink()
            except OSError:
                pass
        raise
    for directory, _target, _content, _comment_count in prepared:
        shutil.rmtree(directory)
    return len(prepared), sum(item[3] for item in prepared)


def archived_capabilities(archive_path: Path) -> list[str]:
    delta = archive_path / "spec-delta.md"
    if delta.is_file():
        capabilities: list[str] = []
        for line in delta.read_text(encoding="utf-8").splitlines():
            match = re.match(r"^##\s+(.+?)\s*$", line)
            if match and match.group(1).strip() != "Retired capabilities":
                capabilities.append(match.group(1).strip())
        return capabilities
    specs_root = archive_path / "specs"
    if not specs_root.is_dir():
        return []
    capabilities = []
    for path in sorted(specs_root.rglob("*")):
        if not path.is_dir() or not any(child.is_file() for child in path.iterdir()):
            continue
        capabilities.append(path.relative_to(specs_root).as_posix())
    return capabilities


def archived_retirements(archive_path: Path) -> list[str]:
    proposal = archive_path / "proposal.md"
    if not proposal.is_file():
        return []
    match = RETIRE.search(proposal.read_text(encoding="utf-8"))
    if not match:
        return []
    found: list[str] = []
    for line in match.group(1).splitlines():
        entry = re.match(r"^\s*[-*]\s+`?([a-z0-9][a-z0-9/-]*)`?\s*[—–:-]?\s*(.*)$", line)
        if entry and entry.group(1).lower() != "none":
            found.append(entry.group(1))
    return found


def plan(name: str, date_text: str) -> tuple[Path, Path, list[str], list[str], str]:
    cdir = change(name)
    if not cdir.is_dir():
        raise Fail(f"change not found: {rel(cdir)}")
    if design_is_draft(cdir / "design.md"):
        raise Fail("design.md is draft: true; formalize the change before archiving")
    source = proposal_source(cdir)

    errors, notes, target_list, ret_list, _removals = propose.collect(name)
    for note in notes:
        print("note:", note, file=sys.stderr)
    if errors:
        raise Fail("\n".join(errors))
    targets = [capability for capability, _ in target_list]
    retirements = [capability for capability, _reason in ret_list]

    target_path = archive_target(name, date_text)
    if target_path.exists():
        raise Fail(f"archive target already exists: {rel(target_path)}")

    affected = [REPO / SPECS / capability for capability in targets + retirements]
    scope = [rel(cdir)] + [rel(path) for path in affected]
    for path in staged():
        if not within(path, scope):
            raise Fail(f"unrelated staged file: {path}")
    return cdir, target_path, targets, retirements, source


def apply_and_commit(
    name: str, date_text: str, confirm_retirement: bool, message: str
) -> int:
    cdir, target_path, targets, retirements, source = plan(name, date_text)
    if retirements and not confirm_retirement:
        raise Fail(
            "confirm these retirements and rerun with --confirm-retirement: "
            + ", ".join(retirements)
        )
    summaries = [(capability, capability_changes(cdir, capability)) for capability in targets]
    preview = run_reconcile(name, False)
    if preview[0]:
        show_reconcile(preview)
        raise Fail("merge conflicts remain; resolve them in the target files and rerun archive")
    if show_reconcile(run_reconcile(name, True)):
        raise Fail("merge changed while applying; resolve the target files and rerun archive")
    healed = explore.heal_citations(cdir, write=True)
    if healed:
        print(f"healed {healed} stale exploration citation(s)")

    tickets_compacted, comments_folded = compact_tickets(cdir)
    (cdir / "spec-delta.md").write_text(
        render_spec_delta(cdir, targets, retirements), encoding="utf-8"
    )
    for capability in targets:
        sync_capability(cdir / "specs" / capability, REPO / SPECS / capability)
    for capability in retirements:
        current = REPO / SPECS / capability
        if current.exists():
            shutil.rmtree(current)

    (REPO / ARCHIVE).mkdir(parents=True, exist_ok=True)
    shutil.move(str(cdir), str(target_path))
    archived_specs = target_path / "specs"
    if archived_specs.exists():
        shutil.rmtree(archived_specs)

    affected = sorted(
        set(archived_capabilities(target_path)) | set(archived_retirements(target_path))
    )
    scope = [rel(cdir), rel(target_path)] + [
        rel(REPO / SPECS / capability) for capability in affected
    ]
    for path in staged():
        if not within(path, scope):
            raise Fail(f"unrelated staged file: {path}")
    git("add", "-A", "--", *scope)
    current = staged()
    if not current:
        raise Fail("no archive changes to commit")
    for path in current:
        if not within(path, scope):
            raise Fail(f"archive commit would carry an unrelated path: {path}")
    if subprocess.run(["git", "diff", "--cached", "--quiet"]).returncode == 0:
        raise Fail("no archive changes to commit")

    commit_message = (message or "").strip() or f"docs(spec): archive {name}"
    committed = subprocess.run(
        ["git", "commit", "-m", commit_message],
        text=True,
        capture_output=True,
    )
    if committed.returncode != 0:
        raise Fail(
            "the sync and move are complete but the commit failed; "
            "inspect git status and recover with Git: "
            + (committed.stderr.strip() or committed.stdout.strip())
        )
    for capability in targets:
        print("sync:", capability)
    for capability in retirements:
        print("retire:", capability)
    if tickets_compacted:
        print(f"tickets: {tickets_compacted} compacted, {comments_folded} comments folded")
    print_capability_summaries(summaries)
    print("source:", source)
    print("delta:", rel(target_path / "spec-delta.md"))
    print("archived:", rel(target_path))
    readback()
    return 0
