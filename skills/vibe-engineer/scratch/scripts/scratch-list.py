#!/usr/bin/env python3
"""List local and named scratch categories in a worktree."""

import argparse
import os
from pathlib import Path

CATEGORIES = ("tests", "artifacts", "tmp", "vibe")


def directory_root(value: str) -> Path:
    path = Path(value).expanduser().resolve(strict=True)
    if not path.is_dir():
        raise ValueError(f"not a directory: {path}")
    return path


def category_dirs(scratch: Path) -> list[Path]:
    if not scratch.exists():
        return []
    if scratch.is_symlink() or not scratch.is_dir():
        raise ValueError(f"scratch root must be a real directory: {scratch}")

    result = []
    for category in CATEGORIES:
        path = scratch / "local" / category
        if path.exists():
            result.append(path)
    for change in scratch.iterdir():
        if change.name == "local" or not change.is_dir():
            continue
        if change.is_symlink():
            raise ValueError(f"scratch change must not be a symlink: {change}")
        for branch in change.iterdir():
            if not branch.is_dir():
                continue
            if branch.is_symlink():
                raise ValueError(f"scratch branch must not be a symlink: {branch}")
            for category in CATEGORIES:
                path = branch / category
                if path.exists():
                    result.append(path)
    return sorted(set(result))


def stats(directory: Path) -> tuple[int, int]:
    if directory.is_symlink() or not directory.is_dir():
        raise ValueError(f"scratch category must be a real directory: {directory}")
    files = 0
    size = 0
    for base, dirs, names in os.walk(directory, followlinks=False):
        real_dirs = []
        for name in dirs:
            path = Path(base) / name
            if path.is_symlink():
                files += 1
                size += path.lstat().st_size
            else:
                real_dirs.append(name)
        dirs[:] = real_dirs
        for name in names:
            path = Path(base) / name
            files += 1
            size += path.lstat().st_size
    return files, size


def format_size(size: int) -> str:
    value = float(size)
    for unit in ("B", "KiB", "MiB", "GiB"):
        if value < 1024 or unit == "GiB":
            return f"{value:.0f} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024
    raise AssertionError("unreachable")


def format_files(count: int) -> str:
    return f"{count} file" if count == 1 else f"{count} files"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worktree", nargs="?", default=".", help="directory to inspect (default: cwd)")
    args = parser.parse_args()
    try:
        root = directory_root(args.worktree)
        scratch = root / ".scratch"
        rows = [(path, *stats(path)) for path in category_dirs(scratch)]
    except (OSError, ValueError) as error:
        parser.exit(2, f"scratch-list: {error}\n")

    if not rows:
        print("No scratch categories")
        return

    local_rows = []
    named = {}
    for path, files, size in rows:
        relative = path.relative_to(scratch)
        if relative.parts[0] == "local":
            local_rows.append((relative.parts[1], files, size))
        else:
            change, branch, category = relative.parts
            named.setdefault(change, {}).setdefault(branch, []).append((category, files, size))

    order = {category: index for index, category in enumerate(CATEGORIES)}
    if local_rows:
        print("Local")
        for category, files, size in sorted(local_rows, key=lambda row: order[row[0]]):
            print(f"  {category:<9}  {format_files(files):>9}  {format_size(size):>10}")

    if named:
        if local_rows:
            print()
        print("Named")
        for change in sorted(named):
            print(f"  {change}")
            for branch in sorted(named[change]):
                print(f"    {branch}")
                categories = sorted(named[change][branch], key=lambda row: order[row[0]])
                for category, files, size in categories:
                    print(f"      {category:<9}  {format_files(files):>9}  {format_size(size):>10}")

    total_files = sum(files for _, files, _ in rows)
    total_size = sum(size for _, _, size in rows)
    print()
    print("Total")
    print(f"  {format_files(total_files)}  {format_size(total_size)}")


if __name__ == "__main__":
    main()
