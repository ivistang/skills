#!/usr/bin/env python3
"""Allocate shared implement/rework orchestration state in the project home progress area.

This script owns only two mechanical jobs: create the local orchestration
directory with a progress template, and allocate one stage-owned delegation
plus the path for its paired report. The orchestration directory lives under
progress/vibe/<effort-id>/orchestration in the project home (local process
records, gitignored in the home repo), resolved from the integration worktree
via the project home layout (`repos/<pair-name>/`, `worktrees/<pair-name>--<branch>/`) and
its vibe effort state. It does not dispatch agents, compute a
ticket graph, judge completion, write progress content, merge, commit, push,
or know any project quality-gate command.
"""

from __future__ import annotations

import argparse
import fcntl
import re
import subprocess
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
PROGRESS_ROOT = Path("progress/vibe")
REPOS_ROOT = Path("repos")
WORKTREES_ROOT = Path("worktrees")
STAGES = ("implement", "rework")
ROLES = {
    "implementer": ("IMPLEMENTER.md", "implementer"),
    "merger": ("MERGER.md", "merger"),
    "ticket-reviewer": ("TICKET-REVIEWER.md", "review-ticket"),
    "final-reviewer": ("FINAL-REVIEWER.md", "review-final"),
}
FINAL_ITEMS_BY_STAGE = {
    "implement": ("initial", "cursor"),
    "rework": ("incremental",),
}

PROGRESS = """# Orchestration progress

Coordinator-only scheduling state. Link to durable ticket comments; do not copy them.

- Change or task:
- Integration worktree:
- Integration branch:
- Change base SHA:
- Concurrency cap:
- Ticket frontier:
- Active dispatches:
- Reviewed / merged SHAs:
- Final-review SHA:
- Cursor-review SHA:
- Rework round:
- User-confirmation state:
- Red owners:
- Next action:

## Dispatch log

| Attempt | Stage | Role | Item | Delegation | Report | Reviewed SHA | Merged SHA | State |
|---|---|---|---|---|---|---|---|---|

## Rework round ledger

| Item | Restated requirement | Disposition | Owner | Evidence | State |
|---|---|---|---|---|---|

## Reds

| Red | Introduced by this scope? | Owner | Evidence | State |
|---|---|---|---|---|
"""

DELEGATION = """# Delegation: {role} — {item} (attempt {attempt})

- Stage: {stage}
- Role manual (absolute): {role_manual}
- Progress (absolute): {progress}
- Report (absolute): {report}

## Item

{item}

## Worktree and branch

## Base and HEAD

## Contract pointers

## Repository operations

## Scope pointers

## Restated requirement

## Verification duties

## Completion criteria
"""


class Refused(Exception):
    pass


def slash(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "-", value).strip("-")


def require_git_root() -> Path:
    proc = subprocess.run(["git", "rev-parse", "--show-toplevel"], text=True, capture_output=True)
    if proc.returncode != 0:
        raise Refused("run from the root of a Git worktree")
    top = Path(proc.stdout.strip()).resolve()
    root = Path.cwd().resolve()
    if top != root:
        raise Refused(f"run from the Git worktree root ({top}), not a subdirectory")
    return root


def git_output(*args: str) -> str:
    proc = subprocess.run(["git", *args], text=True, capture_output=True)
    if proc.returncode != 0:
        raise Refused(proc.stderr.strip() or proc.stdout.strip() or "git failed")
    return proc.stdout.strip()


def project_home() -> Path:
    cwd = Path.cwd().resolve()
    for candidate in (cwd, *cwd.parents):
        if (
            (candidate / "changes").is_dir()
            and (candidate / "specs").is_dir()
            and (candidate / REPOS_ROOT).is_dir()
        ):
            return candidate
    raise Refused(
        "cannot locate the project home (changes/, specs/, and repos/ required) from the "
        "current directory; run inside the project home or one of its code worktrees"
    )


def load_repos(home: Path) -> list[dict]:
    root = home / REPOS_ROOT
    result: list[dict] = []
    for path in sorted(root.iterdir(), key=lambda item: item.name):
        if path.is_dir() and (path / ".git").exists():
            name = path.name
            result.append(
                {
                    "name": name,
                    "repo": path.resolve(),
                    "worktrees": (home / WORKTREES_ROOT).resolve(),
                }
            )
    if not result:
        raise Refused(f"no repository checkouts found under {root} (expected repos/<pair-name>/)")
    return result


def require_repo(home: Path, repos: list[dict]) -> dict:
    cwd = Path.cwd().resolve()
    for repo in repos:
        root = repo["repo"]
        if cwd == root or root in cwd.parents:
            return repo
    worktrees_root = (home / WORKTREES_ROOT).resolve()
    if cwd == worktrees_root or worktrees_root in cwd.parents:
        relative = cwd.relative_to(worktrees_root)
        dirname = relative.parts[0] if relative.parts else ""
        matches = [repo for repo in repos if dirname.startswith(f'{repo["name"]}--')]
        if matches:
            return max(matches, key=lambda repo: len(repo["name"]))
    raise Refused(
        "current Git worktree is not under a known repository checkout or worktrees root "
        f"(expected repos/<pair-name>/ or worktrees/<pair-name>--<branch>/ under {home})"
    )


def current_change() -> str:
    branch = git_output("rev-parse", "--abbrev-ref", "HEAD")
    if branch.startswith("change/"):
        change = branch[len("change/") :]
        if change:
            return change
    raise Refused(
        "cannot infer the change from the current branch; pass --effort <effort-id> explicitly"
    )


def state_change(state_path: Path) -> str | None:
    try:
        text = state_path.read_text(encoding="utf-8")
    except OSError:
        return None
    match = re.search(r"(?m)^change:\s*(\S+)\s*$", text)
    return match.group(1) if match else None


def resolve_effort(home: Path, explicit: str | None) -> str:
    root = home / PROGRESS_ROOT
    if explicit:
        effort = explicit.strip()
        if not effort or "/" in effort or effort in {".", ".."}:
            raise Refused(f"invalid --effort: {explicit!r}")
        return effort
    if not root.is_dir():
        raise Refused(f"missing {PROGRESS_ROOT} in the project home {home}")
    change = current_change()
    matches = sorted(
        path.parent.name
        for path in root.glob("*/state.md")
        if state_change(path) == change
    )
    if len(matches) == 1:
        return matches[0]
    if not matches:
        raise Refused(
            f"no vibe effort state found for change {change!r} under {PROGRESS_ROOT}; "
            "create the effort through vibe-mode first or pass --effort <effort-id>"
        )
    raise Refused(
        f"multiple vibe efforts match change {change!r}: {', '.join(matches)}; "
        "pass --effort <effort-id>"
    )


def orchestration_base(args: argparse.Namespace) -> Path:
    home = project_home()
    require_repo(home, load_repos(home))
    effort = resolve_effort(home, getattr(args, "effort", None))
    return home / PROGRESS_ROOT / effort / "orchestration"


def init(args: argparse.Namespace) -> int:
    require_git_root()
    base = orchestration_base(args)
    progress = base / "progress.md"
    if progress.exists():
        raise Refused(f"refusing to overwrite existing {progress}")
    for stage in STAGES:
        (base / stage / "delegations").mkdir(parents=True, exist_ok=True)
        (base / stage / "reports").mkdir(parents=True, exist_ok=True)
    progress.write_text(PROGRESS, encoding="utf-8")
    print(f"init: created {progress}")
    return 0


def delegate(args: argparse.Namespace) -> int:
    require_git_root()
    base = orchestration_base(args)
    progress = base / "progress.md"
    if not progress.is_file():
        raise Refused(f"missing {progress}; run init in the integration worktree first")

    role_file, prefix = ROLES[args.role]
    item = args.item.strip()
    if not item:
        raise Refused("--item must not be empty")
    if args.role == "final-reviewer" and item not in FINAL_ITEMS_BY_STAGE[args.stage]:
        allowed = ", ".join(FINAL_ITEMS_BY_STAGE[args.stage])
        raise Refused(f"{args.stage} final-reviewer --item must be one of: {allowed}")

    slug = slash(item)
    if not slug or slug in {".", ".."}:
        raise Refused(f"cannot derive a safe file name from --item {item!r}")

    stage_base = base / args.stage
    delegations = stage_base / "delegations"
    reports = stage_base / "reports"
    delegations.mkdir(parents=True, exist_ok=True)
    reports.mkdir(parents=True, exist_ok=True)

    stem = f"{prefix}-{slug}"
    pattern = re.compile(rf"^{re.escape(stem)}-a(\d+)\.md$")
    delegation_dirs = [base / stage / "delegations" for stage in STAGES]
    delegation_dirs.append(base / "delegations")  # Preserve attempt numbers from the pre-stage layout.
    role_manual = (SKILL_DIR / "reference" / role_file).resolve()
    if not role_manual.is_file():
        raise Refused(f"missing role manual {role_manual}")

    # Serialize allocation across stage directories so concurrent delegations
    # cannot reuse a global attempt or overwrite each other's handoff.
    with (base / ".delegate.lock").open("a+", encoding="utf-8") as allocation_lock:
        fcntl.flock(allocation_lock, fcntl.LOCK_EX)
        attempts = [
            int(match.group(1))
            for directory in delegation_dirs
            if directory.is_dir()
            for path in directory.iterdir()
            if (match := pattern.match(path.name))
        ]
        attempt = max(attempts, default=0) + 1

        delegation = delegations / f"{stem}-a{attempt}.md"
        report = reports / f"{stem}-a{attempt}-report.md"
        try:
            with delegation.open("x", encoding="utf-8") as delegation_file:
                delegation_file.write(
                    DELEGATION.format(
                        role=args.role,
                        item=item,
                        attempt=attempt,
                        stage=args.stage,
                        role_manual=role_manual,
                        progress=progress.resolve(),
                        report=report.resolve(),
                    )
                )
        except FileExistsError as exc:
            raise Refused(f"delegation allocation collision at {delegation}; retry") from exc

    print(f"delegation: {delegation}")
    print(f"report: {report}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="orchestration.py",
        description=(
            "Create orchestration state and delegation skeletons under project home "
            "progress/vibe/<effort-id>/orchestration. Run from the root of an integration "
            "Git worktree under project home repos/<pair-name>/ or worktrees/<pair-name>--<branch>/."
        ),
    )
    sub = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")
    setup = sub.add_parser(
        "init",
        help="create progress.md and implement/rework delegation/report directories under the effort",
    )
    setup.add_argument("--effort", help="vibe effort id under progress/vibe (default: infer from integration branch and state)")
    setup.set_defaults(func=init)
    alloc = sub.add_parser("delegate", help="allocate the next attempt, create the delegation skeleton, and name the paired report path")
    alloc.add_argument("--stage", required=True, choices=STAGES)
    alloc.add_argument("--role", required=True, choices=sorted(ROLES))
    alloc.add_argument("--item", required=True, help="ticket number, task, or final-review kind")
    alloc.add_argument("--effort", help="vibe effort id under progress/vibe (default: infer from integration branch and state)")
    alloc.set_defaults(func=delegate)
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except Refused as exc:
        print(f"orchestration: error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
