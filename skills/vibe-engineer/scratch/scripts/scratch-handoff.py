#!/usr/bin/env python3
"""Copy selected local scratch categories from an implementation worktree."""

import argparse
import shutil
import subprocess
import tempfile
from pathlib import Path


def directory_root(value: str) -> Path:
    path = Path(value).expanduser().resolve(strict=True)
    if not path.is_dir():
        raise ValueError(f"not a directory: {path}")
    return path


def branch_name(root: Path, explicit: str | None) -> str:
    branch = explicit
    if branch is None:
        result = subprocess.run(
            ["git", "-C", str(root), "branch", "--show-current"],
            check=False,
            capture_output=True,
            text=True,
        )
        branch = result.stdout.strip()
        if result.returncode != 0 or not branch:
            raise ValueError(f"cannot infer a branch from {root}; pass --branch explicitly")
    branch = branch.replace("/", "-")
    if branch in {"", ".", ".."} or "\\" in branch:
        raise ValueError(f"invalid source branch: {branch!r}")
    return branch


def change_name(value: str) -> str:
    if value in {"", ".", "..", "local"} or "/" in value or "\\" in value:
        raise ValueError(f"invalid change slug: {value!r}")
    return value


def replace_category(source: Path, target: Path) -> None:
    resolved_source = source.resolve(strict=True)
    if resolved_source != source or not source.is_dir():
        raise ValueError(f"scratch source must be a real directory: {source}")
    if target.resolve(strict=False) != target:
        raise ValueError(f"scratch target must not traverse symlinks: {target}")
    target.parent.mkdir(parents=True, exist_ok=True)

    staging = Path(tempfile.mkdtemp(prefix=f".{target.name}-", dir=target.parent))
    staged = staging / "new"
    previous = staging / "previous"
    try:
        shutil.copytree(source, staged, symlinks=True)
        if target.exists():
            if not target.is_dir() or target.is_symlink():
                raise ValueError(f"scratch target is not a real directory: {target}")
            target.rename(previous)
        try:
            staged.rename(target)
        except OSError:
            if previous.exists():
                previous.rename(target)
            raise
    finally:
        if target.exists() or not previous.exists():
            shutil.rmtree(staging, ignore_errors=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", help="implementation directory containing .scratch")
    parser.add_argument("integration", help="integration directory containing .scratch")
    parser.add_argument("change", help="change or task slug")
    parser.add_argument("--branch", help="source branch identity when Git cannot infer it")
    parser.add_argument(
        "categories",
        nargs="*",
        default=None,
        choices=("tests", "artifacts"),
        help="categories to copy (default: tests)",
    )
    args = parser.parse_args()
    try:
        source_root = directory_root(args.source)
        integration_root = directory_root(args.integration)
        change = change_name(args.change)
        branch = branch_name(source_root, args.branch)
        for category in dict.fromkeys(args.categories or ["tests"]):
            source = source_root / ".scratch" / "local" / category
            target = integration_root / ".scratch" / change / branch / category
            replace_category(source, target)
            print(f"{source} -> {target}")
    except (OSError, ValueError) as error:
        parser.exit(2, f"scratch-handoff: {error}\n")


if __name__ == "__main__":
    main()
