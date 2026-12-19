#!/usr/bin/env python3
"""Check domain documentation coherence.

Validates domains/glossary-map.md / domains/architecture-map.md and domains/**/*.md:
relative Markdown links resolve; glossary-map context labels match glossary H1
titles; every ADR and architecture file is indexed by domains/architecture-map.md and
every substantive glossary by domains/glossary-map.md; ADR four-digit numbers are
globally unique (duplicates fail, gaps pass) and reports max/next numbers.

Read-only: never fixes or renames files. Run from the repository root or pass
--root.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

LINK = re.compile(r"\[([^\]]+)\]\(([^)#\s]+)(?:#[^)]*)?\)")
H1 = re.compile(r"^#\s+(.+?)\s*$", re.M)
FENCED = re.compile(r"```.*?```|~~~.*?~~~", re.S)
ADR_NAME = re.compile(r"^(\d{4})-[^/]+\.md$")
DOMAINS = Path("domains")


def read(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        return None


def line_at(text: str, index: int) -> int:
    return text[:index].count("\n") + 1


def strip_fenced(text: str) -> str:
    return FENCED.sub(lambda m: "\n" * m.group(0).count("\n"), text)


def links_in(path: Path) -> list[tuple[str, str]]:
    text = read(path)
    if text is None:
        return []
    return [(m.group(1), m.group(2)) for m in LINK.finditer(strip_fenced(text))]


def resolve_link(source: Path, target: str) -> Path:
    return (source.parent / target).resolve()


def is_external(target: str) -> bool:
    return bool(re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", target))


def domain_doc_link_target(source: Path, target: str, root: Path) -> str | None:
    """Return project-home-relative path if the link points inside domains."""
    if is_external(target):
        return None
    resolved = resolve_link(source, target)
    try:
        rel = resolved.relative_to(root.resolve()).as_posix()
    except ValueError:
        return None
    if rel.startswith("domains/") and rel.endswith(".md"):
        return rel
    return None


def collect_links_map(map_path: Path, root: Path) -> dict[str, list[tuple[str, str]]]:
    out: dict[str, list[tuple[str, str]]] = {}
    if not map_path.is_file():
        return out
    for label, target in links_in(map_path):
        rel = domain_doc_link_target(map_path, target, root)
        if rel is not None:
            out.setdefault(rel, []).append((label, target))
    return out


def check_links(root: Path, files: list[Path]) -> list[str]:
    problems: list[str] = []
    for path in files:
        text = read(path)
        if text is None:
            continue
        rel_source = path.resolve().relative_to(root.resolve()).as_posix()
        for m in LINK.finditer(strip_fenced(text)):
            target = m.group(2)
            if is_external(target):
                continue
            if resolve_link(path, target).exists():
                continue
            problems.append(
                f'{rel_source}:{line_at(text, m.start())}: broken link "{target}"'
            )
    return problems


def check_glossary_map(root: Path, problems: list[str]) -> None:
    map_path = root / DOMAINS / "glossary-map.md"
    if not map_path.is_file():
        problems.append("domains/glossary-map.md: missing root glossary map")
        return
    text = read(map_path) or ""
    for m in LINK.finditer(strip_fenced(text)):
        label, target = m.group(1), m.group(2)
        if "glossary.md" not in target:
            continue
        resolved = resolve_link(map_path, target)
        if not resolved.is_file():
            continue  # broken-link check reports it
        glossary = read(resolved) or ""
        title_match = H1.search(glossary)
        rel_glossary = (
            resolved.resolve().relative_to(root.resolve()).as_posix()
        )
        if title_match is None:
            problems.append(f'{rel_glossary}: glossary has no H1 title')
        elif title_match.group(1).strip() != label.strip():
            problems.append(
                f'domains/glossary-map.md:{line_at(text, m.start())}: context label '
                f'"{label}" does not match glossary title "{title_match.group(1)}"'
            )


def check_map_coverage(root: Path, problems: list[str]) -> None:
    domains = root / DOMAINS
    if not domains.is_dir():
        return
    arch_files = sorted(
        p.resolve().relative_to(root.resolve()).as_posix()
        for p in domains.glob("*/architecture/*.md")
    )
    adr_files = sorted(
        p.resolve().relative_to(root.resolve()).as_posix()
        for p in domains.glob("*/adr/*.md")
    )
    glossary_files = sorted(
        p.resolve().relative_to(root.resolve()).as_posix()
        for p in domains.glob("*/glossary.md")
    )

    arch_map = root / DOMAINS / "architecture-map.md"
    if not arch_map.is_file():
        problems.append("domains/architecture-map.md: missing root architecture map")
    else:
        indexed = collect_links_map(arch_map, root)
        for rel in arch_files:
            if rel not in indexed:
                problems.append(
                    f"domains/architecture-map.md: unindexed architecture file {rel}"
                )
        for rel in adr_files:
            if rel not in indexed:
                problems.append(f"domains/architecture-map.md: unindexed ADR {rel}")

    gmap = root / DOMAINS / "glossary-map.md"
    if gmap.is_file():
        indexed = collect_links_map(gmap, root)
        for rel in glossary_files:
            if rel not in indexed:
                problems.append(f"domains/glossary-map.md: unindexed glossary {rel}")


def check_adr_numbers(root: Path, problems: list[str]) -> tuple[int, int, int]:
    domains = root / DOMAINS
    adr_files = sorted(domains.glob("*/adr/*.md")) if domains.is_dir() else []
    by_number: dict[int, list[Path]] = {}
    total = 0
    for path in adr_files:
        total += 1
        m = ADR_NAME.match(path.name)
        if m is None:
            rel = path.resolve().relative_to(root.resolve()).as_posix()
            problems.append(
                f'{rel}: ADR filename must start with a four-digit number (NNNN-slug.md)'
            )
            continue
        number = int(m.group(1))
        by_number.setdefault(number, []).append(path)
    for number, paths in sorted(by_number.items()):
        if len(paths) > 1:
            names = ", ".join(
                p.resolve().relative_to(root.resolve()).as_posix() for p in paths
            )
            problems.append(
                f"duplicate ADR number {number:04d}: {names}"
            )
    if not by_number:
        return total, 0, 1
    max_number = max(by_number)
    return total, max_number, max_number + 1


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Check relative links, glossary-map title alignment, map coverage of "
            "architecture/ADR/glossary files, and global ADR numbering uniqueness."
        )
    )
    parser.add_argument(
        "--root",
        default=".",
        help="project home root or worktree root (default: current directory)",
    )
    args = parser.parse_args()
    root = Path(args.root).resolve()
    if not root.is_dir():
        print(f"domain_docs_check: root is not a directory: {root}", file=sys.stderr)
        return 2

    targets: list[Path] = []
    for name in ("glossary-map.md", "architecture-map.md"):
        path = root / DOMAINS / name
        if path.is_file():
            targets.append(path)
    domains = root / DOMAINS
    if domains.is_dir():
        targets.extend(sorted(domains.glob("**/*.md")))

    problems = check_links(root, targets)
    check_glossary_map(root, problems)
    check_map_coverage(root, problems)
    total, max_number, next_number = check_adr_numbers(root, problems)

    for problem in problems:
        print(f"  {problem}", file=sys.stderr)
    print(
        f"domain docs: {len(targets)} files checked; ADR numbering: {total} files, "
        f"max {max_number:04d}, next {next_number:04d}"
    )
    if problems:
        print(
            f"domain_docs_check: {len(problems)} violation(s)", file=sys.stderr
        )
        return 1
    print("domain docs clean")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
