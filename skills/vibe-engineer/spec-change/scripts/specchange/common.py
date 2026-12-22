"""Shared helpers for the spec-change command groups.

All paths resolve against the project home root, discovered by searching
upward from the working directory for `.vibe/config.toml`.
"""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

try:
    import yaml
except ImportError:
    raise SystemExit(
        "spec-change: PyYAML is required; install it for this python3 "
        "(for example `python3 -m pip install pyyaml`)"
    )


def discover_root() -> Path | None:
    """Find the project home by searching upward for `.vibe/config.toml`."""
    cwd = Path.cwd().resolve()
    for candidate in (cwd, *cwd.parents):
        if (candidate / ".vibe" / "config.toml").is_file():
            return candidate
    return None


DISCOVERED = discover_root()
if DISCOVERED is not None:
    os.chdir(DISCOVERED)

REPO = Path.cwd()
CHANGES = Path("changes")
SPECS = Path("specs")
DOMAINS = Path("domains")
REPOS_ROOT = Path("repos")

SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
FRONTMATTER = re.compile(r"\A---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)", re.S)
COMMIT_SHA = re.compile(r"^[0-9a-f]{7,40}$")
UPDATED_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SOURCE_LINE = re.compile(r"(?mi)^[ \t]*Source[ \t]*:[ \t]*(.*?)[ \t]*$")
SOURCE_VALUE = re.compile(r"^#[1-9][0-9]*$")


class Fail(Exception):
    """A user-facing failure."""


class FrontmatterLoader(yaml.BaseLoader):
    """Load frontmatter scalars as strings and reject duplicate keys."""

    def construct_mapping(self, node: yaml.Node, deep: bool = False) -> dict[str, object]:
        if not isinstance(node, yaml.MappingNode):
            raise yaml.constructor.ConstructorError(
                None, None, f"expected a mapping, got {node.id}", node.start_mark
            )
        mapping: dict[str, object] = {}
        for key_node, value_node in node.value:
            key = self.construct_object(key_node, deep=deep)
            if not isinstance(key, str):
                raise yaml.constructor.ConstructorError(
                    None, None, "frontmatter keys must be strings", key_node.start_mark
                )
            if key in mapping:
                raise yaml.constructor.ConstructorError(
                    None, None, f"duplicate key {key!r}", key_node.start_mark
                )
            mapping[key] = self.construct_object(value_node, deep=deep)
        return mapping


def yaml_error_text(error: yaml.YAMLError) -> str:
    problem = getattr(error, "problem", None) or str(error).strip().splitlines()[0]
    mark = getattr(error, "problem_mark", None)
    if mark is not None:
        return f"{problem} (line {mark.line + 1}, column {mark.column + 1})"
    return problem


def parse_frontmatter(text: str, label: str) -> dict[str, object] | None:
    match = FRONTMATTER.match(text)
    if match is None:
        if text.lstrip().startswith("---"):
            raise Fail(f"{label}: unclosed frontmatter block (missing closing ---)")
        return None
    try:
        data = yaml.load(match.group(1), Loader=FrontmatterLoader)
    except yaml.YAMLError as error:
        raise Fail(f"{label}: invalid frontmatter: {yaml_error_text(error)}") from error
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise Fail(f"{label}: frontmatter must be a mapping")
    return data


def frontmatter_flag(fields: dict[str, object] | None, key: str) -> bool:
    if not fields:
        return False
    value = fields.get(key)
    return isinstance(value, str) and value.strip().lower() == "true"


def design_frontmatter(design: Path) -> dict[str, object] | None:
    try:
        text = design.read_text(encoding="utf-8")
    except OSError:
        return None
    try:
        return parse_frontmatter(text, rel(design))
    except Fail:
        return None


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
    root_dir = (REPO / REPOS_ROOT).resolve()
    if not root_dir.is_dir():
        raise Fail(f"missing {REPOS_ROOT}/ in the project home root")
    result: list[dict] = []
    for path in sorted(root_dir.iterdir(), key=lambda item: item.name):
        if path.is_dir() and not path.name.startswith(".") and (path / ".git").exists():
            result.append({"name": path.name, "repo": path.resolve()})
    if not result:
        raise Fail(
            f"no repository checkouts found under {REPOS_ROOT}/ "
            "(expected repos/<repo-name>/)"
        )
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


def rel(path: Path) -> str:
    try:
        return path.resolve().relative_to(REPO.resolve()).as_posix()
    except ValueError as exc:
        raise Fail(f"path escapes the repository: {path}") from exc


def root(
    extra_paths: tuple[Path, ...] = (), require_repos: bool = True
) -> None:
    if DISCOVERED is None:
        raise Fail(
            "cannot locate the project home: .vibe/config.toml not found in "
            f"{Path.cwd()} or any parent directory"
        )
    if Path(git("rev-parse", "--show-toplevel").strip()).resolve() != REPO.resolve():
        raise Fail("project home is not a Git repository root")
    if require_repos:
        repos()
    for path in (CHANGES, SPECS, *extra_paths):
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
    root_dir = cdir / "exploration"
    if not root_dir.is_dir():
        return []
    return sorted(path for path in root_dir.glob("*.md") if path.is_file())


def staged() -> list[str]:
    return [
        path
        for path in git("diff", "--cached", "--name-only", "-z").split("\0")
        if path
    ]


def within(path: str, roots: list[str]) -> bool:
    return any(
        path == root_path or path.startswith(root_path.rstrip("/") + "/")
        for root_path in roots
    )


def readback() -> None:
    print("HEAD:", git("rev-parse", "HEAD").strip())
    print(git("show", "--no-color", "--stat", "--oneline", "-1").rstrip())
    status = git("status", "--porcelain")
    print("status:", "clean" if not status.strip() else "\n" + status.rstrip())


def design_is_draft(design: Path) -> bool:
    return frontmatter_flag(design_frontmatter(design), "draft")


def proposal_source(cdir: Path) -> str:
    proposal = cdir / "proposal.md"
    if not proposal.is_file():
        return "none"
    matches = SOURCE_LINE.findall(proposal.read_text(encoding="utf-8"))
    if not matches:
        return "none"
    if len(matches) > 1:
        raise Fail(f"{rel(proposal)}: multiple Source lines; keep one")
    value = matches[0].strip()
    if value.lower() == "none":
        return "none"
    if SOURCE_VALUE.fullmatch(value):
        return value
    raise Fail(
        f"{rel(proposal)}: invalid Source value '{value}'; "
        "expected none or #<positive issue number>"
    )
