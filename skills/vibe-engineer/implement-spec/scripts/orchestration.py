#!/usr/bin/env python3
"""Allocate per-round orchestration state in the project home progress area.

This script owns two mechanical jobs: create the local orchestration progress
panel for one round, and allocate one round-owned delegation plus the path for
its paired report. Progress panels, delegations, and reports live under
progress/vibe/<effort-id>/orchestration-round-<NN>/ in the project home (local
process records, gitignored in the home repo). The current round comes from
Vibe Mode's state.md. The project home is discovered upward from `.vibe/config.toml`;
repository membership uses the pair layout (`repos/<repo-name>/`) and
configured worktree root. Attempt numbers are allocated across every round
directory so a (role, item) stem never reuses an attempt. The progress panel
reads the effort concurrency budget from state.md. Delegations embed
pair-specific role instructions from `.vibe/role-instructions/<repo-name>/`.
The script prints only the delegation and report paths; it does not dispatch
agents, compute a ticket graph, judge completion, write progress content,
merge, commit, push, or know any project quality-gate command.
"""

from __future__ import annotations

import argparse
import fcntl
import re
import subprocess
import sys
import tomllib
from pathlib import Path

sys.dont_write_bytecode = True

SKILL_DIR = Path(__file__).resolve().parent.parent
PROGRESS_ROOT = Path("progress/vibe")
REPOS_ROOT = Path("repos")
ROLE_INSTRUCTIONS_ROOT = Path(".vibe/role-instructions")
DEFAULT_WORKTREE_ROOT = "repos/.worktrees"
ROLES = {
    "implementer": ("IMPLEMENTER.md", "implementer"),
    "merger": ("MERGER.md", "merger"),
    "ticket-reviewer": ("TICKET-REVIEWER.md", "review-ticket"),
    "final-reviewer": ("FINAL-REVIEWER.md", "review-final"),
}
DEFAULT_MAX_PARALLEL_AGENTS = 3
MANUAL_SECTIONS = (
    "Worktree and branch",
    "Base and HEAD",
    "Contract pointers",
    "Lesson pointers",
    "Repository operations",
    "Scope pointers",
    "Restated requirement",
    "Verification duties",
    "Completion criteria",
)

PROGRESS = """# Orchestration progress

Coordinator-only scheduling state. Link to durable ticket comments; do not copy them.

- Change or task:
- Integration worktree:
- Integration branch:
- Change base SHA:
- Concurrency budget: {concurrency_cap}
- Current round:
- Round coordination ticket:
- Ticket frontier:
- Active dispatches:
- Reviewed / merged SHAs:
- Final-review SHA:
- User-confirmation state:
- Red owners:
- Next action:

## Dispatch log

| Attempt | Round | Role | Item | Delegation | Report | Reviewed SHA | Merged SHA | State |
|---|---|---|---|---|---|---|---|---|

## Round work items

| Item | Contract pointer | Owner | Evidence | State |
|---|---|---|---|---|

## Reds

| Red | Introduced by this scope? | Owner | Evidence | State |
|---|---|---|---|---|
"""

DELEGATION = """# Delegation: {role} — {item} (attempt {attempt})

- Round: {round}
- Role manual: {role_manual}
- Progress: {progress}
- Report: {report}

## Item

{item}

{manual_sections}
## Custom instructions

{custom_instructions}
"""


class Refused(Exception):
    pass


def slash(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "-", value).strip("-")


def state_max_parallel_agents(state_path: Path) -> int:
    try:
        text = state_path.read_text(encoding="utf-8")
    except OSError:
        return DEFAULT_MAX_PARALLEL_AGENTS
    match = re.search(r"(?m)^max_parallel_agents:\s*([0-9]+)\s*$", text)
    if match is None:
        return DEFAULT_MAX_PARALLEL_AGENTS
    value = int(match.group(1))
    return value if value > 0 else DEFAULT_MAX_PARALLEL_AGENTS


def state_round(state_path: Path) -> int:
    try:
        text = state_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise Refused(f"cannot read {state_path}") from exc
    match = re.search(r"(?m)^round:\s*([0-9]+)\s*$", text)
    if match is None:
        raise Refused(f"missing round in {state_path}; record the round in Vibe Mode's state.md")
    return int(match.group(1))


def render_custom_instructions(home: Path, pair_name: str, role_file: str) -> str:
    instruction_path = home / ROLE_INSTRUCTIONS_ROOT / pair_name / role_file
    instruction_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        instruction_path.touch(exist_ok=False)
    except FileExistsError:
        pass
    text = instruction_path.read_text(encoding="utf-8").strip()
    return f"### {role_file}\n\n{text}" if text else "(none)"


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
        if (candidate / ".vibe" / "config.toml").is_file():
            return candidate
    raise Refused(
        "cannot locate the project home: .vibe/config.toml not found in "
        f"{cwd} or any parent directory"
    )


def load_repos(home: Path) -> list[dict]:
    root = home / REPOS_ROOT
    result: list[dict] = []
    for path in sorted(root.iterdir(), key=lambda item: item.name):
        if path.is_dir() and not path.name.startswith(".") and (path / ".git").exists():
            result.append({"name": path.name, "repo": path.resolve()})
    if not result:
        raise Refused(f"no repository checkouts found under {root} (expected repos/<repo-name>/)")
    return result


def configured_worktree_root(home: Path) -> Path:
    fallback = (home / DEFAULT_WORKTREE_ROOT).resolve()
    config_path = home / ".vibe" / "config.toml"
    if not config_path.is_file():
        return fallback
    try:
        data = tomllib.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError):
        return fallback
    section = data.get("worktree") if isinstance(data, dict) else None
    value = section.get("root") if isinstance(section, dict) else None
    if not isinstance(value, str) or not value.strip():
        return fallback
    root = Path(value)
    if root.is_absolute() or ".." in root.parts:
        return fallback
    return (home / root).resolve()


def require_repo(home: Path, repos: list[dict]) -> dict:
    cwd = Path.cwd().resolve()
    for repo in repos:
        root = repo["repo"]
        if cwd == root or root in cwd.parents:
            return repo
    worktrees_root = configured_worktree_root(home)
    if cwd == worktrees_root or worktrees_root in cwd.parents:
        relative = cwd.relative_to(worktrees_root)
        dirname = relative.parts[0] if relative.parts else ""
        matches = [repo for repo in repos if dirname.startswith(f'{repo["name"]}--')]
        if matches:
            return max(matches, key=lambda repo: len(repo["name"]))
    raise Refused(
        "current Git worktree does not belong to a repository pair under "
        f"{home / REPOS_ROOT}/<repo-name>/ or the configured worktree root {worktrees_root}; "
        "check .vibe/config.toml [worktree] root"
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


def round_dir_name(number: int) -> str:
    return f"orchestration-round-{number:02d}"


def effort_root_dir(args: argparse.Namespace, home: Path) -> Path:
    effort = resolve_effort(home, getattr(args, "effort", None))
    return home / PROGRESS_ROOT / effort


def attempt_dirs(effort_root: Path) -> list[Path]:
    dirs: list[Path] = []
    if effort_root.is_dir():
        for path in sorted(effort_root.iterdir(), key=lambda item: item.name):
            if path.is_dir() and re.fullmatch(r"orchestration-round-\d{2,}", path.name):
                dirs.append(path / "delegations")
    return dirs


def init(args: argparse.Namespace) -> int:
    require_git_root()
    home = project_home()
    require_repo(home, load_repos(home))
    effort_root = effort_root_dir(args, home)
    state_path = effort_root / "state.md"
    number = state_round(state_path)
    round_base = effort_root / round_dir_name(number)
    progress = round_base / "progress.md"
    if progress.exists():
        raise Refused(f"refusing to overwrite existing {progress}")
    budget = state_max_parallel_agents(state_path)
    round_base.mkdir(parents=True, exist_ok=True)
    progress.write_text(
        PROGRESS.format(concurrency_cap=f"{budget} (from state.md)"),
        encoding="utf-8",
    )
    print(f"init: created {progress}")
    return 0


def delegate(args: argparse.Namespace) -> int:
    require_git_root()
    home = project_home()
    repo = require_repo(home, load_repos(home))
    effort_root = effort_root_dir(args, home)
    state_path = effort_root / "state.md"
    number = state_round(state_path)
    round_base = effort_root / round_dir_name(number)
    progress = round_base / "progress.md"
    if not progress.is_file():
        raise Refused(
            f"missing {progress}; run init in the integration worktree first"
        )

    role_file, prefix = ROLES[args.role]
    if args.role == "final-reviewer":
        if args.item is not None:
            raise Refused("final-reviewer takes no --item")
        item = "round final review"
        stem = prefix
    else:
        item = (args.item or "").strip()
        if not item:
            raise Refused("--item is required for this role")
        slug = slash(item)
        if not slug or slug in {".", ".."}:
            raise Refused(f"cannot derive a safe file name from --item {item!r}")
        stem = f"{prefix}-{slug}"

    delegations = round_base / "delegations"
    reports = round_base / "reports"
    delegations.mkdir(parents=True, exist_ok=True)
    reports.mkdir(parents=True, exist_ok=True)

    pattern = re.compile(rf"^{re.escape(stem)}-a(\d+)\.md$")
    delegation_dirs = attempt_dirs(effort_root)
    role_manual = (SKILL_DIR / "reference" / role_file).resolve()
    if not role_manual.is_file():
        raise Refused(f"missing role manual {role_manual}")

    custom_instructions = render_custom_instructions(home, repo["name"], role_file)
    manual_sections = "\n".join(f"## {section}\n" for section in MANUAL_SECTIONS)

    # Serialize allocation across every round directory so concurrent
    # delegations cannot reuse a global attempt or overwrite each other's handoff.
    with (effort_root / ".orchestration.lock").open("a+", encoding="utf-8") as allocation_lock:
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
                        round=number,
                        role_manual=role_manual,
                        progress=progress.resolve(),
                        report=report.resolve(),
                        manual_sections=manual_sections,
                        custom_instructions=custom_instructions,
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
            "Create per-round orchestration state and delegation skeletons under project home "
            "progress/vibe/<effort-id>/orchestration-round-<NN>/. Run from the root of an "
            "integration Git worktree belonging to a project home repository pair under "
            "repos/<repo-name>/; worktree membership is resolved from the configured worktree root."
        ),
    )
    sub = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")
    setup = sub.add_parser(
        "init",
        help=(
            "create the current round's orchestration-round-<NN>/progress.md with the "
            "concurrency budget read from state.md"
        ),
    )
    setup.add_argument(
        "--effort",
        help="vibe effort id under progress/vibe (default: infer from integration branch and state)",
    )
    setup.set_defaults(func=init)
    alloc = sub.add_parser(
        "delegate",
        help=(
            "allocate the next attempt for the current round, generate the delegation template "
            "with pair-specific role instructions from .vibe/role-instructions/<repo-name>/, "
            "and name the paired report path"
        ),
    )
    alloc.add_argument("--role", required=True, choices=sorted(ROLES))
    alloc.add_argument(
        "--item",
        help="ticket id for implementer, ticket-reviewer, or merger; omit for final-reviewer",
    )
    alloc.add_argument(
        "--effort",
        help="vibe effort id under progress/vibe (default: infer from integration branch and state)",
    )
    alloc.set_defaults(func=delegate)
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except Refused as exc:
        print(f"orchestration: error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
