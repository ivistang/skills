"""Change lifecycle commands: status, scaffold, validate, reconcile, commit.

Stale checking reconciles each target file independently using a Git anchor:
the latest target `spec.md` commit that is a full-state spec, and the latest
commit touching each target requirement file. The delivered file at that
anchor is the base, current delivered HEAD is current, and a clean three-way
merge equal to the target is reconciled; anything else is stale or conflicted.
`reconcile --write` writes clean merges; committing a manually resolved
conflict updates the anchor to the new target commit.
"""

from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import io
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

import yaml

from . import explore
from .common import (
    COMMIT_SHA,
    FRONTMATTER,
    REPO,
    SLUG,
    SPECS,
    Fail,
    change,
    code_heads,
    design_frontmatter,
    design_is_draft,
    exploration_records,
    frontmatter_flag,
    git,
    h2,
    parse_frontmatter,
    readback,
    rel,
    repo_git,
    root,
    staged,
    within,
)

CAP = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*(?:/[a-z0-9]+(?:-[a-z0-9]+)*)*$")
RETIRE = re.compile(r"(?ms)^##\s+Retired capabilities\s*$\n(.*?)(?=^##\s+|\Z)")
SOURCE_LINE = re.compile(r"(?mi)^[ \t]*Source[ \t]*:[ \t]*(.*?)[ \t]*$")
SOURCE_VALUE = re.compile(r"^#[1-9][0-9]*$")
PROPOSAL_MD = (
    "---\nblocked_by: []\n---\n\n# Proposal\n\nSource: none\n\n## Why\n\n## What Changes\n\n"
    "## Capabilities\n\n### New Capabilities\n\n### Modified Capabilities\n\n## Impact\n\n"
    "## Blocked by\n\n## Retired capabilities\n\nNone.\n"
)
TASKS_MD = "# Tasks\n\n## 1. Task group\n\n- 1.1 Task\n"
SPEC_WORD_LIMIT = 800
CJK = re.compile(r"[\u3400-\u9fff]")
WORD = re.compile(r"[A-Za-z0-9_]+")
MD_LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
REQ_LINK = re.compile(r"^\./[a-z0-9]+(?:-[a-z0-9]+)*\.md$")
REQ_ENTRY = re.compile(r"^\s*[-*]\s+\[([^\]]+)\]\(([^)]+)\)(?:\s*:\s*(.*))?$")


@dataclass
class InvokeResult:
    """Outcome of running a propose command in-process."""

    returncode: int
    stdout: str
    stderr: str


def design_skip_specs(design: Path) -> bool:
    return frontmatter_flag(design_frontmatter(design), "skip_specs")


def word_count(text: str) -> int:
    return len(CJK.findall(text)) // 2 + len(WORD.findall(text))


def word_note(text: str, label: str) -> str | None:
    count = word_count(text)
    if count > SPEC_WORD_LIMIT:
        return (
            f"{label}: about {count} words; keep the requirement under {SPEC_WORD_LIMIT} words "
            "by splitting the requirement or moving detail"
        )
    return None


def index_messages(text: str, label: str) -> tuple[list[str], list[tuple[str, str]]]:
    errors: list[str] = []
    links: list[tuple[str, str]] = []
    first = next((line.strip() for line in text.splitlines() if line.strip()), "")
    if first != "# Specification":
        errors.append(f"{label}: first line must be '# Specification'")
    if re.search(r"(?m)^###\s+Requirement:", text):
        errors.append(f"{label}: '### Requirement:' blocks are not allowed in the capability index")
    if re.search(r"(?m)^##\s+(?:ADDED|MODIFIED|REMOVED|RENAMED)\s+Requirements\s*$", text):
        errors.append(f"{label}: operation headings are not allowed")
    sections = h2(text)
    if not sections.get("Purpose"):
        errors.append(f"{label}: missing or empty '## Purpose'")
    for name, body in sections.items():
        if name == "Requirements":
            continue
        for target in MD_LINK.findall(body):
            raw = target.split("#", 1)[0].split("?", 1)[0]
            if raw.endswith(".md"):
                errors.append(f"{label}: requirement links must live only under '## Requirements'")
                break
    requirements = sections.get("Requirements", "")
    if not requirements:
        errors.append(f"{label}: missing or empty '## Requirements'")
        return errors, links
    seen: set[str] = set()
    for line in requirements.splitlines():
        if not line.strip():
            continue
        match = REQ_ENTRY.match(line)
        if not match:
            errors.append(f"{label}: invalid requirement entry: {line.strip()}")
            continue
        name = match.group(1).strip()
        target = match.group(2).strip()
        if not name:
            errors.append(f"{label}: requirement name is empty")
        if not REQ_LINK.fullmatch(target) or target == "./spec.md":
            errors.append(f"{label}: invalid requirement link target: {target}")
            continue
        slug = target[2:]
        if slug in seen:
            errors.append(f"{label}: duplicate requirement link target: {target}")
            continue
        seen.add(slug)
        links.append((name, slug))
    if not links:
        errors.append(f"{label}: '## Requirements' needs at least one requirement link")
    return errors, links


def requirement_messages(text: str, label: str) -> list[str]:
    errors: list[str] = []
    lines = text.splitlines()
    nonempty = [line for line in lines if line.strip()]
    if not nonempty:
        return [f"{label}: requirement file is empty"]
    first = nonempty[0].strip()
    if not re.fullmatch(r"#\s+Requirement:\s+\S.*", first):
        errors.append(f"{label}: first line must be '# Requirement: <name>'")
    h1 = [line.strip() for line in lines if re.match(r"^#\s+", line)]
    if len(h1) > 1 or (h1 and h1[0] != first):
        errors.append(f"{label}: requirement file must have exactly one '# Requirement:' heading")
    if re.search(r"(?m)^###\s+Requirement:", text):
        errors.append(f"{label}: '### Requirement:' blocks are not allowed in a requirement file")
    scenarios = 0
    for line in lines:
        match = re.match(r"^##\s+(.*)$", line)
        if not match:
            continue
        heading = match.group(1).strip()
        if re.fullmatch(r"Scenario:\s+\S.*", heading):
            scenarios += 1
        else:
            errors.append(f"{label}: unexpected second-level heading: ## {heading}")
    if scenarios == 0:
        errors.append(f"{label}: needs at least one nonempty '## Scenario: <name>' heading")
    return errors


class _BlockedByDumper(yaml.SafeDumper):
    """Indent YAML sequences under their key, matching ticket frontmatter."""

    def increase_indent(self, flow: bool = False, indentless: bool = False):
        return super().increase_indent(flow, False)


def render_proposal_frontmatter(fields: dict[str, object]) -> str:
    body = yaml.dump(
        fields,
        Dumper=_BlockedByDumper,
        sort_keys=False,
        allow_unicode=True,
        width=1_000_000,
    )
    return f"---\n{body}---\n"


def blocked_by_messages(fields: dict[str, object], name: str, label: str) -> list[str]:
    if "blocked_by" not in fields:
        return [f"{label}: missing frontmatter field blocked_by (use blocked_by: [])"]
    raw = fields["blocked_by"]
    if not isinstance(raw, list):
        return [f"{label}: blocked_by must be a YAML list of change names"]
    errors: list[str] = []
    seen: set[str] = set()
    for item in raw:
        if not isinstance(item, str) or not SLUG.fullmatch(item) or item == "archive":
            errors.append(f"{label}: invalid blocked_by change name {item!r}")
            continue
        if item == name:
            errors.append(f"{label}: blocked_by cannot include the change itself")
        if item in seen:
            errors.append(f"{label}: blocked_by contains duplicate {item!r}")
        seen.add(item)
    return errors


def design_messages(text: str, label: str) -> list[str]:
    errors: list[str] = []
    try:
        fields = parse_frontmatter(text, label)
    except Fail as error:
        errors.append(str(error))
    else:
        if fields is not None:
            for key in ("draft", "skip_specs"):
                if key in fields:
                    value = fields[key]
                    if not isinstance(value, str) or value.strip().lower() not in ("true", "false"):
                        errors.append(f"{label}: frontmatter {key} must be true or false")
    sections = h2(text)
    if not sections.get("Design restatement"):
        errors.append(f"{label}: missing or empty '## Design restatement'")
    if not sections.get("Decisions"):
        errors.append(f"{label}: missing or empty '## Decisions'")
    if not sections.get("Risks / Tradeoffs"):
        errors.append(f"{label}: missing or empty '## Risks / Tradeoffs'")
    return errors


def exploration_baseline(record: Path) -> str | None:
    if not record.is_file():
        return None
    try:
        text = record.read_text(encoding="utf-8")
    except OSError:
        return None
    try:
        fields = parse_frontmatter(text, rel(record))
    except Fail:
        return None
    if not fields:
        return None
    commit = fields.get("commit")
    return commit if isinstance(commit, str) and COMMIT_SHA.fullmatch(commit) else None


def show(rev: str, path: str) -> str:
    proc = subprocess.run(["git", "show", f"{rev}:{path}"], text=True, capture_output=True)
    return proc.stdout if proc.returncode == 0 else ""


def retirements(text: str) -> list[tuple[str, str]]:
    match = RETIRE.search(text)
    if not match:
        return []
    found: list[tuple[str, str]] = []
    for line in match.group(1).splitlines():
        entry = re.match(r"^\s*[-*]\s+`?([a-z0-9][a-z0-9/-]*)`?\s*[—–:-]?\s*(.*)$", line)
        if entry and entry.group(1).lower() != "none":
            found.append((entry.group(1), entry.group(2).strip()))
    return found


def target_specs(cdir: Path) -> list[tuple[str, Path]]:
    root_dir = cdir / "specs"
    if not root_dir.is_dir():
        return []
    found: list[tuple[str, Path]] = []
    for path in sorted(root_dir.rglob("*")):
        if not path.is_dir():
            continue
        if not any(child.is_file() for child in path.iterdir()):
            continue
        try:
            relative = path.resolve().relative_to(root_dir.resolve()).as_posix()
        except ValueError as exc:
            raise Fail(f"target spec escapes {rel(root_dir)}") from exc
        found.append((relative, path))
    return found


def is_full_state(cdir: Path) -> bool:
    proposal = cdir / "proposal.md"
    design = cdir / "design.md"
    if not proposal.is_file() or not design.is_file():
        return False
    rets = retirements(proposal.read_text(encoding="utf-8"))
    return bool(target_specs(cdir) or rets or design_skip_specs(design))


def collect(
    name: str,
) -> tuple[
    list[str],
    list[str],
    list[tuple[str, Path]],
    list[tuple[str, str]],
    list[tuple[str, str]],
]:
    cdir = change(name)
    if not cdir.is_dir():
        return [f"change not found: {rel(cdir)}"], [], [], [], []
    errors: list[str] = []
    notes: list[str] = []
    removals: list[tuple[str, str]] = []
    full_state = is_full_state(cdir)
    records = exploration_records(cdir)
    errors += explore.exploration_errors(cdir, require_records=not full_state)
    if not records and full_state:
        notes.append("exploration/ absent; allowed for revising an existing full-state change")

    design = cdir / "design.md"
    draft = False
    skip_specs = False
    if not design.is_file():
        errors.append(f"{rel(design)}: missing")
    else:
        draft = design_is_draft(design)
        skip_specs = design_skip_specs(design)
        errors += design_messages(design.read_text(encoding="utf-8"), rel(design))

    proposal = cdir / "proposal.md"
    rets: list[tuple[str, str]] = []
    if not proposal.is_file():
        if draft:
            notes.append("draft design: proposal.md absent; formalization must create it")
        else:
            errors.append(f"{rel(proposal)}: missing")
    else:
        text = proposal.read_text(encoding="utf-8")
        sections = h2(text)
        content = [body for title, body in sections.items() if title.lower() != "retired capabilities"]
        if not content or not any(content):
            errors.append(f"{rel(proposal)}: needs content outside the retirement section")
        source_lines = SOURCE_LINE.findall(text)
        if len(source_lines) > 1:
            errors.append(f"{rel(proposal)}: multiple Source lines; keep one")
        elif source_lines:
            source_value = source_lines[0].strip()
            if source_value.lower() != "none" and not SOURCE_VALUE.fullmatch(source_value):
                errors.append(
                    f"{rel(proposal)}: invalid Source value '{source_value}'; "
                    "expected none or #<positive issue number>"
                )
        try:
            fields = parse_frontmatter(text, rel(proposal))
        except Fail as error:
            errors.append(str(error))
        else:
            if fields is None:
                errors.append(f"{rel(proposal)}: missing frontmatter with blocked_by")
            else:
                errors += blocked_by_messages(fields, name, rel(proposal))
        rets = retirements(text)
        seen: set[str] = set()
        for capability, reason in rets:
            if not CAP.fullmatch(capability):
                errors.append(f"invalid retirement capability: {capability}")
            if not reason:
                errors.append(f"retirement '{capability}' needs evidence")
            if capability in seen:
                errors.append(f"duplicate retirement: {capability}")
            seen.add(capability)

    tasks = cdir / "tasks.md"
    if not tasks.is_file():
        if draft:
            notes.append("draft design: tasks.md absent; formalization must create it")
        else:
            errors.append(f"{rel(tasks)}: missing")
    else:
        text = tasks.read_text(encoding="utf-8")
        if re.search(r"(?mi)^\s*(?:[-*]\s+)?\[[ xX]\]\s+", text):
            errors.append(
                f"{rel(tasks)}: checkboxes are execution state; use a numbered planning list"
            )
        if not re.search(r"(?m)^\s*(?:[-*]\s+)?(?:\d+\.\d+(?:\.\d+)*|\d+\.)\s+\S", text):
            errors.append(f"{rel(tasks)}: add at least one numbered task")

    targets = target_specs(cdir)
    specs_root = cdir / "specs"
    if skip_specs:
        if specs_root.is_dir() and any(specs_root.rglob("*")):
            errors.append(f"{rel(specs_root)}: skip_specs is true but specs directory is not empty")
    elif specs_root.is_dir():
        for entry in sorted(specs_root.iterdir()):
            if entry.is_file():
                errors.append(
                    f"{rel(entry)}: files must live inside a capability directory under specs/"
                )
    validated_requirements: set[Path] = set()
    for capability, cap_dir in targets:
        if not CAP.fullmatch(capability):
            errors.append(f"{rel(cap_dir)}: invalid capability path")
        for path in sorted(cap_dir.rglob("*")):
            if path.is_file() and not path.name.endswith(".md"):
                errors.append(
                    f"{rel(path)}: unexpected non-markdown file in capability directory"
                )
        change_index = cap_dir / "spec.md"
        delivered_dir = REPO / SPECS / capability
        delivered_index = delivered_dir / "spec.md"
        if change_index.is_file():
            index_path = change_index
        elif delivered_index.is_file():
            index_path = delivered_index
        else:
            errors.append(f"target {capability}: missing spec.md index in change and delivered capability")
            continue
        index_text = index_path.read_text(encoding="utf-8")
        index_errors, links = index_messages(index_text, rel(index_path))
        errors += index_errors
        linked = {slug for _name, slug in links}
        for _name, slug in links:
            change_file = cap_dir / slug
            delivered_file = delivered_dir / slug
            if change_file.is_file():
                requirement_path = change_file
            elif delivered_file.is_file():
                requirement_path = delivered_file
            else:
                errors.append(
                    f"target {capability}/{slug}: requirement file missing in change and delivered capability"
                )
                continue
            resolved = requirement_path.resolve()
            if resolved in validated_requirements:
                continue
            validated_requirements.add(resolved)
            requirement_text = requirement_path.read_text(encoding="utf-8")
            requirement_label = rel(requirement_path)
            errors += requirement_messages(requirement_text, requirement_label)
            note = word_note(requirement_text, requirement_label)
            if note:
                notes.append(note)
        for path in sorted(cap_dir.rglob("*.md")):
            within_path = path.relative_to(cap_dir).as_posix()
            if within_path == "spec.md":
                continue
            if "/" in within_path:
                errors.append(
                    f"target {capability}/{within_path}: requirement files must be direct siblings"
                )
                continue
            if within_path not in linked:
                errors.append(
                    f"target {capability}/{within_path}: requirement file is not linked by the effective index"
                )
        if change_index.is_file() and delivered_dir.is_dir():
            for path in sorted(delivered_dir.glob("*.md")):
                if path.name == "spec.md" or path.name in linked:
                    continue
                removals.append((capability, path.name))
                notes.append(f"remove requirement {capability}/{path.name}")
    target_caps = {capability for capability, _ in targets}
    for capability, _reason in rets:
        if capability in target_caps:
            errors.append(f"retirement '{capability}' also has a target capability")
        if not (REPO / SPECS / capability / "spec.md").is_file():
            errors.append(f"retirement '{capability}' has no current spec")
    if skip_specs and (targets or rets):
        errors.append(
            f"{rel(design)}: skip_specs is true but the change declares target capabilities or retirements"
        )
    if not targets and not rets and not skip_specs:
        if not (draft and not proposal.is_file()):
            errors.append("change declares neither a target spec nor a retired capability")
    return errors, notes, targets, rets, removals


def status(args: argparse.Namespace) -> int:
    if not args.change:
        return explore.inventory(args)
    cdir = change(args.change)
    print("HEAD:", git("rev-parse", "HEAD").strip())
    if not cdir.is_dir():
        print("change: absent")
        print(
            "note: run the change stage first; scaffold needs committed "
            "exploration/<question-slug>.md records and design.md"
        )
        return 0
    print("change:", rel(cdir))
    records = exploration_records(cdir)
    print("exploration:", ", ".join(path.name for path in records) or "none")
    for name in ("design.md", "proposal.md", "tasks.md"):
        print(f"{name}:", "present" if (cdir / name).is_file() else "missing")
    print("design draft:", "yes" if design_is_draft(cdir / "design.md") else "no")
    print("targets:", ", ".join(capability for capability, _ in target_specs(cdir)) or "none")
    dirty = git("status", "--porcelain", "--", rel(cdir)).strip()
    print("dirty change:", dirty or "none")
    heads = code_heads()
    for record in records:
        baseline = exploration_baseline(record)
        if baseline:
            print(f"exploration baseline: {rel(record)} @ {baseline}")
            if not any(head.startswith(baseline) for head in heads.values()):
                print(
                    f"note: exploration baseline differs from all code HEADs for {rel(record)}; "
                    "code facts may be stale; refresh the affected exploration evidence before planning"
                )
        else:
            print(
                f"note: {rel(record)} frontmatter commit has no SHA; "
                "refresh the affected exploration evidence before planning"
            )
    if not records:
        if is_full_state(cdir):
            print(
                "note: exploration/ absent is allowed when revising an existing full-state change; "
                "record the absence instead of fabricating exploration"
            )
        else:
            print(
                "note: a new change needs committed exploration/<question-slug>.md records "
                "and design.md from the change stage"
            )
    if dirty:
        print("note: change directory has uncommitted edits; confirm before committing them")
    return 0


def scaffold(args: argparse.Namespace) -> int:
    cdir = change(args.change)
    if (cdir / "research.md").exists():
        raise Fail(
            f"{rel(cdir / 'research.md')} is retired; use exploration/<question-slug>.md"
        )
    if (cdir / "research").exists():
        raise Fail(f"{rel(cdir / 'research')} is retired; use exploration/")
    cdir.mkdir(parents=True, exist_ok=True)
    design = cdir / "design.md"
    if design.exists():
        print("exists:", rel(design), "(unchanged)")
    else:
        design.write_text(explore.DESIGN_MD, encoding="utf-8")
        print("created:", rel(design))
    if args.exploration:
        sha = repo_git(explore.selected_repo(args.repo)["repo"], "rev-parse", "HEAD").strip()
        for slug in dict.fromkeys(args.exploration):
            if not SLUG.fullmatch(slug) or slug == "archive":
                raise Fail(f"invalid exploration slug: {slug}")
            record = cdir / "exploration" / f"{slug}.md"
            if record.exists():
                print("exists:", rel(record), "(unchanged)")
                continue
            record.parent.mkdir(parents=True, exist_ok=True)
            record.write_text(
                explore.EXPLORATION_MD.format(sha=sha, date=dt.date.today().isoformat()),
                encoding="utf-8",
            )
            print("created:", rel(record))

    proposal, tasks = cdir / "proposal.md", cdir / "tasks.md"
    records = exploration_records(cdir)
    draft = design_is_draft(design)
    skip_specs = design.is_file() and design_skip_specs(design)
    existing = is_full_state(cdir)
    ready = existing
    if not existing:
        if records and design.is_file():
            uncommitted: list[str] = []
            for path in [design, *records]:
                path_rel = rel(path)
                committed = (
                    subprocess.run(
                        ["git", "cat-file", "-e", f"HEAD:{path_rel}"],
                        capture_output=True,
                    ).returncode
                    == 0
                    and subprocess.run(
                        ["git", "diff", "--quiet", "HEAD", "--", path_rel],
                        capture_output=True,
                    ).returncode
                    == 0
                )
                if not committed:
                    uncommitted.append(path_rel)
            if uncommitted:
                if args.capability:
                    raise Fail(f"{uncommitted[0]} must be committed by the exploration commit")
            else:
                if not h2(design.read_text(encoding="utf-8")).get("Design restatement"):
                    raise Fail("the explore design has no design restatement")
                ready = True
        elif args.capability:
            raise Fail(
                "new changes need committed exploration/<question-slug>.md records "
                "and design.md; run the change stage first"
            )
    elif not records:
        print("note: exploration/ absent; revising an existing full-state change")

    if not ready:
        return 0

    if not proposal.exists():
        proposal.write_text(PROPOSAL_MD.format(name=args.change), encoding="utf-8")
        print("created:", rel(proposal))
    if not tasks.exists():
        if draft:
            print("draft design: tasks.md not created; formalization must create it")
        else:
            tasks.write_text(TASKS_MD.format(name=args.change), encoding="utf-8")
            print("created:", rel(tasks))
    if design.exists():
        text = design.read_text(encoding="utf-8")
        sections = h2(text)
        missing: list[str] = []
        if not sections.get("Design restatement"):
            missing.append("Design restatement")
        if not sections.get("Decisions"):
            missing.append("Decisions")
        if not sections.get("Risks / Tradeoffs"):
            missing.append("Risks / Tradeoffs")
        if missing:
            design.write_text(
                text.rstrip() + "\n\n" + "\n\n".join(f"## {name}\n" for name in missing) + "\n",
                encoding="utf-8",
            )
            print("updated:", rel(design), "(added sections:", ", ".join(missing) + ")")

    for capability in ([] if skip_specs else dict.fromkeys(args.capability or [])):
        if not CAP.fullmatch(capability):
            raise Fail(f"invalid capability path: {capability}")
        target_root = cdir / "specs" / capability
        target = target_root / "spec.md"
        try:
            target_root.resolve().relative_to((cdir / "specs").resolve())
        except ValueError as exc:
            raise Fail(f"target path escapes {rel(cdir / 'specs')}") from exc
        current_root = REPO / SPECS / capability
        if (current_root / "spec.md").is_file():
            print(
                f"note: {capability}: delivered capability exists; add only changed requirement files and "
                "add spec.md only when the requirement list changes"
            )
            continue
        target_root.mkdir(parents=True, exist_ok=True)
        if target.exists():
            print("exists:", rel(target), "(unchanged)")
            continue
        target.write_text("# Specification\n\n## Purpose\n\n## Requirements\n", encoding="utf-8")
        print("created:", rel(target), "(new capability skeleton)")
    if skip_specs:
        print("note: skip_specs is true; no target specs created")
    return 0


def validate(args: argparse.Namespace) -> int:
    errors, notes, targets, rets, removals = collect(args.change)
    for note in notes:
        print("note:", note, file=sys.stderr)
    for error in errors:
        print("error:", error, file=sys.stderr)
    if errors:
        return 1
    found = stale_errors(change(args.change))
    if found:
        for error in found:
            print("error:", error, file=sys.stderr)
        return 1
    print(f"ok: {args.change}: {len(targets)} target(s), {len(rets)} retirement(s)")
    if args.list:
        for capability, _ in targets:
            print("target", capability)
        for capability, _ in rets:
            print("retire", capability)
        for capability, filename in removals:
            print("remove", f"{capability}/{filename}")
    return 0


def latest_full_state(path: Path) -> str | None:
    for commit in git("log", "--format=%H", "--", rel(path), check=False).split():
        text = show(commit, rel(path))
        first = next((line.strip() for line in text.splitlines() if line.strip()), "")
        if (
            first == "# Specification"
            and "## Purpose" in text
            and "## Requirements" in text
            and not re.search(r"(?m)^###\s+Requirement:", text)
            and not re.search(r"(?m)^##\s+(?:ADDED|MODIFIED|REMOVED|RENAMED)\s+Requirements\s*$", text)
        ):
            return commit
    return None


def latest_touch(path: Path) -> str | None:
    commits = git("log", "--format=%H", "--", rel(path), check=False).split()
    return commits[0] if commits else None


@dataclass
class FileMerge:
    """One target file's reconciliation against the delivered specs."""

    label: str
    path: Path
    status: str
    base_desc: str
    merged_text: str = ""
    conflicts: int = 0
    details: str = ""
    error: str = ""


def conflict_details(merged: str) -> tuple[int, str]:
    lines = merged.splitlines()
    blocks: list[str] = []
    index = 0
    hunk = 0
    while index < len(lines):
        if not lines[index].startswith("<<<<<<<"):
            index += 1
            continue
        start = index
        index += 1
        sections: list[list[str]] = [[], [], []]
        section = 0
        while index < len(lines):
            line = lines[index]
            if line.startswith("|||||||"):
                section = 1
            elif line.startswith("======="):
                section = 2
            elif line.startswith(">>>>>>>"):
                index += 1
                break
            else:
                sections[section].append(line)
            index += 1
        hunk += 1
        rendered: list[str] = [f"  conflict {hunk} at merged line {start + 1}:"]
        for name, body in zip(("current", "base", "target"), sections):
            if body:
                rendered.append(f"    {name}:")
                rendered.extend(f"      {line}" for line in body)
            else:
                rendered.append(f"    {name}: (empty)")
        blocks.append("\n".join(rendered))
    return hunk, "\n".join(blocks)


def run_merge_file(base: str, current: str, target: str) -> tuple[int, str, str]:
    with tempfile.TemporaryDirectory() as temporary:
        base_file, current_file, target_tmp = (
            Path(temporary) / name for name in ("base", "current", "target")
        )
        base_file.write_text(base, encoding="utf-8")
        current_file.write_text(current, encoding="utf-8")
        target_tmp.write_text(target, encoding="utf-8")
        merged = subprocess.run(
            [
                "git",
                "merge-file",
                "-p",
                "--diff3",
                "-L",
                "current",
                "-L",
                "base",
                "-L",
                "target",
                str(current_file),
                str(base_file),
                str(target_tmp),
            ],
            text=True,
            capture_output=True,
        )
    return merged.returncode, merged.stdout, merged.stderr


SCENARIO_HEADING = re.compile(r"^##\s+Scenario:\s+(.+?)\s*$")


def split_requirement(text: str) -> tuple[str, list[tuple[str, str]]] | None:
    lines = text.splitlines(keepends=True)
    starts: list[tuple[int, str]] = []
    for index, line in enumerate(lines):
        match = SCENARIO_HEADING.match(line.rstrip("\r\n"))
        if match:
            starts.append((index, match.group(1).strip()))
    if not starts:
        return None
    names = [name for _index, name in starts]
    if len(set(names)) != len(names):
        return None
    preamble = "".join(lines[: starts[0][0]])
    blocks: list[tuple[str, str]] = []
    for position, (start, name) in enumerate(starts):
        end = starts[position + 1][0] if position + 1 < len(starts) else len(lines)
        blocks.append((name, "".join(lines[start:end])))
    return preamble, blocks


def block_detail(name: str, kind: str, current: str | None, base: str | None, target: str | None) -> str:
    lines = [f'  conflict scenario "{name}" ({kind}):']
    for label, body in (("current", current), ("base", base), ("target", target)):
        if body is None:
            lines.append(f"    {label}: (deleted)")
            continue
        lines.append(f"    {label}:")
        lines.extend(f"      {line}" for line in body.rstrip("\n").splitlines())
    return "\n".join(lines)


def merge_requirement_text(
    base: str, current: str, target: str
) -> tuple[str, str, int, str] | None:
    parsed = [split_requirement(text) for text in (base, current, target)]
    if any(item is None for item in parsed):
        return None
    base_preamble, base_blocks = parsed[0]
    current_preamble, current_blocks = parsed[1]
    target_preamble, target_blocks = parsed[2]
    conflicts = 0
    details: list[str] = []
    code, merged_preamble, error = run_merge_file(base_preamble, current_preamble, target_preamble)
    if code < 0:
        raise Fail(f"git merge-file failed: {error.strip()}")
    if code > 0:
        count, detail = conflict_details(merged_preamble)
        conflicts += count or code
        details.append(f"  conflict requirement preamble ({count or code} hunk(s)):\n{detail}")
        merged_preamble = ""

    base_map = dict(base_blocks)
    current_map = dict(current_blocks)
    target_map = dict(target_blocks)
    merged_map: dict[str, str | None] = {}
    for name in set(base_map) | set(current_map) | set(target_map):
        old = base_map.get(name)
        cur = current_map.get(name)
        new = target_map.get(name)
        if cur == new:
            merged_map[name] = cur
            continue
        if cur == old:
            merged_map[name] = new
            continue
        if new == old:
            merged_map[name] = cur
            continue
        if old is None or cur is None or new is None:
            if old is None:
                kind = "both added"
            elif cur is None:
                kind = "current deleted, target changed"
            else:
                kind = "target deleted, current changed"
            conflicts += 1
            details.append(block_detail(name, kind, cur, old, new))
            merged_map[name] = None
            continue
        code, merged_block, error = run_merge_file(old, cur, new)
        if code < 0:
            raise Fail(f"git merge-file failed: {error.strip()}")
        if code > 0:
            count, detail = conflict_details(merged_block)
            conflicts += count or code
            details.append(
                f'  conflict scenario "{name}" ({count or code} hunk(s)):\n{detail}'
            )
            merged_map[name] = None
            continue
        merged_map[name] = merged_block

    if conflicts:
        return "conflict", "", conflicts, "\n".join(details)

    target_order = [name for name, _body in target_blocks]
    current_order = [name for name, _body in current_blocks]
    order = [name for name in target_order if merged_map.get(name) is not None]
    for index, name in enumerate(current_order):
        if name in order or merged_map.get(name) is None:
            continue
        insert_at = 0
        for previous in reversed(current_order[:index]):
            if previous in order:
                insert_at = order.index(previous) + 1
                break
        order.insert(insert_at, name)
    merged = "".join([merged_preamble, *(merged_map[name] or "" for name in order)])
    return "merged", merged, 0, ""


def merge_plan(cdir: Path) -> tuple[list[FileMerge], list[str]]:
    results: list[FileMerge] = []
    removals: list[str] = []
    for capability, target_root in target_specs(cdir):
        files = sorted(path for path in target_root.rglob("*") if path.is_file())
        spec_target = target_root / "spec.md"
        index_anchor = latest_full_state(spec_target) if spec_target.is_file() else None
        for target_file in files:
            within_path = target_file.relative_to(target_root).as_posix()
            label = f"{capability}/{within_path}"
            try:
                target = target_file.read_text(encoding="utf-8")
            except OSError as exc:
                results.append(FileMerge(label, target_file, "error", "", error=str(exc)))
                continue
            current_path = (SPECS / capability / within_path).as_posix()
            current = show("HEAD", current_path)
            if target == current:
                results.append(FileMerge(label, target_file, "same", "HEAD"))
                continue
            if within_path == "spec.md":
                anchor = index_anchor
                base_desc = f"delivered spec at {anchor[:12]}" if anchor else "HEAD"
            else:
                anchor = latest_touch(target_file)
                base_desc = f"delivered file at {anchor[:12]}" if anchor else "HEAD"
            base = show(anchor, current_path) if anchor else current
            if within_path == "spec.md":
                semantic = None
            else:
                semantic = merge_requirement_text(base, current, target)
            if semantic is not None:
                status, merged_text, conflicts, details = semantic
                if status == "conflict":
                    results.append(
                        FileMerge(
                            label,
                            target_file,
                            "conflict",
                            base_desc,
                            conflicts=conflicts,
                            details=details,
                        )
                    )
                elif merged_text == target:
                    results.append(FileMerge(label, target_file, "clean", base_desc))
                else:
                    results.append(
                        FileMerge(
                            label, target_file, "merged", base_desc, merged_text=merged_text
                        )
                    )
                continue
            returncode, merged_text, error = run_merge_file(base, current, target)
            if returncode < 0:
                results.append(
                    FileMerge(label, target_file, "error", base_desc, error=error.strip())
                )
            elif returncode > 0:
                count, details = conflict_details(merged_text)
                results.append(
                    FileMerge(
                        label,
                        target_file,
                        "conflict",
                        base_desc,
                        conflicts=count or returncode,
                        details=details,
                    )
                )
            elif merged_text == target:
                results.append(FileMerge(label, target_file, "clean", base_desc))
            else:
                results.append(
                    FileMerge(
                        label, target_file, "merged", base_desc, merged_text=merged_text
                    )
                )
        change_index = target_root / "spec.md"
        delivered_dir = REPO / SPECS / capability
        if change_index.is_file() and delivered_dir.is_dir():
            _index_errors, links = index_messages(
                change_index.read_text(encoding="utf-8"), rel(change_index)
            )
            linked = {slug for _name, slug in links}
            anchor = index_anchor
            base_desc = f"delivered file at {anchor[:12]}" if anchor else "HEAD"
            for path in sorted(delivered_dir.glob("*.md")):
                if path.name == "spec.md" or path.name in linked:
                    continue
                delivered_path = (SPECS / capability / path.name).as_posix()
                current = show("HEAD", delivered_path)
                base = show(anchor, delivered_path) if anchor else current
                if current != base:
                    removals.append(
                        f"target {capability}/{path.name}: removal conflict; "
                        f"delivered requirement changed since {base_desc}"
                    )
    return results, removals


def stale_errors(cdir: Path, allow_conflicts: bool = False) -> list[str]:
    results, removals = merge_plan(cdir)
    found = [] if allow_conflicts else list(removals)
    for result in results:
        if result.status in ("same", "clean"):
            continue
        if result.status == "merged":
            found.append(
                f"target {result.label}: stale; current delivered changes are not already "
                f"included (base: {result.base_desc})"
            )
        elif result.status == "conflict":
            if not allow_conflicts:
                found.append(
                    f"target {result.label}: merge conflict with the current delivered file "
                    f"(base: {result.base_desc})"
                )
        else:
            found.append(f"target {result.label}: cannot read: {result.error}")
    return found


def reconcile(args: argparse.Namespace) -> int:
    cdir = change(args.change)
    if not cdir.is_dir():
        raise Fail(f"change not found: {rel(cdir)}")
    results, removals = merge_plan(cdir)
    same = clean = merged = conflicts = errors = 0
    for result in results:
        if result.status == "same":
            same += 1
        elif result.status == "clean":
            clean += 1
        elif result.status == "merged":
            merged += 1
            if args.write:
                result.path.write_text(result.merged_text, encoding="utf-8")
                print(f"merged: {result.label}")
            else:
                print(f"auto-merge: {result.label}")
        elif result.status == "conflict":
            conflicts += 1
            print(
                f"conflict: {result.label} ({result.conflicts} hunk(s), base: {result.base_desc})"
            )
            if result.details:
                print(result.details)
        else:
            errors += 1
            print(f"error: {result.label}: cannot read: {result.error}", file=sys.stderr)
    for removal in removals:
        conflicts += 1
        print(f"conflict: {removal}")
    print(
        f"merge summary: {len(results)} target file(s): {same} current, {clean} reconciled, "
        f"{merged} auto-merged, {len(removals)} removal conflict(s), "
        f"{conflicts - len(removals)} conflict(s), {errors} error(s)"
    )
    return 1 if conflicts or errors else 0


def commit(args: argparse.Namespace) -> int:
    cdir = change(args.change)
    errors, notes, _targets, _rets, _removals = collect(args.change)
    for note in notes:
        print("note:", note, file=sys.stderr)
    if errors:
        for error in errors:
            print("error:", error, file=sys.stderr)
        return 1
    found = stale_errors(cdir, allow_conflicts=args.accept_conflicts)
    if found:
        for error in found:
            print("error:", error, file=sys.stderr)
        return 1

    change_rel = rel(cdir)
    tickets_rel = f"{change_rel}/tickets"
    includes: list[str] = []
    for raw in args.include or []:
        path = rel(REPO / raw)
        if not explore.DOMAIN_INCLUDE.fullmatch(path):
            raise Fail(f"not an includable domain doc path: {raw}")
        includes.append(path)
    scope = [change_rel, *includes]
    for path in staged():
        if within(path, [tickets_rel]):
            raise Fail(
                f"staged ticket file: {path}; tickets commit with the archive route"
            )
        if not within(path, scope):
            raise Fail(f"unrelated staged file: {path}")
    # The owned set for a change directory excludes its tickets/ subtree
    # unconditionally; tickets stay uncommitted until the archive route
    # compacts and commits them.
    git("add", "-A", "--", change_rel, *includes, f":(exclude){tickets_rel}")
    current = staged()
    if not current:
        raise Fail("no owned changes to commit")
    for path in current:
        if not within(path, scope):
            raise Fail(f"unrelated staged file: {path}")
    if subprocess.run(["git", "diff", "--cached", "--quiet"]).returncode == 0:
        raise Fail("no owned changes to commit")

    message = (args.message or "").strip()
    if not message:
        in_head = (
            subprocess.run(
                ["git", "cat-file", "-e", f"HEAD:{rel(cdir / 'proposal.md')}"],
                capture_output=True,
            ).returncode
            == 0
        )
        summary = f"{'update' if in_head else 'propose'} {args.change}"
        message = f"docs(spec): {summary}"
    elif not message.splitlines()[0].strip():
        raise Fail("--message must start with a subject line")
    git("commit", "-m", message)
    readback()
    return 0


def rename(args: argparse.Namespace) -> int:
    old, new = args.old, args.new
    if old == new:
        raise Fail("--old and --new must differ")
    old_dir = change(old)
    new_dir = change(new)
    if not old_dir.is_dir():
        raise Fail(f"change not found: {rel(old_dir)}")
    if new_dir.exists():
        raise Fail(f"change already exists: {rel(new_dir)}")
    archive_root = REPO / "changes" / "archive"
    if archive_root.is_dir():
        for entry in archive_root.iterdir():
            if entry.is_dir() and re.sub(r"^\d{4}-\d{2}-\d{2}-", "", entry.name) == new:
                raise Fail(f"change name {new!r} matches an archived change")
    tickets = old_dir / "tickets"
    if tickets.exists() and (not tickets.is_dir() or any(tickets.iterdir())):
        raise Fail(
            f"{rel(old_dir)}: cannot rename after tickets exist; rename before implementation starts"
        )

    errors, notes, _targets, _rets, _removals = collect(old)
    for note in notes:
        print("note:", note, file=sys.stderr)
    if errors:
        for error in errors:
            print("error:", error, file=sys.stderr)
        return 1
    found = stale_errors(old_dir)
    if found:
        for error in found:
            print("error:", error, file=sys.stderr)
        return 1

    old_rel = f"changes/{old}"
    new_rel = f"changes/{new}"
    for path in staged():
        if not within(path, [old_rel]):
            raise Fail(f"unrelated staged file: {path}")

    updates: list[tuple[Path, str]] = []
    changes_root = REPO / "changes"
    for entry in sorted(changes_root.iterdir(), key=lambda path: path.name):
        if not entry.is_dir() or entry.name in ("archive", old):
            continue
        proposal = entry / "proposal.md"
        if not proposal.is_file():
            continue
        proposal_rel = rel(proposal)
        if git("status", "--porcelain", "--", proposal_rel).strip():
            raise Fail(
                f"{proposal_rel}: uncommitted changes; commit them before renaming a dependency"
            )
        text = proposal.read_text(encoding="utf-8")
        match = FRONTMATTER.match(text)
        if match is None:
            raise Fail(f"{proposal_rel}: missing frontmatter with blocked_by")
        fields = parse_frontmatter(text, proposal_rel)
        if fields is None:
            raise Fail(f"{proposal_rel}: missing frontmatter with blocked_by")
        raw = fields.get("blocked_by")
        if not isinstance(raw, list):
            raise Fail(f"{proposal_rel}: blocked_by must be a YAML list of change names")
        if old not in raw:
            continue
        fields["blocked_by"] = [new if item == old else item for item in raw]
        updates.append((proposal, render_proposal_frontmatter(fields) + text[match.end() :]))

    old_dir.rename(new_dir)
    for path, text in updates:
        path.write_text(text, encoding="utf-8")

    tracked_old = bool(git("ls-files", "--", old_rel).strip())
    stage_paths = [new_rel, *(rel(path) for path, _ in updates)]
    if tracked_old:
        stage_paths.insert(0, old_rel)
    scope = [old_rel, new_rel, *(rel(path) for path, _ in updates)]
    git("add", "-A", "--", *stage_paths)
    current = staged()
    if not current:
        raise Fail("no owned changes to commit")
    for path in current:
        if not within(path, scope):
            raise Fail(f"unrelated staged file: {path}")
    if subprocess.run(["git", "diff", "--cached", "--quiet"]).returncode == 0:
        raise Fail("no owned changes to commit")

    message = (args.message or "").strip()
    if not message:
        message = f"docs(spec): rename {old} to {new}"
    elif not message.splitlines()[0].strip():
        raise Fail("--message must start with a subject line")
    git("commit", "-m", message)
    print(f"renamed: {old_rel} -> {new_rel}")
    for path, _ in updates:
        print("updated blocked_by:", rel(path))
    readback()
    return 0


def archive_change(args: argparse.Namespace) -> int:
    from . import archive

    return archive.apply_and_commit(
        args.change, args.date, args.confirm_retirement, args.message
    )


def add_commands(cmd: argparse._SubParsersAction) -> None:
    st = cmd.add_parser("status", help="show project inventory or one change's status")
    st.add_argument("--change")
    st.set_defaults(func=status)
    sc = cmd.add_parser(
        "scaffold", help="create change, exploration, and proposal artifacts"
    )
    sc.add_argument("--change", required=True)
    sc.add_argument(
        "--exploration",
        action="append",
        default=[],
        metavar="SLUG",
        help="create exploration/<slug>.md template",
    )
    sc.add_argument(
        "--repo",
        metavar="NAME",
        help=(
            "repository checkout under repos/ whose HEAD pins exploration records; "
            "required when multiple checkouts exist"
        ),
    )
    sc.add_argument("--capability", action="append", default=[])
    sc.set_defaults(func=scaffold)
    va = cmd.add_parser(
        "validate", help="validate change structure, sparse targets, and target drift"
    )
    va.add_argument("--change", required=True)
    va.add_argument("--list", action="store_true", help="print target, retire, and remove lines")
    va.set_defaults(func=validate)
    rc = cmd.add_parser("reconcile", help="auto-merge stale target files against the delivered specs")
    rc.add_argument("--change", required=True)
    rc.add_argument("--write", action="store_true", help="write cleanly merged results to target files")
    rc.set_defaults(func=reconcile)
    fc = cmd.add_parser(
        "fix-citations",
        help="rewrite dead or out-of-range exploration citations to bare paths",
    )
    fc.add_argument("--change", required=True)
    fc.add_argument("--write", action="store_true", help="apply the rewrites (default: dry run)")
    fc.set_defaults(func=explore.fix_citations)
    co = cmd.add_parser("commit", help="validate and commit change artifacts")
    co.add_argument("--change", required=True)
    co.add_argument(
        "--message",
        default="",
        help="commit message; defaults to docs(spec): propose|update <change>",
    )
    co.add_argument(
        "--include",
        action="append",
        default=[],
        metavar="PATH",
        help="user-authorized domain doc path to include",
    )
    co.add_argument(
        "--accept-conflicts",
        action="store_true",
        help="commit manually resolved merge conflicts in target files",
    )
    co.set_defaults(func=commit)
    rn = cmd.add_parser(
        "rename", help="rename a change before implementation, update blocked_by, and commit"
    )
    rn.add_argument("--old", required=True)
    rn.add_argument("--new", required=True)
    rn.add_argument(
        "--message",
        default="",
        help="commit message; defaults to docs(spec): rename <old> to <new>",
    )
    rn.set_defaults(func=rename)
    ar = cmd.add_parser("archive", help="apply and commit the archive of a delivered change")
    ar.add_argument("--change", required=True)
    ar.add_argument("--date", default=dt.date.today().isoformat())
    ar.add_argument("--confirm-retirement", action="store_true")
    ar.add_argument(
        "--message",
        default="",
        help="commit message; defaults to docs(spec): archive <change>",
    )
    ar.set_defaults(func=archive_change)


def build_parser(prog: str = "spec-change.py") -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=prog,
        description="Change lifecycle commands for the project home.",
    )
    add_commands(parser.add_subparsers(dest="command", required=True, metavar="COMMAND"))
    return parser


def invoke(argv: list[str]) -> InvokeResult:
    """Run a propose command in-process, capturing output and the exit code."""
    args = build_parser().parse_args(argv)
    out_buf = io.StringIO()
    err_buf = io.StringIO()
    code = 0
    with contextlib.redirect_stdout(out_buf), contextlib.redirect_stderr(err_buf):
        try:
            root()
            code = args.func(args)
        except Fail as exc:
            code = 2
            print(str(exc), file=sys.stderr)
    return InvokeResult(code, out_buf.getvalue(), err_buf.getvalue())


def run(args: argparse.Namespace) -> int:
    root()
    return args.func(args)
