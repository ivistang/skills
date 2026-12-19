#!/usr/bin/env python3
"""Scaffold, check, and commit explore records in the project home repo.

Run from the project home root. An explore record is
changes/<change>/exploration/<question-slug>.md records plus design.md.
"""

from __future__ import annotations

import argparse
import datetime as dt
import re
import subprocess
import sys
from pathlib import Path

REPO = Path.cwd()
CHANGES = Path("changes")
SPECS = Path("specs")
DOMAINS = Path("domains")
REPOS_ROOT = Path("repos")
WORKTREES_ROOT = Path("worktrees")
SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
SHA = re.compile(r"\b[0-9a-f]{7,40}\b")
FRONTMATTER = re.compile(r"\A---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)", re.S)
COMMIT_LINE = re.compile(r"(?mi)^\s*commit\s*:\s*([0-9a-f]{7,40})\s*$")
UPDATED_LINE = re.compile(r"(?mi)^\s*updated_at\s*:\s*(\d{4}-\d{2}-\d{2})\s*$")
DOMAIN_INCLUDE = re.compile(
    r"^(?:domains/(?:glossary-map|architecture-map)\.md|"
    r"domains/[a-z0-9-]+/(?:glossary\.md|architecture/[^/]+\.md|adr/[^/]+\.md))$"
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


class Fail(Exception):
    """A user-facing failure."""


def git(*args: str, check: bool = True) -> str:
    proc = subprocess.run(["git", *args], text=True, capture_output=True)
    if check and proc.returncode != 0:
        raise Fail(proc.stderr.strip() or proc.stdout.strip() or "git failed")
    return proc.stdout


def repo_git(repo: Path, *args: str, check: bool = True) -> str:
    proc = subprocess.run(
        ["git", "-C", str(repo), *args], text=True, capture_output=True
    )
    if check and proc.returncode != 0:
        raise Fail(proc.stderr.strip() or proc.stdout.strip() or "git failed")
    return proc.stdout


REPOS: list[dict] | None = None


def load_repos() -> list[dict]:
    root = (REPO / REPOS_ROOT).resolve()
    if not root.is_dir():
        raise Fail(f"missing {REPOS_ROOT}/ in the project home root")
    result: list[dict] = []
    for path in sorted(root.iterdir(), key=lambda item: item.name):
        if path.is_dir() and (path / ".git").exists():
            name = path.name
            result.append(
                {
                    "name": name,
                    "repo": path.resolve(),
                    "worktrees": (REPO / WORKTREES_ROOT).resolve(),
                }
            )
    if not result:
        raise Fail(f"no repository checkouts found under {REPOS_ROOT}/ (expected repos/<pair-name>/)")
    return result


def repos() -> list[dict]:
    global REPOS
    if REPOS is None:
        REPOS = load_repos()
    return REPOS


def code_heads() -> dict[str, str]:
    return {
        repo["name"]: repo_git(repo["repo"], "rev-parse", "HEAD").strip()
        for repo in repos()
    }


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


def rel(path: Path) -> str:
    try:
        return path.resolve().relative_to(REPO.resolve()).as_posix()
    except ValueError as exc:
        raise Fail(f"path escapes the repository: {path}") from exc


def root() -> None:
    if Path(git("rev-parse", "--show-toplevel").strip()).resolve() != REPO.resolve():
        raise Fail("run from the project home root")
    repos()
    for path in (CHANGES, SPECS, DOMAINS):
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


def h2(text: str) -> dict[str, str]:
    sections: dict[str, list[str]] = {}
    current: str | None = None
    for line in text.splitlines():
        match = re.match(r"^##\s+(.+?)\s*$", line)
        if match:
            current = match.group(1).strip()
            sections[current] = []
        elif current is not None:
            sections[current].append(line)
    return {name: "\n".join(lines).strip() for name, lines in sections.items()}


def exploration_records(cdir: Path) -> list[Path]:
    root = cdir / "exploration"
    if not root.is_dir():
        return []
    return sorted(path for path in root.glob("*.md") if path.is_file())


def errors(cdir: Path) -> list[str]:
    found: list[str] = []
    if (cdir / "research.md").exists():
        found.append(f"{rel(cdir / 'research.md')}: retired; use exploration/<question-slug>.md")
    if (cdir / "research").exists():
        found.append(f"{rel(cdir / 'research')}: retired; use exploration/")
    exploration_root = cdir / "exploration"
    records = exploration_records(cdir)
    if not records:
        found.append(f"{rel(exploration_root)}: at least one exploration record is required")
    if exploration_root.is_dir():
        for path in sorted(exploration_root.rglob("*")):
            if path.is_dir():
                continue
            if path.parent != exploration_root:
                found.append(f"{rel(path)}: exploration records must live directly under exploration/")
                continue
            if path.suffix != ".md":
                found.append(f"{rel(path)}: exploration records must be markdown files")
                continue
            if not SLUG.fullmatch(path.stem):
                found.append(f"{rel(path)}: exploration record name must be a kebab-case slug")
    for record in records:
        text = record.read_text(encoding="utf-8")
        frontmatter = FRONTMATTER.match(text)
        if not frontmatter:
            found.append(f"{rel(record)}: missing frontmatter with commit and updated_at")
        else:
            if not COMMIT_LINE.search(frontmatter.group(1)):
                found.append(f"{rel(record)}: frontmatter 'commit' needs the inspected commit SHA")
            if not UPDATED_LINE.search(frontmatter.group(1)):
                found.append(f"{rel(record)}: frontmatter 'updated_at' needs a YYYY-MM-DD date")
        sections = h2(text)
        for name in EXPLORATION_SECTIONS:
            if not sections.get(name):
                found.append(f"{rel(record)}: missing or empty '## {name}'")
        citations = re.findall(r"`([^`\s]+):(\d+)`", text)
        external_sources = re.findall(r"https?://[^\s)`>\]]+", text)
        if not citations and not external_sources:
            found.append(
                f"{rel(record)}: add at least one `path:line` or primary-source URL citation"
            )
        for raw, line in citations:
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
    design = cdir / "design.md"
    if not design.is_file():
        found.append(f"{rel(design)}: missing")
    else:
        sections = h2(design.read_text(encoding="utf-8"))
        for name in ("Design restatement", "Decisions", "Risks / Tradeoffs"):
            if not sections.get(name):
                found.append(f"{rel(design)}: missing or empty '## {name}'")
    return found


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
        sorted(path.name for path in changes.iterdir() if path.is_dir() and path.name != "archive")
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


def scaffold(args: argparse.Namespace) -> int:
    cdir = change(args.change)
    if (cdir / "research.md").exists():
        raise Fail(f"{rel(cdir / 'research.md')} is retired; use exploration/<question-slug>.md")
    if (cdir / "research").exists():
        raise Fail(f"{rel(cdir / 'research')} is retired; use exploration/")
    cdir.mkdir(parents=True, exist_ok=True)
    design = cdir / "design.md"
    if design.exists():
        print("exists:", rel(design), "(unchanged)")
    else:
        design.write_text(DESIGN_MD, encoding="utf-8")
        print("created:", rel(design))
    sha = None
    if args.exploration:
        sha = repo_git(selected_repo(args.repo)["repo"], "rev-parse", "HEAD").strip()
    for slug in dict.fromkeys(args.exploration or []):
        if not SLUG.fullmatch(slug) or slug == "archive":
            raise Fail(f"invalid exploration slug: {slug}")
        record = cdir / "exploration" / f"{slug}.md"
        if record.exists():
            print("exists:", rel(record), "(unchanged)")
            continue
        record.parent.mkdir(parents=True, exist_ok=True)
        record.write_text(
            EXPLORATION_MD.format(sha=sha, date=dt.date.today().isoformat()),
            encoding="utf-8",
        )
        print("created:", rel(record))
    return 0


def check(args: argparse.Namespace) -> int:
    found = errors(change(args.change))
    for error in found:
        print("error:", error, file=sys.stderr)
    if found:
        return 1
    print("ok:", rel(change(args.change)))
    return 0


def staged() -> list[str]:
    return [path for path in git("diff", "--cached", "--name-only", "-z").split("\0") if path]


def within(path: str, roots: list[str]) -> bool:
    return any(path == root or path.startswith(root.rstrip("/") + "/") for root in roots)


def readback() -> None:
    print("HEAD:", git("rev-parse", "HEAD").strip())
    print(git("show", "--no-color", "--stat", "--oneline", "-1").rstrip())
    status = git("status", "--porcelain")
    print("status:", "clean" if not status.strip() else "\n" + status.rstrip())


def commit(args: argparse.Namespace) -> int:
    cdir = change(args.change)
    found = errors(cdir)
    if found:
        for error in found:
            print("error:", error, file=sys.stderr)
        return 1
    message = args.message.strip()
    if not message:
        raise Fail("--message must not be empty")
    if not message.splitlines()[0].strip():
        raise Fail("--message must start with a subject line")

    change_rel = rel(cdir)
    owned = [f"{change_rel}/exploration", f"{change_rel}/design.md"]
    includes: list[str] = []
    for raw in args.include:
        path = rel(REPO / raw)
        if not DOMAIN_INCLUDE.fullmatch(path):
            raise Fail(f"not an includable domain doc path: {raw}")
        includes.append(path)
    scope = [change_rel, *owned, *includes]
    for path in staged():
        if not within(path, scope):
            raise Fail(f"unrelated staged file: {path}")
    git("add", "-A", "--", *owned, *includes)
    current = staged()
    if not current:
        raise Fail("no owned changes to commit")
    for path in current:
        if not within(path, scope):
            raise Fail(f"unrelated staged file: {path}")
    if subprocess.run(["git", "diff", "--cached", "--quiet"]).returncode == 0:
        raise Fail("no owned changes to commit")

    git("commit", "-m", message)
    readback()
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="spec_explore.py",
        description="Scaffold, check, and commit explore records in the project home.",
    )
    sub = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")
    sub.add_parser("inventory", help="list HEAD, capabilities, changes, ADRs, glossaries").set_defaults(
        func=inventory
    )
    scap = sub.add_parser("scaffold", help="create design.md and exploration templates")
    scap.add_argument("--change", required=True)
    scap.add_argument(
        "--exploration",
        action="append",
        default=[],
        metavar="SLUG",
        help="create exploration/<slug>.md template",
    )
    scap.add_argument(
        "--repo",
        metavar="NAME",
        help="repository checkout under repos/ whose HEAD pins exploration records; required when multiple checkouts exist",
    )
    scap.set_defaults(func=scaffold)
    chk = sub.add_parser("check", help="check required structure and citations")
    chk.add_argument("--change", required=True)
    chk.set_defaults(func=check)
    com = sub.add_parser("commit", help="create one scoped explore commit")
    com.add_argument("--change", required=True)
    com.add_argument("--message", required=True, help="commit message content")
    com.add_argument(
        "--include",
        action="append",
        default=[],
        metavar="PATH",
        help="user-authorized domain doc path to include",
    )
    com.set_defaults(func=commit)
    args = parser.parse_args(argv)
    try:
        root()
        return args.func(args)
    except Fail as exc:
        print(f"spec-explore: error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
