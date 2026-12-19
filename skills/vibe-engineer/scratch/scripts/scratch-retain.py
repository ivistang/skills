#!/usr/bin/env python3
"""Retain selected integration-worktree scratch categories in the main worktree."""

import argparse
import shutil
import subprocess
import tempfile
from datetime import date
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
        raise ValueError(f"invalid integration branch: {branch!r}")
    return branch


def segment(value: str, label: str, *, allow_local: bool = False) -> str:
    reserved = {"", ".", ".."} if allow_local else {"", ".", "..", "local"}
    if value in reserved or "/" in value or "\\" in value:
        raise ValueError(f"invalid {label}: {value!r}")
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
    parser.add_argument("integration", help="integration directory containing .scratch")
    parser.add_argument("main", help="main directory for dated retention")
    parser.add_argument("change", help="change or task slug")
    parser.add_argument("identity", help="original source branch, or local for integration-local evidence")
    parser.add_argument("--branch", help="integration branch for local evidence when Git cannot infer it")
    parser.add_argument(
        "categories",
        nargs="*",
        default=None,
        choices=("tests", "artifacts"),
        help="categories to copy (default: tests)",
    )
    args = parser.parse_args()
    try:
        integration_root = directory_root(args.integration)
        main_root = directory_root(args.main)
        change = segment(args.change, "change slug")
        if args.identity == "local":
            branch = branch_name(integration_root, args.branch)
            source_base = integration_root / ".scratch" / "local"
        else:
            if args.branch is not None:
                raise ValueError("--branch is only valid when identity is local")
            branch = segment(args.identity.replace("/", "-"), "source branch", allow_local=True)
            source_base = integration_root / ".scratch" / change / branch
        retained_change = f"{date.today().isoformat()}-{change}"
        target_base = main_root / ".scratch" / retained_change / branch

        for category in dict.fromkeys(args.categories or ["tests"]):
            source = source_base / category
            target = target_base / category
            replace_category(source, target)
            print(f"{source} -> {target}")
    except (OSError, ValueError) as error:
        parser.exit(2, f"scratch-retain: {error}\n")


if __name__ == "__main__":
    main()
