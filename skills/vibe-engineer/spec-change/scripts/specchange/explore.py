"""Exploration helpers: templates, inventory, and exploration-record validation."""

from __future__ import annotations

import argparse
import re
from pathlib import Path

from .common import (
    CHANGES,
    COMMIT_SHA,
    REPO,
    REPOS_ROOT,
    SLUG,
    SPECS,
    UPDATED_DATE,
    Fail,
    change,
    code_heads,
    exploration_records,
    git,
    h2,
    parse_frontmatter,
    rel,
    repos,
)

EXPLORATION_SECTIONS = (
    "Question",
    "Evidence",
    "Current behavior",
    "Constraints",
    "Related specs and changes",
    "Unknowns",
    "Conclusions",
)
DOMAIN_INCLUDE = re.compile(
    r"^(?:domains/(?:glossary-map|architecture-map)\.md|"
    r"domains/[a-z0-9-]+/(?:glossary\.md|architecture/[^/]+\.md|adr/[^/]+\.md))$"
)
CITATION = re.compile(r"`([^`\s]+):(\d+)`")

EXPLORATION_MD = """---
commit: {sha}
updated_at: {date}
---

# Exploration

## Question

## Evidence

## Current behavior

## Constraints

## Related specs and changes

## Unknowns

## Conclusions
"""

DESIGN_MD = """---
draft: true
skip_specs: false
---

# Design

## Design restatement

### Context

### Goals / Non-Goals

## Decisions

## Module map

## Risks / Tradeoffs
"""


def selected_repo(name: str | None) -> dict:
    candidates = repos()
    if name is not None:
        for repo in candidates:
            if repo["name"] == name:
                return repo
        available = ", ".join(repo["name"] for repo in candidates)
        raise Fail(f"unknown --repo {name!r}; available under {REPOS_ROOT}/: {available}")
    if len(candidates) == 1:
        return candidates[0]
    available = ", ".join(repo["name"] for repo in candidates)
    raise Fail(
        f"multiple repository checkouts under {REPOS_ROOT}/; pass --repo <name> "
        f"({available})"
    )


def exploration_errors(cdir: Path, require_records: bool = True) -> list[str]:
    found: list[str] = []
    if (cdir / "research.md").exists():
        found.append(f"{rel(cdir / 'research.md')}: retired; use exploration/<question-slug>.md")
    if (cdir / "research").exists():
        found.append(f"{rel(cdir / 'research')}: retired; use exploration/")
    exploration_root = cdir / "exploration"
    records = exploration_records(cdir)
    if require_records and not records:
        found.append(f"{rel(exploration_root)}: at least one exploration record is required")
    if exploration_root.is_dir():
        for path in sorted(exploration_root.rglob("*")):
            if path.is_dir():
                continue
            if path.parent != exploration_root:
                found.append(
                    f"{rel(path)}: exploration records must live directly under exploration/"
                )
                continue
            if path.suffix != ".md":
                found.append(f"{rel(path)}: exploration records must be markdown files")
                continue
            if not SLUG.fullmatch(path.stem):
                found.append(
                    f"{rel(path)}: exploration record name must be a kebab-case slug"
                )
    for record in records:
        text = record.read_text(encoding="utf-8")
        try:
            fields = parse_frontmatter(text, rel(record))
        except Fail as error:
            found.append(str(error))
        else:
            if fields is None:
                found.append(
                    f"{rel(record)}: missing frontmatter with commit and updated_at"
                )
            else:
                commit = fields.get("commit")
                if not isinstance(commit, str) or not COMMIT_SHA.fullmatch(commit):
                    found.append(
                        f"{rel(record)}: frontmatter 'commit' needs the inspected commit SHA"
                    )
                updated = fields.get("updated_at")
                if not isinstance(updated, str) or not UPDATED_DATE.fullmatch(updated):
                    found.append(
                        f"{rel(record)}: frontmatter 'updated_at' needs a YYYY-MM-DD date"
                    )
        sections = h2(text)
        for name in EXPLORATION_SECTIONS:
            if not sections.get(name):
                found.append(f"{rel(record)}: missing or empty '## {name}'")
        citations = CITATION.findall(text)
        external_sources = re.findall(r"https?://[^\s)`>\]]+", text)
        if not citations and not external_sources:
            found.append(
                f"{rel(record)}: add at least one `path:line` or primary-source URL citation"
            )
        for raw, line in citations:
            if raw.startswith(("http://", "https://")):
                continue
            raw_path = Path(raw)
            target = None
            if not raw_path.is_absolute() and ".." not in raw_path.parts:
                for base in (REPO, *(repo["repo"] for repo in repos())):
                    candidate = (base / raw_path).resolve()
                    try:
                        candidate.relative_to(base.resolve())
                    except ValueError:
                        continue
                    if candidate.is_file():
                        target = candidate
                        break
            if target is None:
                if raw_path.is_absolute() or ".." in raw_path.parts:
                    found.append(f"{rel(record)}: citation escapes the project: {raw}")
                else:
                    found.append(f"{rel(record)}: cited file does not exist: {raw}")
                continue
            if int(line) > len(
                target.read_text(encoding="utf-8", errors="replace").splitlines()
            ):
                found.append(f"{rel(record)}: cited line {line} is outside {raw}")
    return found


def resolve_citation(raw: str) -> tuple[Path, str] | None:
    """Resolve a citation path to an existing file.

    Compound tokens such as ``path:80/:96`` carry stray ``/:line`` suffixes;
    they are trimmed before each existence probe so the surviving path is the
    one the author meant. Returns the file and the trimmed path, or None.
    """
    trimmed = trim_junk(raw)
    parts = Path(trimmed)
    if parts.is_absolute() or ".." in parts.parts:
        return None
    for base in (REPO, *(repo["repo"] for repo in repos())):
        candidate = (base / parts).resolve()
        try:
            candidate.relative_to(base.resolve())
        except ValueError:
            continue
        if candidate.is_file():
            return candidate, trimmed
    return None


def heal_citations(cdir: Path, write: bool) -> int:
    """Rewrite dead or out-of-range exploration citations to bare paths.

    Retired files lose their line anchor and keep the path identity; lines
    that no longer exist in a surviving file lose only the anchor. Compound
    tokens such as ``path:80/:96`` collapse to their surviving path. Run
    validate afterwards; a record left
    with no live citation or URL needs a new source from its author.
    """
    changed_total = 0
    for record in exploration_records(cdir):
        text = record.read_text(encoding="utf-8")
        pieces: list[str] = []
        last = 0
        changed = 0
        for match in CITATION.finditer(text):
            raw, line = match.group(1), match.group(2)
            if raw.startswith(("http://", "https://")):
                continue
            resolved = resolve_citation(raw)
            if resolved is not None and int(line) <= len(
                resolved[0].read_text(encoding="utf-8", errors="replace").splitlines()
            ):
                continue
            else:
                path_only = resolved[1] if resolved is not None else trim_junk(raw)
                replacement = f"`{path_only}`"
            changed += 1
            pieces.append(text[last : match.start()])
            pieces.append(replacement)
            last = match.end()
        if not changed:
            continue
        healed = "".join(pieces) + text[last:]
        changed_total += changed
        print(f"{rel(record)}: {changed} citation(s) to heal")
        if write:
            record.write_text(healed, encoding="utf-8")
            survivors = len(CITATION.findall(healed)) + len(
                re.findall(r"https?://[^\s)`>\]]+", healed)
            )
            if not survivors:
                print(
                    f"{rel(record)}: no live citation or URL left; "
                    "the record needs a new source from its author"
                )
    if changed_total and not write:
        print("dry run; rerun with --write to apply")
    return changed_total


def trim_junk(raw: str) -> str:
    stripped = raw
    while True:
        for pattern in (r"/:\d+$", r":\d+$", r"/$"):
            candidate = re.sub(pattern, "", stripped)
            if candidate != stripped:
                stripped = candidate
                break
        else:
            return stripped


def fix_citations(args: argparse.Namespace) -> int:
    cdir = change(args.change)
    if not cdir.is_dir():
        raise Fail(f"change not found: {rel(cdir)}")
    healed = heal_citations(cdir, args.write)
    print(f"healed: {healed} citation(s)")
    return 0
def inventory(_args: argparse.Namespace) -> int:
    print("HEAD:", git("rev-parse", "HEAD").strip())
    heads = code_heads()
    if len(heads) == 1:
        print("code HEAD:", next(iter(heads.values())))
    else:
        for name, sha in heads.items():
            print(f"code HEAD [{name}]: {sha}")
    specs = REPO / SPECS
    capabilities = (
        sorted(path.parent.relative_to(specs).as_posix() for path in specs.rglob("spec.md"))
        if specs.is_dir()
        else []
    )
    print("capabilities:", ", ".join(capabilities) or "none")
    changes = REPO / CHANGES
    active = (
        sorted(
            path.name
            for path in changes.iterdir()
            if path.is_dir() and path.name != "archive"
        )
        if changes.is_dir()
        else []
    )
    print("changes:", ", ".join(active) or "none")
    tracked = git("ls-files", "-z").split("\0")
    print(
        "adrs:",
        ", ".join(
            p
            for p in tracked
            if p.startswith("domains/") and "/adr/" in p and p.endswith(".md")
        )
        or "none",
    )
    print(
        "glossaries:",
        ", ".join(
            p
            for p in tracked
            if p.startswith("domains/") and p.endswith("/glossary.md")
        )
        or "none",
    )
    print(
        "architecture:",
        ", ".join(
            p
            for p in tracked
            if p.startswith("domains/") and "/architecture/" in p and p.endswith(".md")
        )
        or "none",
    )
    return 0
