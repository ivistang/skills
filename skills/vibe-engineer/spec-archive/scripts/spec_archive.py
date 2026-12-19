#!/usr/bin/env python3
"""Archive a delivered spec change in the project home.

Run from the project home root. Archive requires the selected change and the
current specs it affects to be committed and clean; unrelated unstaged work is
left alone. Validation is delegated to spec-propose, and clean stale target
files are reconciled through spec-propose's three-way merge before archiving.
The archive applies sparse target capabilities over the delivered specs:
changed or added requirement files are copied over, an updated spec.md index
replaces the delivered index and removes requirements omitted from its links,
and confirmed retirements are removed. A generated spec-delta.md records the
requirement-level delta status, the change moves to
changes/archive/YYYY-MM-DD-<name> without duplicating its sparse target specs,
and commit creates the scoped archive commit.
"""

from __future__ import annotations

import argparse
import datetime as dt
import re
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path.cwd()
CHANGES = Path("changes")
SPECS = Path("specs")
ARCHIVE = CHANGES / "archive"
SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
DATE_PREFIX = re.compile(r"^\d{4}-\d{2}-\d{2}-")
FRONTMATTER = re.compile(r"\A---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)", re.S)
DRAFT = re.compile(r"(?mi)^\s*draft\s*:\s*true\s*(?:#.*)?$")
RETIRE = re.compile(r"(?ms)^##\s+Retired capabilities\s*$\n(.*?)(?=^##\s+|\Z)")
PROPOSE = (
    Path(__file__).resolve().parent.parent.parent
    / "spec-propose"
    / "scripts"
    / "spec_propose.py"
)


class Fail(Exception):
    """A user-facing failure."""


def git(*args: str, check: bool = True) -> str:
    proc = subprocess.run(["git", *args], text=True, capture_output=True)
    if check and proc.returncode != 0:
        raise Fail(proc.stderr.strip() or proc.stdout.strip() or "git failed")
    return proc.stdout


def rel(path: Path) -> str:
    try:
        return path.resolve().relative_to(REPO.resolve()).as_posix()
    except ValueError as exc:
        raise Fail(f"path escapes the repository: {path}") from exc


def design_is_draft(design: Path) -> bool:
    try:
        text = design.read_text(encoding="utf-8")
    except OSError:
        return False
    match = FRONTMATTER.match(text)
    return bool(match and DRAFT.search(match.group(1)))


def root() -> None:
    if Path(git("rev-parse", "--show-toplevel").strip()).resolve() != REPO.resolve():
        raise Fail("run from the project home root")
    for path in (CHANGES, SPECS, ARCHIVE):
        try:
            (REPO / path).resolve().relative_to(REPO.resolve())
        except ValueError as exc:
            raise Fail(f"{path} escapes the project home") from exc


def change(name: str) -> Path:
    if not SLUG.fullmatch(name) or name == "archive":
        raise Fail(f"invalid change name: {name}")
    path = CHANGES / name
    try:
        path.resolve().relative_to((REPO / CHANGES).resolve())
    except ValueError as exc:
        raise Fail("change path escapes changes/") from exc
    return path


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


def staged() -> list[str]:
    return [path for path in git("diff", "--cached", "--name-only", "-z").split("\0") if path]


def within(path: str, roots: list[str]) -> bool:
    return any(path == root or path.startswith(root.rstrip("/") + "/") for root in roots)


def readback() -> None:
    print("HEAD:", git("rev-parse", "HEAD").strip())
    print(git("show", "--no-color", "--stat", "--oneline", "-1").rstrip())
    status = git("status", "--porcelain")
    print("status:", "clean" if not status.strip() else "\n" + status.rstrip())


REQ_SECTION = re.compile(r"(?ms)^##\s+Requirements\s*$\n(.*?)(?=^##\s+|\Z)")
LINK_TARGET = re.compile(r"\[[^\]]*\]\(([^)]+)\)")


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


def run_propose(*args: str) -> subprocess.CompletedProcess[str]:
    if not PROPOSE.is_file():
        raise Fail(f"spec-propose script not found: {PROPOSE}")
    return subprocess.run(
        [sys.executable, "-I", str(PROPOSE), *args],
        text=True,
        capture_output=True,
    )


def run_reconcile(name: str, write: bool) -> tuple[int, str, str]:
    args = ["reconcile", "--change", name]
    if write:
        args.append("--write")
    proc = run_propose(*args)
    out = (proc.stdout or "").rstrip()
    err = (proc.stderr or "").rstrip()
    if proc.returncode not in (0, 1):
        raise Fail(err or out or "target reconciliation failed")
    return proc.returncode, out, err


def show_reconcile(result: tuple[int, str, str]) -> int:
    code, out, err = result
    if out:
        print(out)
    if err:
        print(err, file=sys.stderr)
    return code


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


def plan(name: str, date_text: str) -> tuple[Path, Path, list[str], list[str]]:
    cdir = change(name)
    if not cdir.is_dir():
        raise Fail(f"change not found: {rel(cdir)}")
    if design_is_draft(cdir / "design.md"):
        raise Fail("design.md is draft: true; formalize the change before archiving")

    validated = run_propose("validate", "--change", name, "--list")
    if validated.returncode != 0:
        raise Fail((validated.stderr or validated.stdout).strip() or "change validation failed")
    targets: list[str] = []
    retirements: list[str] = []
    for line in validated.stdout.splitlines():
        if line.startswith("target "):
            targets.append(line[len("target ") :].strip())
        elif line.startswith("retire "):
            retirements.append(line[len("retire ") :].strip())

    target_path = archive_target(name, date_text)
    if target_path.exists():
        raise Fail(f"archive target already exists: {rel(target_path)}")

    affected = [REPO / SPECS / capability for capability in targets + retirements]
    scope = [rel(cdir)] + [rel(path) for path in affected]
    dirty = git("status", "--porcelain", "--", *scope).strip()
    if dirty:
        raise Fail("the selected change and affected specs must be committed:\n" + dirty)
    if not git("log", "-1", "--format=%H", "--", rel(cdir), check=False).strip():
        raise Fail("the change has no committed history")
    for path in staged():
        if not within(path, scope):
            raise Fail(f"unrelated staged file: {path}")
    return cdir, target_path, targets, retirements


def check(args: argparse.Namespace) -> int:
    cdir, target_path, targets, retirements = plan(args.change, args.date)
    print("archive:", rel(target_path))
    for capability in targets:
        print("sync:", capability)
    for capability in retirements:
        print("retire:", capability)
    print_capability_summaries(
        [(capability, capability_changes(cdir, capability)) for capability in targets]
    )
    if show_reconcile(run_reconcile(args.change, False)):
        print("error: resolve merge conflicts before archiving", file=sys.stderr)
        return 1
    print("ok: change is ready to archive")
    return 0


def apply(args: argparse.Namespace) -> int:
    cdir, target_path, targets, retirements = plan(args.change, args.date)
    if retirements and not args.confirm_retirement:
        raise Fail(
            "confirm these retirements and rerun with --confirm-retirement: "
            + ", ".join(retirements)
        )
    summaries = [(capability, capability_changes(cdir, capability)) for capability in targets]
    preview = run_reconcile(args.change, False)
    if preview[0]:
        show_reconcile(preview)
        raise Fail("merge conflicts remain; resolve them in the target files and rerun apply")
    if show_reconcile(run_reconcile(args.change, True)):
        raise Fail("merge changed while applying; resolve the target files and rerun apply")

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
    for capability in targets:
        print("sync:", capability)
    for capability in retirements:
        print("retire:", capability)
    print_capability_summaries(summaries)
    print("delta:", rel(target_path / "spec-delta.md"))
    print("archived:", rel(target_path))
    print(
        f"next: commit --change {args.change} --date {args.date}"
    )
    return 0


def commit(args: argparse.Namespace) -> int:
    name = args.change
    target_path = archive_target(name, args.date)
    active_path = CHANGES / name
    if active_path.exists():
        raise Fail(f"active change still exists; run apply first: {rel(active_path)}")
    if not target_path.is_dir():
        raise Fail(f"archived change not found: {rel(target_path)}")
    if design_is_draft(target_path / "design.md"):
        raise Fail("design.md is draft: true; formalized change required")

    affected = sorted(
        set(archived_capabilities(target_path)) | set(archived_retirements(target_path))
    )
    scope = [rel(active_path), rel(target_path)] + [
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

    message = (args.message or "").strip() or f"docs(spec): archive {name}"
    committed = subprocess.run(
        ["git", "commit", "-m", message],
        text=True,
        capture_output=True,
    )
    if committed.returncode != 0:
        raise Fail(
            "the sync and move are complete but the commit failed; "
            "inspect git status and recover with Git: "
            + (committed.stderr.strip() or committed.stdout.strip())
        )
    print("archived:", rel(target_path))
    readback()
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="spec_archive.py",
        description="Archive a delivered spec change in the project home.",
    )
    sub = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")
    chk = sub.add_parser("check", help="show the archive plan, check committed inputs, and preview merges")
    chk.add_argument("--change", required=True)
    chk.add_argument("--date", default=dt.date.today().isoformat())
    chk.set_defaults(func=check)
    app = sub.add_parser("apply", help="reconcile, sync specs, and move the change into archive")
    app.add_argument("--change", required=True)
    app.add_argument("--date", default=dt.date.today().isoformat())
    app.add_argument("--confirm-retirement", action="store_true")
    app.set_defaults(func=apply)
    com = sub.add_parser("commit", help="create one scoped docs(spec) archive commit")
    com.add_argument("--change", required=True)
    com.add_argument("--date", default=dt.date.today().isoformat())
    com.add_argument("--message", default="")
    com.set_defaults(func=commit)
    args = parser.parse_args(argv)
    try:
        root()
        return args.func(args)
    except Fail as exc:
        print(f"spec-archive: error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
