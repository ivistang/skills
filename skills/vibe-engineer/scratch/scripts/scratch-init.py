#!/usr/bin/env python3
"""Initialize a worktree's local scratch directories."""

import argparse
import sys
from pathlib import Path


def directory_root(value: str) -> Path:
    path = Path(value).expanduser().resolve(strict=True)
    if not path.is_dir():
        raise ValueError(f"not a directory: {path}")
    return path


def ensure_gitignore(root: Path) -> bool:
    path = root / ".gitignore"
    if path.is_symlink():
        raise ValueError(f".gitignore must not be a symlink: {path}")
    try:
        content = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        content = ""
    covered = {".scratch", ".scratch/", "/.scratch", "/.scratch/"}
    if any(line.strip() in covered for line in content.splitlines()):
        return False
    with path.open("a", encoding="utf-8") as gitignore:
        if content and not content.endswith("\n"):
            gitignore.write("\n")
        gitignore.write(".scratch/\n")
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worktree", help="primary checkout, linked worktree, or plain directory")
    args = parser.parse_args()
    try:
        root = directory_root(args.worktree)
        added = ensure_gitignore(root)
        local = root / ".scratch" / "local"
        if local.resolve(strict=False) != local:
            raise ValueError(f"scratch local must not traverse symlinks: {local}")
        for category in ("tests", "artifacts", "tmp", "vibe"):
            (local / category).mkdir(parents=True, exist_ok=True)
    except (OSError, ValueError) as error:
        parser.exit(2, f"scratch-init: {error}\n")
    if added:
        print(
            f"warning: .scratch/ is missing from {root / '.gitignore'}; added it",
            file=sys.stderr,
        )
    print(root / ".scratch" / "local")


if __name__ == "__main__":
    main()
