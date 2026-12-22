#!/usr/bin/env python3
"""Track vibe-mode workflow efforts and compute change-dependency frontier guidance."""

import argparse
import fcntl
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import time
import tomllib
import urllib.error
import urllib.request
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date, datetime, timezone
from pathlib import Path
from typing import NoReturn

sys.dont_write_bytecode = True

try:
    import yaml
except ImportError:
    raise SystemExit(
        "vibe_state: PyYAML is required; install it for this python3 "
        "(for example `python3 -m pip install pyyaml`)"
    )

CHANGES = Path("changes")
ARCHIVE = CHANGES / "archive"
REPOS_ROOT = Path("repos")
STATE_ROOT = Path("progress/vibe")
STAGES = ("change", "implement", "integrating", "retro", "done")
PRE_IMPLEMENT = {"change"}
STATUSES = ("active", "paused", "interrupted", "blocked", "done")
CANDIDATE_DISPOSITIONS = ("pending", "current", "deferred", "wontfix")
CANDIDATE_OUTCOMES = ("current", "deferred", "wontfix")
CANDIDATE_CATEGORIES = ("none", "bug", "enhancement")
CANDIDATE_FIELDS = (
    "id",
    "disposition",
    "category",
    "summary",
    "evidence",
    "reason",
    "impact",
    "exit",
    "blocked_by",
)
CANDIDATE_SUMMARY_LIMIT = 240
STAGE_REFERENCE = {
    "change": "reference/SPEC-INTERVIEW.md",
    "implement": "reference/IMPLEMENT.md",
    "integrating": "reference/INTEGRATING.md",
    "retro": "reference/RETRO.md",
    "done": "none",
}
LEGACY_STAGES = {
    "explore": "change",
    "propose": "change",
    "after-merged": "integrating",
    "tickets": "implement",
    "rework": "implement",
}
LEGACY_ROUNDS = {"tickets": "0", "rework": "1"}
CHANGE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
CHANGE_SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
HEADING = re.compile(r"^##\s+(.+?)\s*$", re.MULTILINE)
FRONTMATTER = re.compile(r"\A---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)", re.S)
CANDIDATE_ID = re.compile(r"c[1-9][0-9]*")
ROUND_TEXT = re.compile(r"[0-9]+")
ROUND_TICKET = re.compile(r"^spec--implement-(0|[1-9][0-9]*)(?:\.md)?$")
EXIT_PATTERNS = (
    re.compile(r"issue:#[1-9][0-9]*"),
    re.compile(r"ticket:[A-Za-z0-9][A-Za-z0-9._-]*"),
    re.compile(r"idea:[A-Za-z0-9][A-Za-z0-9._/-]*"),
    re.compile(r"out-of-scope:[A-Za-z0-9][A-Za-z0-9._/-]*"),
)
KNOWN_EVENTS = (
    "user-decision-required",
    "round-ready-for-review",
    "implementation-interrupted",
    "post-merge-attention-required",
)
WAITING_EVENTS = ("none", *KNOWN_EVENTS)
DEFAULT_MAX_PARALLEL_AGENTS = 3
DEFAULT_WORKTREE_ROOT = "repos/.worktrees"
DEFAULT_TIMEOUT_SECONDS = 5
MAX_ATTEMPTS = 3
RETRY_DELAY_SECONDS = 0.1
SHOW_HISTORY_LIMIT = 5
POINTER_LINE = re.compile(r"^\s*-\s+([^:]+?)\s*:\s*(.*?)\s*$")


class ConfigError(Exception):
    """A clear, user-facing project-home configuration error."""


def _table(data: dict, name: str) -> dict:
    if name not in data:
        return {}
    value = data[name]
    if not isinstance(value, dict):
        raise ConfigError(f"config section [{name}] must be a table")
    return value


def _positive_int(value: object, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ConfigError(f"{name} must be a positive integer")
    return value


def _positive_number(value: object, name: str) -> int | float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value <= 0:
        raise ConfigError(f"{name} must be a positive number")
    return value


def _string(value: object, name: str) -> str:
    if not isinstance(value, str):
        raise ConfigError(f"{name} must be a string")
    if "\n" in value or "\r" in value:
        raise ConfigError(f"{name} must be a single line")
    return value


def load_config(home: Path) -> dict:
    """Load project-home config and apply defaults."""
    config_path = home / ".vibe" / "config.toml"
    try:
        data = tomllib.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise ConfigError(f"cannot parse {config_path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ConfigError(f"{config_path}: expected a TOML table")

    worktree = _table(data, "worktree")
    implement = _table(data, "implement")
    webhook = _table(data, "webhook")
    worktree_root = _string(
        worktree.get("root", DEFAULT_WORKTREE_ROOT), "worktree.root"
    ).strip()
    if not worktree_root or Path(worktree_root).is_absolute() or ".." in Path(worktree_root).parts:
        raise ConfigError("worktree.root must be a non-empty relative path inside the project home")
    budget = _positive_int(
        implement.get("default_max_parallel_agents", DEFAULT_MAX_PARALLEL_AGENTS),
        "implement.default_max_parallel_agents",
    )
    url = _string(webhook.get("url", ""), "webhook.url")
    token = _string(webhook.get("token", ""), "webhook.token")
    timeout = _positive_number(
        webhook.get("timeout_seconds", DEFAULT_TIMEOUT_SECONDS),
        "webhook.timeout_seconds",
    )
    events_raw = webhook.get("enabled_events", list(KNOWN_EVENTS))
    if not isinstance(events_raw, list) or any(
        not isinstance(item, str) for item in events_raw
    ):
        raise ConfigError("webhook.enabled_events must be a list of event strings")
    unknown = [item for item in events_raw if item not in KNOWN_EVENTS]
    if unknown:
        raise ConfigError(
            "webhook.enabled_events contains unknown event(s): " + ", ".join(unknown)
        )
    events: list[str] = []
    for item in events_raw:
        if item not in events:
            events.append(item)
    return {
        "worktree": {"root": worktree_root},
        "implement": {"default_max_parallel_agents": budget},
        "webhook": {
            "url": url,
            "token": token,
            "timeout_seconds": timeout,
            "enabled_events": events,
        },
    }


def default_max_parallel_agents(home: Path) -> int:
    return load_config(home)["implement"]["default_max_parallel_agents"]


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def validate_event(event: str) -> str:
    if event not in KNOWN_EVENTS:
        raise ConfigError(f"unknown webhook event {event!r}; known events: {', '.join(KNOWN_EVENTS)}")
    return event


def build_payload(event: str, context: dict) -> dict:
    """Build a stable webhook payload without secrets or document bodies."""
    validate_event(event)
    pointers = context.get("pointers")
    if not isinstance(pointers, dict):
        pointers = {}
    payload = {
        "event_id": secrets.token_hex(16),
        "event": event,
        "occurred_at": utc_now_iso(),
        "effort": context.get("effort"),
        "change": context.get("change"),
        "repo": context.get("repo"),
        "stage": context.get("stage"),
        "round": context.get("round"),
        "pointers": dict(pointers),
    }
    for key in (
        "from_stage",
        "to_stage",
        "head",
        "pr",
        "run",
        "interruption_reason",
    ):
        value = context.get(key)
        if value is not None and value != "":
            payload[key] = value
    return payload


def _single_line(text: str, limit: int = 240) -> str:
    cleaned = " ".join(str(text).split())
    if len(cleaned) > limit:
        return cleaned[: limit - 3] + "..."
    return cleaned


def deliver(home: Path, payload: dict) -> tuple[str, str]:
    """POST one JSON payload, returning (status, detail) without raising."""
    event = payload.get("event")
    if not isinstance(event, str) or event not in KNOWN_EVENTS:
        return ("failed", "payload has an unknown event")
    try:
        config = load_config(home)
    except ConfigError as exc:
        return ("failed", f"config error: {_single_line(str(exc))}")
    webhook = config["webhook"]
    if event not in webhook["enabled_events"]:
        return ("disabled", "event not enabled")
    url = webhook["url"].strip()
    if not url:
        return ("unconfigured", "webhook url is not configured")
    token = webhook["token"]
    timeout = webhook["timeout_seconds"]
    try:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    except (TypeError, ValueError):
        return ("failed", "payload is not JSON serializable")
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    last_detail = "request failed"
    attempts_used = 0
    for attempt in range(1, MAX_ATTEMPTS + 1):
        attempts_used = attempt
        request = urllib.request.Request(url, data=body, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                code = getattr(response, "status", None) or response.getcode()
                if isinstance(code, int) and 200 <= code < 300:
                    return ("sent", f"HTTP {code}")
                last_detail = f"HTTP {code}"
        except urllib.error.HTTPError as exc:
            code = exc.code
            last_detail = f"HTTP {code}"
            try:
                exc.close()
            except Exception:
                pass
            if code < 500 and code != 429:
                break
        except urllib.error.URLError as exc:
            reason = exc.reason
            if isinstance(reason, TimeoutError):
                last_detail = f"timeout after {timeout}s"
            else:
                last_detail = f"network error ({type(reason).__name__})"
        except TimeoutError:
            last_detail = f"timeout after {timeout}s"
        except Exception as exc:  # noqa: BLE001 - delivery must not raise
            last_detail = f"request error ({type(exc).__name__})"
        if attempt < MAX_ATTEMPTS:
            time.sleep(RETRY_DELAY_SECONDS)
    return ("failed", f"{last_detail} after {attempts_used} attempt(s)")


def fail(message: str) -> NoReturn:
    raise SystemExit(f"vibe_state: {message}")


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


def yaml_scalar(value: str) -> str:
    dumped = yaml.safe_dump(value, allow_unicode=True, width=1_000_000)
    if dumped.endswith("\n...\n"):
        dumped = dumped[:-5]
    return dumped.rstrip("\n")


def parse_frontmatter_block(block: str, label: str) -> dict[str, str]:
    try:
        data = yaml.load(block, Loader=FrontmatterLoader)
    except yaml.YAMLError as error:
        fail(f"{label}: invalid frontmatter: {yaml_error_text(error)}")
    if data is None:
        return {}
    if not isinstance(data, dict):
        fail(f"{label}: frontmatter must be a mapping")
    fields: dict[str, str] = {}
    for key, value in data.items():
        if not isinstance(key, str) or not isinstance(value, str):
            fail(f"{label}: frontmatter field {key!r} must be a string")
        fields[key] = value.strip()
    return fields


def atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.tmp")
    temporary.write_text(text, encoding="utf-8")
    os.replace(temporary, path)


def git(*args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(["git", *args], capture_output=True, text=True)
    if check and result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip() or "git failed"
        fail(" ".join(args) + f": {detail}")
    return result


def project_home() -> Path:
    cwd = Path.cwd().resolve()
    for candidate in (cwd, *cwd.parents):
        if (candidate / ".vibe" / "config.toml").is_file():
            root = candidate
            break
    else:
        fail(
            "cannot locate the project home: .vibe/config.toml not found in "
            f"{cwd} or any parent directory"
        )
    if not (root / REPOS_ROOT).is_dir() or not (root / CHANGES).is_dir():
        fail(f"invalid project home {root} ({REPOS_ROOT}/ and {CHANGES}/ required)")
    os.chdir(root)
    git_root = Path(git("rev-parse", "--show-toplevel").stdout.strip()).resolve()
    if git_root != root:
        fail(f"project home is not a Git repository root: {root}")
    return root


def valid_change(name: str) -> str:
    if not CHANGE_NAME.match(name):
        fail(f"invalid change name: {name!r}")
    return name


def valid_effort(name: str) -> str:
    if not CHANGE_NAME.match(name):
        fail(f"invalid effort id: {name!r}")
    return name


def state_path(home: Path, effort: str) -> Path:
    return home / STATE_ROOT / effort / "state.md"


def retro_path(home: Path, effort: str) -> Path:
    return home / STATE_ROOT / effort / "retro.json"


def candidates_path(home: Path, effort: str) -> Path:
    return home / STATE_ROOT / effort / "candidates.md"


def hooks_log_path(home: Path, effort: str) -> Path:
    return home / STATE_ROOT / effort / "hooks.log"


def normalize_positive_int(value: str, label: str) -> str:
    text = str(value).strip()
    if not ROUND_TEXT.fullmatch(text) or int(text) <= 0:
        fail(f"{label} must be a positive integer, got {value!r}")
    return str(int(text))


def default_budget(home: Path) -> str:
    try:
        return str(default_max_parallel_agents(home))
    except ConfigError as error:
        fail(f"cannot read project home vibe config: {error}")


def parse_pointer_entries(body: str) -> list[tuple[str, str]]:
    block = section(body, "Pointers")
    if block is None:
        return []
    entries: list[tuple[str, str]] = []
    for raw_line in block.splitlines():
        line = raw_line.rstrip()
        if not line.strip() or line.strip() == "(none)":
            continue
        match = POINTER_LINE.match(line)
        if match:
            entries.append((match.group(1).strip(), match.group(2).strip()))
    return entries


def parse_pointers_dict(body: str) -> dict[str, str]:
    return {key: value for key, value in parse_pointer_entries(body)}


def history_entries(body: str) -> list[str]:
    block = section(body, "History")
    if block is None:
        return []
    return [line.rstrip() for line in block.splitlines() if line.strip()]


def last_hook_log_line(home: Path, effort: str) -> str | None:
    path = hooks_log_path(home, effort)
    if not path.is_file():
        return None
    try:
        lines = [line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    except OSError:
        return None
    return lines[-1] if lines else None


def emit_webhook(
    home: Path,
    effort: str,
    fields: dict[str, str],
    body: str,
    event: str,
    from_stage: str,
    to_stage: str,
    interruption_reason: str | None,
) -> None:
    pointers = parse_pointers_dict(body)
    lower_pointers = {key.lower(): value for key, value in pointers.items()}
    context: dict[str, object] = {
        "effort": effort,
        "change": fields.get("change"),
        "repo": home.name,
        "stage": fields.get("stage"),
        "round": fields.get("round"),
        "pointers": pointers,
        "from_stage": from_stage,
        "to_stage": to_stage,
    }
    if interruption_reason:
        context["interruption_reason"] = interruption_reason
    for key in ("head", "pr", "run"):
        if key in lower_pointers:
            context[key] = lower_pointers[key]
    payload = build_payload(event, context)
    try:
        status, detail = deliver(home, payload)
    except Exception as error:  # noqa: BLE001 - state is already written
        status, detail = "failed", f"delivery error ({type(error).__name__})"
    detail_line = " ".join(str(detail).split())
    timestamp = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    line = (
        f"{timestamp} event={event} event_id={payload['event_id']} "
        f"status={status} detail={detail_line}"
    )
    log_path = hooks_log_path(home, effort)
    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("a", encoding="utf-8") as handle:
            handle.write(line + "\n")
    except OSError as error:
        print(f"warning: cannot write {log_path}: {error}", file=sys.stderr)
    if status != "disabled":
        print(
            f"webhook: event={event} event_id={payload['event_id']} "
            f"status={status} detail={detail_line}"
        )


def tickets_root(home: Path, change: str) -> Path:
    return home / CHANGES / change / "tickets"


def published_rounds(home: Path, change: str) -> list[int]:
    root = tickets_root(home, change)
    if not root.is_dir():
        return []
    rounds: set[int] = set()
    for entry in root.iterdir():
        match = ROUND_TICKET.match(entry.name)
        if match and (entry.is_dir() or entry.is_file()):
            rounds.add(int(match.group(1)))
    return sorted(rounds)


def normalize_round(value: str) -> str:
    value = value.strip()
    if not ROUND_TEXT.fullmatch(value):
        fail(f"round must be a non-negative integer, got {value!r}")
    return str(int(value))


def validate_round_against_store(home: Path, change: str, round_text: str) -> None:
    number = int(round_text)
    rounds = published_rounds(home, change)
    if rounds:
        highest = max(rounds)
        if number != highest:
            fail(
                f"round {number} does not match the ticket store: the highest published "
                f"round coordination ticket is spec--implement-{highest} under "
                f"{tickets_root(home, change)}"
            )
    elif number != 0:
        fail(
            f"round {number} is not valid before any round coordination ticket is published under "
            f"{tickets_root(home, change)}; round must be 0"
        )


def active_changes(home: Path) -> list[str]:
    root = home / CHANGES
    if not root.is_dir():
        return []
    return sorted(
        path.name for path in root.iterdir() if path.is_dir() and path.name != "archive"
    )


def archived_changes(home: Path) -> set[str]:
    root = home / ARCHIVE
    if not root.is_dir():
        return set()
    names = set()
    for path in root.iterdir():
        if path.is_dir():
            names.add(re.sub(r"^\d{4}-\d{2}-\d{2}-", "", path.name))
    return names


def section(text: str, heading: str) -> str | None:
    match = re.search(rf"^## {re.escape(heading)}\s*$", text, re.MULTILINE)
    if match is None:
        return None
    rest = text[match.end() :]
    next_heading = HEADING.search(rest.lstrip("\n"))
    if next_heading is not None:
        rest = rest.lstrip("\n")[: next_heading.start()]
    return rest


def declared_dependencies(home: Path, change: str) -> tuple[list[str], list[str]]:
    path = home / CHANGES / change / "proposal.md"
    if not path.is_file():
        return [], []
    text = path.read_text(encoding="utf-8")
    match = FRONTMATTER.match(text)
    if match is None:
        return [], [f"{change}: proposal.md needs frontmatter with blocked_by (use blocked_by: [])"]
    try:
        data = yaml.load(match.group(1), Loader=FrontmatterLoader)
    except yaml.YAMLError as error:
        return [], [f"{change}: proposal.md: invalid frontmatter: {yaml_error_text(error)}"]
    if data is None:
        data = {}
    if not isinstance(data, dict):
        return [], [f"{change}: proposal.md: frontmatter must be a mapping"]
    if "blocked_by" not in data:
        return [], [f"{change}: proposal.md needs frontmatter field blocked_by (use blocked_by: [])"]
    raw = data["blocked_by"]
    if not isinstance(raw, list):
        return [], [f"{change}: proposal.md: blocked_by must be a YAML list of change names"]
    names: list[str] = []
    for item in raw:
        if not isinstance(item, str) or not CHANGE_SLUG.fullmatch(item) or item == "archive":
            return [], [f"{change}: proposal.md: invalid blocked_by change name {item!r}"]
        names.append(item)
    if len(set(names)) != len(names):
        return [], [f"{change}: proposal.md: blocked_by contains a duplicate change name"]
    return names, []


def build_dependency_graph(home: Path) -> tuple[dict[str, list[str]], dict[str, list[str]], list[str]]:
    active = active_changes(home)
    active_set = set(active)
    archived = archived_changes(home)
    errors: list[str] = []
    active_deps: dict[str, list[str]] = {}
    broken: set[str] = set()
    for change in active:
        deps, dep_errors = declared_dependencies(home, change)
        errors.extend(dep_errors)
        if dep_errors:
            broken.add(change)
        blockers: list[str] = []
        for dep in deps:
            if dep == change:
                errors.append(f"{change}: blocked_by includes itself")
                broken.add(change)
            elif dep in active_set:
                blockers.append(dep)
            elif dep in archived:
                pass
            else:
                errors.append(f"{change}: unknown blocked_by change {dep!r}")
                broken.add(change)
        active_deps[change] = blockers

    state: dict[str, int] = {}
    stack: list[str] = []

    def visit(node: str) -> None:
        state[node] = 1
        stack.append(node)
        for dep in active_deps.get(node, []):
            if state.get(dep, 0) == 0:
                visit(dep)
            elif state.get(dep, 1) == 1:
                cycle = stack[stack.index(dep) :] + [dep]
                errors.append("dependency cycle: " + " -> ".join(cycle))
        stack.pop()
        state[node] = 2

    for change in active:
        if state.get(change, 0) == 0:
            visit(change)
    return active_deps, {name: blockers for name, blockers in active_deps.items()}, errors


def parse_state(path: Path) -> dict[str, str]:
    text = path.read_text(encoding="utf-8")
    match = FRONTMATTER.match(text)
    if match is None:
        fail(f"{path}: missing frontmatter")
    fields = parse_frontmatter_block(match.group(1), str(path))
    for required in ("change", "stage", "status", "updated_at", "next"):
        if required not in fields:
            fail(f"{path}: missing frontmatter field {required}")
    fields.setdefault("effort", path.parent.name)
    fields.setdefault("parent", "none")
    original_stage = fields["stage"]
    fields["stage"] = LEGACY_STAGES.get(original_stage, original_stage)
    if not CHANGE_NAME.match(fields["effort"]):
        fail(f"{path}: invalid effort id {fields['effort']!r}")
    if fields["stage"] not in STAGES:
        fail(f"{path}: invalid stage {original_stage!r}")
    if fields["status"] not in STATUSES:
        fail(f"{path}: invalid status {fields['status']!r}")
    fields.setdefault("goal", "(none)")
    fields.setdefault("interruption", "none")
    default_round = LEGACY_ROUNDS.get(original_stage, "0")
    fields.setdefault("round", default_round)
    if not ROUND_TEXT.fullmatch(fields["round"]):
        fail(f"{path}: invalid round {fields['round']!r}")
    fields["round"] = str(int(fields["round"]))
    fields.setdefault(
        "max_parallel_agents", str(DEFAULT_MAX_PARALLEL_AGENTS)
    )
    if not ROUND_TEXT.fullmatch(fields["max_parallel_agents"]) or int(
        fields["max_parallel_agents"]
    ) <= 0:
        fail(f"{path}: invalid max_parallel_agents {fields['max_parallel_agents']!r}")
    fields["max_parallel_agents"] = str(int(fields["max_parallel_agents"]))
    fields.setdefault("waiting_event", "none")
    fields.setdefault("waiting_reason", "none")
    if fields["waiting_event"] not in WAITING_EVENTS:
        fail(f"{path}: invalid waiting_event {fields['waiting_event']!r}")
    if fields["waiting_event"] == "none":
        fields["waiting_reason"] = "none"
    return fields


def write_state(path: Path, fields: dict[str, str], body: str) -> None:
    order = (
        "effort",
        "change",
        "parent",
        "goal",
        "stage",
        "round",
        "status",
        "updated_at",
        "next",
        "interruption",
        "max_parallel_agents",
        "waiting_event",
        "waiting_reason",
    )
    defaults = {
        "max_parallel_agents": str(DEFAULT_MAX_PARALLEL_AGENTS),
        "waiting_event": "none",
        "waiting_reason": "none",
    }
    free_text = {"goal", "next", "interruption", "waiting_reason"}
    lines = ["---"]
    for key in order:
        value = fields.get(key, defaults.get(key, "(none)"))
        if "\n" in value or "\r" in value:
            fail(f"{path}: state field {key} must be a single line")
        rendered = yaml_scalar(value) if key in free_text else value
        lines.append(f"{key}: {rendered}")
    lines.append("---")
    atomic_write(path, "\n".join(lines) + "\n" + body)


def split_state_text(text: str) -> tuple[dict[str, str], str]:
    match = FRONTMATTER.match(text)
    if match is None:
        fail("state file missing frontmatter")
    fields = parse_frontmatter_block(match.group(1), "state file")
    body = text[match.end() :]
    return fields, body


def tracked_states(home: Path) -> dict[str, tuple[Path, dict[str, str]]]:
    root = home / STATE_ROOT
    result: dict[str, tuple[Path, dict[str, str]]] = {}
    if not root.is_dir():
        return result
    for path in sorted(root.glob("*/state.md")):
        effort = path.parent.name
        fields = parse_state(path)
        if fields.get("effort") != effort:
            fail(f"{path}: effort {fields.get('effort')!r} does not match directory {effort!r}")
        result[effort] = (path, fields)
    return result


def resolve_target(
    home: Path, change: str | None = None, effort: str | None = None
) -> tuple[str, Path, dict[str, str]]:
    if change and effort:
        fail("specify either --change or --effort, not both")
    if not change and not effort:
        fail("specify --change <change> or --effort <effort>")
    if effort:
        effort_id = valid_effort(effort)
        path = state_path(home, effort_id)
        if not path.exists():
            fail(f"no tracked state for effort {effort_id}")
        return effort_id, path, parse_state(path)
    name = valid_change(change or "")
    matches = [
        (effort_id, path, fields)
        for effort_id, (path, fields) in tracked_states(home).items()
        if fields.get("change") == name
    ]
    if not matches:
        fail(
            f"no tracked effort for change {name}; creating one requires explicit user authorization: "
            f"run init --change {name} --stage <stage> after the user authorizes tracking"
        )
    if len(matches) > 1:
        ids = ", ".join(sorted(effort_id for effort_id, _, _ in matches))
        fail(f"multiple tracked efforts reference change {name}: {ids}; use --effort <effort-id>")
    return matches[0]


def resolve_parent(home: Path, value: str) -> str:
    value = value.strip()
    if not value or value == "none":
        return "none"
    states = tracked_states(home)
    if value in states:
        return value
    matches = [effort_id for effort_id, (_, fields) in states.items() if fields.get("change") == value]
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        ids = ", ".join(sorted(matches))
        fail(f"multiple tracked efforts reference parent change {value}: {ids}; use an effort id")
    fail(f"parent {value!r} is not a tracked effort or change; initialize the parent first")


def generate_effort_id(home: Path, change: str) -> str:
    root = home / STATE_ROOT
    for _ in range(100):
        candidate = f"{change}-{secrets.token_hex(2)}"
        if not (root / candidate).exists():
            return candidate
    fail(f"could not allocate a unique effort id for {change}")


def validate_transition(
    old: str, new: str, fields: dict[str, str], home: Path, change: str
) -> None:
    if old == new:
        return
    if old in PRE_IMPLEMENT:
        if new == "implement":
            return
        fail(
            f"cannot transition from change to {new}; formalize the change in the change stage, "
            "then enter implement after explicit user approval"
        )
    if old == "implement":
        if new == "integrating":
            return
        if new == "change":
            if fields.get("round") != "0":
                fail(
                    f"cannot return from implement to change at round {fields.get('round')}; "
                    "return is allowed only in round 0 before the round 0 coordination ticket is published"
                )
            rounds = published_rounds(home, change)
            if rounds:
                fail(
                    "cannot return from implement to change after a round coordination ticket is published "
                    f"(spec--implement-{max(rounds)} exists); the implement lock applies and contract drift stays in implement"
                )
            return
        fail(
            f"cannot transition from implement to {new}; implement moves to integrating after the final round "
            "closes (interrupt and resume implement instead; implement may return to change only in round 0 "
            "before the round 0 coordination ticket is published)"
        )
    if old == "integrating":
        if new == "retro":
            return
        fail(
            f"cannot transition from integrating to {new}; finish post-merge operations, archive, and cleanup before retro"
        )
    if old == "retro":
        if new == "done":
            return
        fail(f"cannot transition from retro to {new}; retro closes only to done")
    fail(f"cannot transition from done to {new}")


def stage_display(fields: dict[str, str]) -> str:
    label = f"stage={fields['stage']}"
    if fields["stage"] == "implement":
        label += f" round={fields['round']}"
    return label


def print_status(home: Path) -> int:
    active = active_changes(home)
    active_set = set(active)
    archived = archived_changes(home)
    dependencies, _, graph_errors = build_dependency_graph(home)
    errors = list(graph_errors)
    broken = set()
    for error in errors:
        match = re.match(r"^([A-Za-z0-9._-]+):", error)
        if match:
            broken.add(match.group(1))
    if "dependency cycle:" in " ".join(errors):
        broken.update(active)

    states = tracked_states(home)
    by_change: dict[str, list[str]] = {}
    tracked: list[tuple[str, str, dict[str, str]]] = []
    for effort, (_, fields) in states.items():
        change = fields["change"]
        by_change.setdefault(change, []).append(effort)
        if change in active_set or change in archived:
            tracked.append((change, effort, fields))
        else:
            errors.append(
                f"effort {effort}: change {change!r} not found in active or archived changes"
            )
    for change, efforts in sorted(by_change.items()):
        if len(efforts) > 1:
            errors.append(
                f"change {change!r} is referenced by multiple efforts: {', '.join(sorted(efforts))}"
            )

    tracked.sort(key=lambda item: (item[0], item[1]))

    frontier = [
        change
        for change in active
        if change not in broken and not dependencies.get(change)
    ]
    blocked = [
        (change, dependencies[change])
        for change in active
        if change not in broken and dependencies.get(change)
    ]

    print("tracked:")
    if tracked:
        for change, effort, fields in tracked:
            print(
                f"  {change} [effort={effort}]: {stage_display(fields)} status={fields['status']} "
                f"budget={fields['max_parallel_agents']} "
                f"updated={fields['updated_at']} next={fields['next']}"
            )
            if fields.get("interruption", "none") != "none":
                print(f"    interruption: {fields['interruption']}")
            if fields.get("waiting_event", "none") != "none":
                print(
                    f"    waiting_event: {fields['waiting_event']}; "
                    f"waiting_reason: {fields['waiting_reason']}"
                )
            last_hook = last_hook_log_line(home, effort)
            if last_hook:
                print(f"    last webhook: {last_hook}")
    else:
        print("  (none)")
    print("frontier:")
    if frontier:
        for change in frontier:
            print(f"  {change}")
    else:
        print("  (none)")
    print("blocked:")
    if blocked:
        for change, blockers in blocked:
            print(f"  {change} <- {', '.join(blockers)}")
    else:
        print("  (none)")
    if errors:
        print("errors:")
        for error in errors:
            print(f"  {error}")

    current = [
        (change, effort, fields)
        for change, effort, fields in tracked
        if fields["stage"] != "done" and fields["status"] != "done"
    ]
    if current:
        if len(current) == 1:
            change, effort, fields = current[0]
            reference = STAGE_REFERENCE[fields["stage"]]
            round_part = f", round={fields['round']}" if fields["stage"] == "implement" else ""
            print(
                f"recommendation: continue {change} [effort={effort}] via {reference} "
                f"(stage={fields['stage']}{round_part}, status={fields['status']})"
            )
        else:
            names = ", ".join(
                f"{change} [effort={effort}] ({fields['stage']}"
                f"{' round=' + fields['round'] if fields['stage'] == 'implement' else ''}/{fields['status']})"
                for change, effort, fields in current
            )
            print(f"recommendation: choose a tracked change: {names}")
    elif frontier:
        if len(frontier) == 1:
            print(f"recommendation: start {frontier[0]} (dependency frontier)")
        else:
            print(f"recommendation: start one of frontier: {', '.join(frontier)}")
    else:
        print("recommendation: none (no active tracked or frontier changes)")
    return 1 if errors else 0


def cmd_status(args: argparse.Namespace) -> None:
    raise SystemExit(print_status(project_home()))


def cmd_init(args: argparse.Namespace) -> None:
    home = project_home()
    change = valid_change(args.change)
    change_dir = home / CHANGES / change
    if not change_dir.is_dir():
        fail(
            f"change directory does not exist: {CHANGES / change}; create it through the change stage "
            "(spec-change scaffold) first"
        )
    check = git("cat-file", "-e", f"HEAD:{(CHANGES / change).as_posix()}", check=False)
    if check.returncode != 0:
        fail(
            f"change {change} is not committed in HEAD; commit the exploration gate through the change stage "
            "before tracking (uncommitted exploration is not recorded)"
        )
    for effort_id, (_, fields) in tracked_states(home).items():
        if fields.get("change") == change:
            fail(
                f"change {change} is already tracked by effort {effort_id}; use set --change {change} to update it"
            )
    parent = resolve_parent(home, args.parent) if args.parent else "none"
    status = args.status
    interruption = "none"
    if status == "interrupted":
        fail("initial status cannot be interrupted; use set to record an interruption")
    round_text = normalize_round(args.round) if args.round is not None else "0"
    if args.stage != "implement" and round_text != "0":
        fail("--round is allowed only with --stage implement")
    if args.stage == "implement":
        validate_round_against_store(home, change, round_text)
    goal = args.goal.strip() if args.goal else "(none)"
    nxt = args.next.strip() if args.next else "(none)"
    today = date.today().isoformat()
    effort = generate_effort_id(home, change)
    path = state_path(home, effort)
    budget = default_budget(home)
    fields = {
        "effort": effort,
        "change": change,
        "parent": parent,
        "goal": goal,
        "stage": args.stage,
        "round": round_text,
        "status": status,
        "updated_at": today,
        "next": nxt,
        "interruption": interruption,
        "max_parallel_agents": budget,
        "waiting_event": "none",
        "waiting_reason": "none",
    }
    if args.stage == "implement":
        init_line = f"- {today} init: stage={args.stage} round={round_text} status={status}\n"
    else:
        init_line = f"- {today} init: stage={args.stage} status={status}\n"
    body = (
        f"\n## Pointers\n\n- candidates: {(STATE_ROOT / effort / 'candidates.md').as_posix()}\n\n"
        f"## History\n\n{init_line}"
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    write_state(path, fields, body)
    print(
        f"initialized: change={change} effort={effort} stage={args.stage}"
        f"{' round=' + round_text if args.stage == 'implement' else ''} status={status} "
        f"budget={budget}"
    )
    print(f"state: {path}")


def cmd_set(args: argparse.Namespace) -> None:
    home = project_home()
    effort, path, fields = resolve_target(home, args.change, args.effort)
    raw_fields, body = split_state_text(path.read_text(encoding="utf-8"))
    legacy_budget_missing = "max_parallel_agents" not in raw_fields

    old_stage = fields["stage"]
    old_round = fields.get("round", "0")
    old_waiting_event = fields.get("waiting_event", "none")
    old_waiting_reason = fields.get("waiting_reason", "none")
    old_max_parallel = fields.get(
        "max_parallel_agents", str(DEFAULT_MAX_PARALLEL_AGENTS)
    )
    new_stage = args.stage or fields["stage"]
    new_status = args.status or fields["status"]
    new_next = args.next if args.next is not None else fields["next"]
    new_interruption = fields.get("interruption", "none")
    new_round = old_round
    new_max_parallel = old_max_parallel
    new_waiting_event = old_waiting_event
    new_waiting_reason = old_waiting_reason
    entering_implement = False
    notes: list[str] = []

    if args.stage and args.stage != old_stage:
        validate_transition(old_stage, args.stage, fields, home, fields["change"])
        if old_stage == "retro" and args.stage == "done":
            pending = pending_retro_candidates(home, effort)
            if pending:
                fail(
                    f"{len(pending)} retro candidate(s) are still pending; complete the modification or reject it before closing to done"
                )
            open_lessons = [
                lesson
                for lesson in load_lessons(lessons_path(home, effort))
                if lesson.get("status") == "pending"
            ]
            if open_lessons:
                fail(
                    f"{len(open_lessons)} lesson(s) are still pending; resolve them with lesson-resolve before closing to done"
                )
            runbook_problems = runbook_issues(home, date.today())
            if runbook_problems:
                fail(
                    f"runbook lesson check failed ({len(runbook_problems)} issue(s)); run lesson-runbook-check and fix the entries before closing to done"
                )
            if not args.confirm_done:
                fail(
                    "retro -> done requires explicit user confirmation after the retrospective; rerun with --confirm-done after the user confirms"
                )
            notes.append(f"stage {old_stage} -> {args.stage} (user-confirmed)")
        else:
            if not args.confirm_transition:
                fail(
                    f"stage transition {old_stage} -> {args.stage} requires explicit user approval; "
                    "rerun with --confirm-transition after the user approves"
                )
            notes.append(f"stage {old_stage} -> {args.stage} (user-approved)")
        if args.stage == "implement":
            entering_implement = True
            new_round = "0"
    if old_stage == "implement" and args.stage == "integrating":
        check_leave_implement_gate(home, effort)

    if args.round is not None:
        if new_stage != "implement":
            fail("--round is allowed only in the implement stage")
        round_text = normalize_round(args.round)
        validate_round_against_store(home, fields["change"], round_text)
        new_round = round_text
    elif entering_implement:
        validate_round_against_store(home, fields["change"], new_round)
    if new_round != old_round:
        notes.append(f"round {old_round} -> {new_round}")

    if args.status and args.status != fields["status"]:
        notes.append(f"status {fields['status']} -> {args.status}")

    if args.max_parallel_agents is not None:
        budget = normalize_positive_int(
            args.max_parallel_agents, "--max-parallel-agents"
        )
        new_max_parallel = budget
        if budget != old_max_parallel:
            notes.append(f"max_parallel_agents {old_max_parallel} -> {budget}")

    interrupt_reason: str | None = None
    if args.interrupt is not None:
        text = args.interrupt.strip()
        if not text:
            fail("--interrupt requires a non-empty reason")
        if args.status and args.status != "interrupted":
            fail("--interrupt requires status interrupted")
        new_status = "interrupted"
        new_interruption = text
        interrupt_reason = text
        notes.append(f"interrupted: {text}")

    if new_status == "interrupted":
        if new_interruption == "none":
            fail("status interrupted requires --interrupt with a reason")
    else:
        new_interruption = "none"

    if args.waiting_reason is not None and args.waiting_event is None:
        fail("--waiting-reason requires --waiting-event")
    if args.waiting_event is not None:
        event_value = args.waiting_event.strip()
        if event_value not in WAITING_EVENTS:
            fail(
                f"invalid waiting event {event_value!r}; use one of: "
                f"{', '.join(WAITING_EVENTS)}"
            )
        if event_value == "none":
            new_waiting_event = "none"
            new_waiting_reason = "none"
        else:
            reason = (
                args.waiting_reason.strip()
                if args.waiting_reason is not None
                else ""
            )
            if (not reason or reason == "none") and (
                event_value == "implementation-interrupted" and interrupt_reason is not None
            ):
                reason = interrupt_reason
            if not reason or reason == "none":
                fail(
                    f"--waiting-event {event_value} requires a non-empty --waiting-reason"
                )
            new_waiting_event = event_value
            new_waiting_reason = reason
    if interrupt_reason is not None:
        if args.waiting_event is not None and args.waiting_event.strip() != "implementation-interrupted":
            fail(
                "--interrupt sets waiting event implementation-interrupted; "
                "do not pass a different --waiting-event"
            )
        new_waiting_event = "implementation-interrupted"
        new_waiting_reason = interrupt_reason
    if (
        new_status != "interrupted"
        and new_waiting_event == "implementation-interrupted"
        and args.waiting_event is None
    ):
        new_waiting_event = "none"
        new_waiting_reason = "none"
    if new_waiting_event == "none":
        new_waiting_reason = "none"

    waiting_changed = (
        new_waiting_event != old_waiting_event
        or new_waiting_reason != old_waiting_reason
    )
    if waiting_changed:
        if new_waiting_event == "none":
            notes.append("waiting cleared")
        else:
            notes.append(
                f"waiting {old_waiting_event} -> {new_waiting_event}: "
                f"{new_waiting_reason}"
            )

    needs_budget_config = (
        entering_implement
        and legacy_budget_missing
        and args.max_parallel_agents is None
    )
    webhook_emit = waiting_changed and new_waiting_event != "none"
    if needs_budget_config:
        config_budget = default_budget(home)
        new_max_parallel = config_budget
        if config_budget != old_max_parallel:
            notes.append(
                f"max_parallel_agents {old_max_parallel} -> {config_budget}"
            )

    if args.note:
        notes.append(args.note.strip())

    pointer_updates = args.pointer or []
    if pointer_updates:
        notes.append("pointers updated")

    fields.update(
        {
            "effort": effort,
            "stage": new_stage,
            "round": new_round,
            "status": new_status,
            "updated_at": date.today().isoformat(),
            "next": new_next,
            "interruption": new_interruption,
            "max_parallel_agents": new_max_parallel,
            "waiting_event": new_waiting_event,
            "waiting_reason": new_waiting_reason,
        }
    )
    if args.goal is not None:
        fields["goal"] = args.goal.strip() or "(none)"
    body = apply_pointer_updates(body, pointer_updates)
    if notes:
        line = f"- {date.today().isoformat()} " + "; ".join(notes) + "\n"
        body = append_history(body, line)
    write_state(path, fields, body)
    print(
        f"updated: {fields['change']} [effort={effort}] {stage_display(fields)} status={new_status} "
        f"budget={new_max_parallel} updated={fields['updated_at']}"
    )
    if new_interruption != "none":
        print(f"interruption: {new_interruption}")
    if new_waiting_event != "none":
        print(f"waiting: event={new_waiting_event} reason={new_waiting_reason}")
    if webhook_emit:
        emit_webhook(
            home=home,
            effort=effort,
            fields=fields,
            body=body,
            event=new_waiting_event,
            from_stage=old_stage,
            to_stage=new_stage,
            interruption_reason=(
                new_interruption if new_interruption != "none" else None
            ),
        )


def apply_pointer_updates(body: str, updates: list[str]) -> str:
    pairs: list[tuple[str, str]] = []
    for item in updates:
        if "=" not in item:
            fail(f"--pointer expects key=value, got {item!r}")
        key, value = item.split("=", 1)
        key = key.strip()
        value = value.strip()
        if not key or not value:
            fail(f"--pointer expects non-empty key and value, got {item!r}")
        pairs.append((key, value))
    marker = "## Pointers"
    start = body.find(marker)
    if start == -1:
        body = body.rstrip() + "\n\n## Pointers\n\n(none)\n"
        start = body.find(marker)
    section_start = start + len(marker)
    next_match = re.search(r"^## ", body[section_start:], re.MULTILINE)
    end = section_start + next_match.start() if next_match else len(body)
    block = body[section_start:end]
    lines = [line for line in block.splitlines() if line.strip() and line.strip() != "(none)"]
    for key, value in pairs:
        prefix = f"- {key}: "
        replaced = False
        for index, line in enumerate(lines):
            if line.startswith(prefix):
                lines[index] = prefix + value
                replaced = True
                break
        if not replaced:
            lines.append(prefix + value)
    new_block = "\n\n" + "\n".join(lines) + "\n\n" if lines else "\n\n(none)\n\n"
    if next_match is None:
        new_block = new_block.rstrip() + "\n"
    return body[:section_start] + new_block + body[end:]


def validate_candidate_id(value: str) -> str:
    value = value.strip()
    if not CANDIDATE_ID.fullmatch(value):
        fail(f"candidate id must look like c1, c2, ...; got {value!r}")
    return value


def validate_candidate_summary(summary: str) -> str:
    summary = summary.strip()
    if not summary:
        fail("candidate summary must be non-empty")
    if "\n" in summary or "\r" in summary:
        fail("candidate summary must be one line")
    if len(summary) > CANDIDATE_SUMMARY_LIMIT:
        fail(f"candidate summary exceeds {CANDIDATE_SUMMARY_LIMIT} characters")
    return summary


def validate_candidate_text(field: str, value: str) -> str:
    value = value.strip()
    if not value:
        fail(f"candidate {field} must be non-empty (use 'none' when empty)")
    if "\n" in value or "\r" in value:
        fail(f"candidate {field} must be one line")
    return value


def validate_exit_text(value: str) -> str:
    value = value.strip()
    if not value:
        fail("candidate exit must be non-empty (use 'none' when empty)")
    if value == "none":
        return value
    if not any(pattern.fullmatch(value) for pattern in EXIT_PATTERNS):
        fail(
            "candidate exit must be none, ticket:<ticket-id>, issue:#<n>, "
            "idea:<filename>, or out-of-scope:<path>"
        )
    return value


def parse_blocked_by(value: str | None) -> list[str] | None:
    if value is None:
        return None
    value = value.strip()
    if not value or value == "none":
        return []
    blockers = [item.strip() for item in value.split(",")]
    if any(not CANDIDATE_ID.fullmatch(item) for item in blockers):
        fail("--blocked-by expects comma-separated candidate IDs or 'none'")
    if len(blockers) != len(set(blockers)):
        fail("--blocked-by contains a duplicate candidate")
    return blockers


CandidateRecord = dict[str, object]


def validate_candidate_graph(records: list[CandidateRecord]) -> None:
    by_id = {str(record["id"]): record for record in records}
    for record in records:
        candidate_id = str(record["id"])
        blockers = record["blocked_by"]
        assert isinstance(blockers, list)
        if record["disposition"] != "current" and blockers:
            fail(f"{candidate_id}: only current candidates may have blocked_by")
        for blocker_id in blockers:
            if blocker_id == candidate_id:
                fail(f"{candidate_id}: cannot be blocked by itself")
            blocker = by_id.get(blocker_id)
            if blocker is None:
                fail(f"{candidate_id}: unknown blocker {blocker_id}")
            if blocker["disposition"] in ("deferred", "wontfix"):
                fail(f"{candidate_id}: blocker {blocker_id} is {blocker['disposition']}")

    visiting: set[str] = set()
    visited: set[str] = set()

    def visit(candidate_id: str) -> None:
        if candidate_id in visited:
            return
        if candidate_id in visiting:
            fail(f"candidate blocked_by cycle includes {candidate_id}")
        visiting.add(candidate_id)
        blockers = by_id[candidate_id]["blocked_by"]
        assert isinstance(blockers, list)
        for blocker_id in blockers:
            visit(blocker_id)
        visiting.remove(candidate_id)
        visited.add(candidate_id)

    for record in records:
        if record["disposition"] == "current":
            visit(str(record["id"]))


def make_candidate_record(fields: dict[str, str]) -> CandidateRecord:
    candidate_id = validate_candidate_id(fields["id"])
    disposition = fields["disposition"].strip()
    if disposition not in CANDIDATE_DISPOSITIONS:
        fail(f"{candidate_id}: invalid candidate disposition {disposition!r}")
    category = fields["category"].strip()
    if category not in CANDIDATE_CATEGORIES:
        fail(f"{candidate_id}: invalid candidate category {category!r}")
    summary = validate_candidate_summary(fields["summary"])
    evidence = validate_candidate_text("evidence", fields["evidence"])
    reason = validate_candidate_text("reason", fields["reason"])
    impact = validate_candidate_text("impact", fields["impact"])
    exit_text = validate_exit_text(fields["exit"])
    blockers = parse_blocked_by(fields["blocked_by"])
    assert blockers is not None
    return {
        "id": candidate_id,
        "disposition": disposition,
        "category": category,
        "summary": summary,
        "evidence": evidence,
        "reason": reason,
        "impact": impact,
        "exit": exit_text,
        "blocked_by": blockers,
    }


def parse_candidates(document: str) -> list[CandidateRecord]:
    candidates_section = section(document, "Candidates")
    if candidates_section is None:
        return []
    records: list[CandidateRecord] = []
    current_fields: dict[str, str] | None = None

    def finish() -> None:
        nonlocal current_fields
        if current_fields is None:
            return
        missing = [field for field in CANDIDATE_FIELDS if field not in current_fields]
        if missing:
            fail(
                f"malformed candidate record {current_fields.get('id', '(unknown)')!r}: "
                f"missing {', '.join(missing)}"
            )
        records.append(make_candidate_record(current_fields))
        current_fields = None

    for raw_line in candidates_section.splitlines():
        line = raw_line.rstrip("\r")
        if not line.strip() or line.strip() == "(none)":
            continue
        if line.startswith("- "):
            finish()
            match = re.fullmatch(r"- id: (.+)", line)
            if match is None:
                fail(f"malformed candidate record line {line!r}")
            current_fields = {"id": match.group(1).strip()}
            continue
        match = re.fullmatch(r"  ([a-z_]+): (.*)", line)
        if match is None or current_fields is None:
            fail(f"malformed candidate record line {line!r}")
        key, value = match.groups()
        if key not in CANDIDATE_FIELDS:
            fail(f"malformed candidate record field {key!r}")
        if key in current_fields:
            fail(f"duplicate candidate field {key!r} in {current_fields.get('id')!r}")
        last_index = max(CANDIDATE_FIELDS.index(existing) for existing in current_fields)
        if CANDIDATE_FIELDS.index(key) <= last_index:
            fail(f"candidate record fields are out of order in {current_fields.get('id')!r}")
        current_fields[key] = value
    finish()
    seen_ids: set[str] = set()
    for record in records:
        candidate_id = str(record["id"])
        if candidate_id in seen_ids:
            fail(f"duplicate candidate id {candidate_id}")
        seen_ids.add(candidate_id)
    validate_candidate_graph(records)
    return records


def render_candidate(record: CandidateRecord) -> str:
    blockers = record["blocked_by"]
    assert isinstance(blockers, list)
    blocked_text = ",".join(str(blocker) for blocker in blockers) or "none"
    return "\n".join(
        [
            f"- id: {record['id']}",
            f"  disposition: {record['disposition']}",
            f"  category: {record['category']}",
            f"  summary: {record['summary']}",
            f"  evidence: {record['evidence']}",
            f"  reason: {record['reason']}",
            f"  impact: {record['impact']}",
            f"  exit: {record['exit']}",
            f"  blocked_by: {blocked_text}",
        ]
    )


def replace_candidates(document: str, records: list[CandidateRecord]) -> str:
    validate_candidate_graph(records)
    blocks = "\n\n".join(render_candidate(record) for record in records) or "(none)"
    block = f"## Candidates\n\n{blocks}\n"
    marker = "## Candidates"
    start = document.find(marker)
    if start == -1:
        return document.rstrip() + "\n\n" + block
    section_start = start + len(marker)
    next_match = re.search(r"^## ", document[section_start:], re.MULTILINE)
    end = section_start + next_match.start() if next_match else len(document)
    return document[:start] + block + document[end:]


def apply_candidate_intake(
    document: str, requirements: list[str], issues: list[int]
) -> tuple[str, list[CandidateRecord]]:
    if not requirements and not issues:
        fail("candidate-intake requires at least one --requirement or --issue")
    summaries = [validate_candidate_summary(summary) for summary in requirements]
    if any(issue <= 0 for issue in issues):
        fail("--issue must be a positive issue number")
    records = parse_candidates(document)
    next_id = max((int(str(record["id"])[1:]) for record in records), default=0) + 1
    accepted: list[CandidateRecord] = []

    def append_candidate(summary: str, evidence: str, match_evidence: bool) -> None:
        nonlocal next_id
        for record in records:
            if record["summary"] == summary:
                accepted.append(record)
                return
            if match_evidence and record["evidence"] == evidence:
                accepted.append(record)
                return
        record: CandidateRecord = {
            "id": f"c{next_id}",
            "disposition": "pending",
            "category": "none",
            "summary": summary,
            "evidence": evidence,
            "reason": "none",
            "impact": "none",
            "exit": "none",
            "blocked_by": [],
        }
        next_id += 1
        records.append(record)
        accepted.append(record)

    for summary in summaries:
        append_candidate(summary, "none", False)
    for issue in issues:
        append_candidate(f"Issue #{issue}", f"#{issue}", True)
    return replace_candidates(document, records), accepted


def apply_candidate_decision(
    document: str,
    candidate_id: str,
    creating: bool,
    disposition: str | None,
    category: str | None,
    summary: str | None,
    evidence: str | None,
    reason: str | None,
    impact: str | None,
    exit_text: str | None,
    blocked_by: list[str] | None,
) -> tuple[str, CandidateRecord]:
    """Record a pending candidate's first outcome, or revise an already decided one."""
    validate_candidate_id(candidate_id)
    if disposition is not None and disposition not in CANDIDATE_OUTCOMES:
        fail(f"invalid candidate disposition {disposition!r}")
    if category is not None and category not in CANDIDATE_CATEGORIES:
        fail(f"invalid candidate category {category!r}")
    records = parse_candidates(document)
    index = next(
        (position for position, record in enumerate(records) if record["id"] == candidate_id),
        None,
    )
    if index is None:
        fail(f"unknown candidate {candidate_id!r}; register it with candidate-intake first")
    record = records[index]
    is_pending = record["disposition"] == "pending"
    if creating and not is_pending:
        fail(
            f"{candidate_id} already has outcome {record['disposition']}; "
            "use candidate-update to revise it"
        )
    if not creating and is_pending:
        fail(f"{candidate_id} is still pending; use candidate-record to record its first outcome")
    if creating and disposition is None:
        fail("candidate-record requires --disposition")
    options = (
        disposition,
        category,
        summary,
        evidence,
        reason,
        impact,
        exit_text,
        blocked_by,
    )
    if not creating and all(option is None for option in options):
        fail(
            "candidate-update requires at least one of --disposition, --category, --summary, "
            "--evidence, --reason, --impact, an exit option, or --blocked-by"
        )
    resolved_disposition = disposition if disposition is not None else str(record["disposition"])
    if resolved_disposition != "current" and blocked_by:
        fail("blocked_by is meaningful only for current candidates")
    if resolved_disposition == "current":
        blockers = (
            blocked_by
            if blocked_by is not None
            else list(record["blocked_by"])
        )
    else:
        blockers = []
    replacement: CandidateRecord = {
        "id": candidate_id,
        "disposition": resolved_disposition,
        "category": (
            category
            if category is not None
            else str(record["category"])
        ),
        "summary": (
            validate_candidate_summary(summary)
            if summary is not None
            else str(record["summary"])
        ),
        "evidence": (
            validate_candidate_text("evidence", evidence)
            if evidence is not None
            else str(record["evidence"])
        ),
        "reason": (
            validate_candidate_text("reason", reason)
            if reason is not None
            else str(record["reason"])
        ),
        "impact": (
            validate_candidate_text("impact", impact)
            if impact is not None
            else str(record["impact"])
        ),
        "exit": (
            validate_exit_text(exit_text)
            if exit_text is not None
            else str(record["exit"])
        ),
        "blocked_by": blockers,
    }
    records[index] = replacement
    return replace_candidates(document, records), replacement


def build_candidate_export(
    records: list[CandidateRecord], candidate_id: str | None = None
) -> dict:
    """Project the candidate registry as JSON, preserving record order."""
    by_id = {str(record["id"]): record for record in records}
    selected = records if candidate_id is None else [by_id[candidate_id]]
    candidates = []
    for record in selected:
        blockers = record["blocked_by"]
        assert isinstance(blockers, list)
        candidates.append(
            {
                "id": record["id"],
                "disposition": record["disposition"],
                "category": record["category"],
                "summary": record["summary"],
                "evidence": record["evidence"],
                "reason": record["reason"],
                "impact": record["impact"],
                "exit": record["exit"],
                "blocked_by": list(blockers),
            }
        )
    return {"candidates": candidates}


def append_history(body: str, line: str) -> str:
    if "## History" not in body:
        body = body.rstrip() + "\n\n## History\n\n"
    before, after = body.split("## History", 1)
    lines = [entry.rstrip() for entry in after.splitlines() if entry.strip()]
    lines.append(line.rstrip())
    return before + "## History\n\n" + "\n".join(lines) + "\n"


def read_candidates_document(path: Path) -> str:
    if not path.exists():
        return "# Candidate registry\n\n## Candidates\n\n(none)\n"
    return path.read_text(encoding="utf-8")


@contextmanager
def candidate_lock(record_path: Path) -> Iterator[None]:
    """Serialize registry writers so parallel loops cannot allocate duplicate IDs or lose updates."""
    record_path.parent.mkdir(parents=True, exist_ok=True)
    with record_path.with_name(".candidates.lock").open("a+", encoding="utf-8") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def print_candidate_decision(
    change: str, effort: str, record: CandidateRecord, record_path: Path
) -> None:
    blockers = record["blocked_by"]
    assert isinstance(blockers, list)
    blocked_text = ",".join(str(blocker) for blocker in blockers) or "none"
    print(
        f"candidate: {change} [effort={effort}] {record['id']} "
        f"{record['disposition']} category={record['category']} "
        f"exit={record['exit']} blocked_by={blocked_text}"
    )
    print(f"candidate registry: {record_path}")


def check_leave_implement_gate(home: Path, effort: str) -> None:
    records = parse_candidates(read_candidates_document(candidates_path(home, effort)))
    pending = [str(r["id"]) for r in records if r["disposition"] == "pending"]
    deferred = [
        str(r["id"])
        for r in records
        if r["disposition"] == "deferred" and r["exit"] == "none"
    ]
    current = [
        str(r["id"])
        for r in records
        if r["disposition"] == "current" and not str(r["exit"]).startswith("ticket:")
    ]
    problems: list[str] = []
    if pending:
        problems.append("pending candidates: " + ", ".join(pending))
    if deferred:
        problems.append("deferred candidates without an exit: " + ", ".join(deferred))
    if current:
        problems.append("current candidates without a ticket exit: " + ", ".join(current))
    if problems:
        fail(
            "cannot leave implement to integrating until every candidate is disposed: "
            + "; ".join(problems)
            + " (dispose pending candidates, record an exit for every deferred candidate, "
            "and record a ticket exit for every current candidate)"
        )


def cmd_candidate_intake(args: argparse.Namespace) -> None:
    home = project_home()
    effort, _, fields = resolve_target(home, args.change, args.effort)
    if fields["stage"] != "implement":
        fail("candidate-intake is available only during the implement stage")
    record_path = candidates_path(home, effort)
    with candidate_lock(record_path):
        document = read_candidates_document(record_path)
        document, records = apply_candidate_intake(
            document, args.requirement or [], args.issue or []
        )
        atomic_write(record_path, document)
    for record in records:
        print(
            f"candidate intake: {record['id']} evidence={record['evidence']} "
            f"summary={record['summary']}"
        )
    print(f"candidate registry: {record_path}")


def exit_from_args(args: argparse.Namespace) -> str | None:
    chosen: list[str] = []
    if args.exit_ticket is not None:
        ticket = args.exit_ticket.strip()
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", ticket):
            fail(f"--exit-ticket expects a ticket ID, got {ticket!r}")
        chosen.append(f"ticket:{ticket}")
    if args.exit_issue is not None:
        if args.exit_issue <= 0:
            fail("--exit-issue must be a positive issue number")
        chosen.append(f"issue:#{args.exit_issue}")
    if args.exit_idea is not None:
        idea = args.exit_idea.strip()
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]*", idea):
            fail(f"--exit-idea expects an idea filename/path, got {idea!r}")
        chosen.append(f"idea:{idea}")
    if args.exit_out_of_scope is not None:
        out_of_scope = args.exit_out_of_scope.strip()
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]*", out_of_scope):
            fail(f"--exit-out-of-scope expects a path, got {out_of_scope!r}")
        chosen.append(f"out-of-scope:{out_of_scope}")
    if len(chosen) > 1:
        fail("specify at most one exit option")
    return chosen[0] if chosen else None


def write_candidate_decision(args: argparse.Namespace, creating: bool) -> None:
    home = project_home()
    effort, _, fields = resolve_target(home, args.change, args.effort)
    command = "candidate-record" if creating else "candidate-update"
    if fields["stage"] != "implement":
        fail(f"{command} is available only during the implement stage")
    record_path = candidates_path(home, effort)
    exit_text = exit_from_args(args)
    with candidate_lock(record_path):
        document = read_candidates_document(record_path)
        document, record = apply_candidate_decision(
            document,
            args.candidate_id,
            creating,
            args.disposition,
            args.category,
            args.summary,
            args.evidence,
            args.reason,
            args.impact,
            exit_text,
            parse_blocked_by(args.blocked_by),
        )
        atomic_write(record_path, document)
    print_candidate_decision(fields["change"], effort, record, record_path)


def cmd_candidate_list(args: argparse.Namespace) -> None:
    home = project_home()
    effort, _, fields = resolve_target(home, args.change, args.effort)
    records = parse_candidates(read_candidates_document(candidates_path(home, effort)))
    if args.disposition:
        records = [record for record in records if record["disposition"] == args.disposition]
    if not records:
        print(f"candidates: {fields['change']} [none]")
        return
    for record in records:
        blockers = record["blocked_by"]
        assert isinstance(blockers, list)
        blocked_text = ",".join(str(blocker) for blocker in blockers) or "none"
        print(
            f"{record['id']} | {record['disposition']} | category={record['category']} | "
            f"exit={record['exit']} | blocked_by={blocked_text} | {record['summary']}"
        )


def cmd_candidate_export(args: argparse.Namespace) -> None:
    home = project_home()
    effort, _, _ = resolve_target(home, args.change, args.effort)
    records = parse_candidates(read_candidates_document(candidates_path(home, effort)))
    if args.candidate_id is not None:
        validate_candidate_id(args.candidate_id)
        if args.candidate_id not in {str(record["id"]) for record in records}:
            fail(f"unknown candidate {args.candidate_id!r}")
    print(json.dumps(build_candidate_export(records, args.candidate_id), indent=2))


def print_state_projection(
    home: Path, effort: str, fields: dict[str, str], body: str
) -> None:
    for key in (
        "change",
        "effort",
        "parent",
        "goal",
        "stage",
        "round",
        "status",
        "max_parallel_agents",
        "updated_at",
        "next",
        "interruption",
        "waiting_event",
        "waiting_reason",
    ):
        print(f"{key}: {fields.get(key, '(none)')}")
    pending_lesson_count = sum(
        1
        for lesson in load_lessons(lessons_path(home, effort))
        if lesson.get("status") == "pending"
    )
    print(f"pending_lessons: {pending_lesson_count}")
    entries = parse_pointer_entries(body)
    if entries:
        print("pointers:")
        for key, value in entries:
            print(f"  {key}: {value}")
    else:
        print("pointers: (none)")
    history = history_entries(body)
    if history:
        recent = history[-SHOW_HISTORY_LIMIT:]
        print(f"history (last {len(recent)} of {len(history)}):")
        for entry in recent:
            print(f"  {entry}")
    else:
        print("history: (none)")
    last_hook = last_hook_log_line(home, effort)
    if last_hook:
        print(f"last webhook: {last_hook}")


def cmd_show(args: argparse.Namespace) -> None:
    home = project_home()
    effort, path, fields = resolve_target(home, args.change, args.effort)
    text = path.read_text(encoding="utf-8")
    if args.full:
        print(text, end="")
        return
    _, body = split_state_text(text)
    print_state_projection(home, effort, fields, body)


def cmd_list(args: argparse.Namespace) -> None:
    home = project_home()
    states = tracked_states(home)
    if not states:
        print("no tracked efforts")
        return
    for effort, (_, fields) in states.items():
        print(
            f"{fields['change']} [effort={effort}]: {stage_display(fields)} status={fields['status']} "
            f"updated={fields['updated_at']} next={fields['next']}"
        )


def remove_state_dir(home: Path, effort: str) -> Path:
    target = state_path(home, effort).parent.resolve()
    root = (home / STATE_ROOT).resolve()
    if root not in target.parents:
        fail(f"refusing to remove state outside {STATE_ROOT}: {target}")
    shutil.rmtree(target)
    return target


def cmd_prune(args: argparse.Namespace) -> None:
    home = project_home()
    states = tracked_states(home)
    removed: list[str] = []
    for effort, (_, fields) in sorted(states.items()):
        if fields["stage"] != "done":
            continue
        remove_state_dir(home, effort)
        removed.append(effort)
        print(f"removed: {fields['change']} [effort={effort}] (stage=done)")
    if not removed:
        print("no done states to prune")


def cmd_remove(args: argparse.Namespace) -> None:
    home = project_home()
    effort, _, fields = resolve_target(home, args.change, args.effort)
    if not args.force and fields["stage"] != "done":
        fail(
            f"{fields['change']} [effort={effort}] is stage={fields['stage']} status={fields['status']}; "
            "finish it or pass --force to discard local scheduling state"
        )
    target = remove_state_dir(home, effort)
    print(f"removed: {fields['change']} [effort={effort}] ({target})")


def cmd_rename(args: argparse.Namespace) -> None:
    home = project_home()
    old = valid_change(args.old)
    new = valid_change(args.new)
    if old == new:
        fail("--old and --new must differ")
    effort, path, fields = resolve_target(home, change=old)
    if not (home / CHANGES / new).is_dir():
        fail(f"renamed change directory does not exist: {CHANGES / new}")
    for other_effort, (_, other_fields) in tracked_states(home).items():
        if other_effort != effort and other_fields.get("change") == new:
            fail(f"change {new} is already tracked by effort {other_effort}")
    fields["change"] = new
    _, body = split_state_text(path.read_text(encoding="utf-8"))
    body = body.replace(f"changes/{old}", f"changes/{new}")
    body = append_history(
        body,
        f"- {date.today().isoformat()} rename: change {old} -> {new} (effort {effort})\n",
    )
    write_state(path, fields, body)
    print(f"renamed: change {old} -> {new} [effort={effort}]")
    print(f"state: {path}")


RETRO_DESTINATIONS = ("repo-verifier", "project-docs", "skill-maintenance")
RETRO_STATUSES = ("pending", "completed", "rejected")


def load_retro(path: Path) -> list[dict]:
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        fail(f"cannot read {path}: {error}")
    candidates = data.get("candidates") if isinstance(data, dict) else None
    if not isinstance(candidates, list):
        fail(f"{path}: expected a JSON object with a candidates list")
    return candidates


def save_retro(path: Path, candidates: list[dict]) -> None:
    atomic_write(path, json.dumps({"candidates": candidates}, ensure_ascii=False, indent=2) + "\n")


def pending_retro_candidates(home: Path, effort: str) -> list[dict]:
    return [
        candidate
        for candidate in load_retro(retro_path(home, effort))
        if candidate.get("status") == "pending"
    ]


def require_retro_stage(effort: str, fields: dict[str, str]) -> None:
    if fields["stage"] != "retro":
        fail(
            f"{fields['change']} [effort={effort}] is stage={fields['stage']}; "
            "retro candidates are recorded only in the retro stage"
        )


def cmd_retro_add(args: argparse.Namespace) -> None:
    home = project_home()
    effort, _, fields = resolve_target(home, args.change, args.effort)
    require_retro_stage(effort, fields)
    title = args.title.strip()
    if not title:
        fail("--title must not be empty")
    path = retro_path(home, effort)
    candidates = load_retro(path)
    existing = next(
        (
            candidate
            for candidate in candidates
            if candidate.get("status") == "pending"
            and candidate.get("title", "").lower() == title.lower()
            and candidate.get("destination") == args.destination
        ),
        None,
    )
    if existing is not None:
        if args.evidence:
            existing.setdefault("evidence", [])
            if args.evidence not in existing["evidence"]:
                existing["evidence"].append(args.evidence)
        save_retro(path, candidates)
        print(f"retro: {fields['change']} [effort={effort}] #{existing['id']} updated")
        return
    next_id = max((int(candidate.get("id", 0)) for candidate in candidates), default=0) + 1
    candidate = {
        "id": next_id,
        "title": title,
        "destination": args.destination,
        "evidence": [args.evidence] if args.evidence else [],
        "status": "pending",
        "resolution": None,
        "created_at": date.today().isoformat(),
    }
    candidates.append(candidate)
    save_retro(path, candidates)
    print(f"retro: {fields['change']} [effort={effort}] #{next_id} recorded ({args.destination})")


def cmd_retro_list(args: argparse.Namespace) -> None:
    home = project_home()
    effort, _, fields = resolve_target(home, args.change, args.effort)
    found = False
    for candidate in load_retro(retro_path(home, effort)):
        if args.status and candidate.get("status") != args.status:
            continue
        found = True
        print(
            f"{fields['change']} [effort={effort}] #{candidate.get('id')} [{candidate.get('status')}] "
            f"{candidate.get('title')} destination={candidate.get('destination')}"
        )
        if candidate.get("resolution"):
            print(f"  resolution: {candidate.get('resolution')}")
    if not found:
        print("no retro candidates")


def cmd_retro_resolve(args: argparse.Namespace) -> None:
    home = project_home()
    effort, _, fields = resolve_target(home, args.change, args.effort)
    require_retro_stage(effort, fields)
    path = retro_path(home, effort)
    candidates = load_retro(path)
    candidate = next((item for item in candidates if item.get("id") == args.id), None)
    if candidate is None:
        fail(f"{fields['change']} [effort={effort}] has no retro candidate #{args.id}")
    if candidate.get("status") != "pending":
        fail(f"retro candidate #{args.id} is already {candidate.get('status')}")
    resolution = args.resolution.strip()
    if not resolution:
        fail("--resolution must not be empty")
    candidate["status"] = args.status
    candidate["resolution"] = resolution
    candidate["resolved_at"] = date.today().isoformat()
    save_retro(path, candidates)
    print(f"retro: {fields['change']} [effort={effort}] #{args.id} {args.status}: {resolution}")


LESSON_LEDGER_NAME = "lessons.json"
RUNBOOK_LESSONS = Path("runbook/lessons")
LESSON_LIMIT_EFFORT = 3
LESSON_LIMIT_TOTAL = 5
RUNBOOK_ACTIVE_LIMIT = 25
RUNBOOK_REVIEW_DAYS = 90
LESSON_STATUSES = ("pending", "encoded", "documented", "dismissed", "handed-off")
LESSON_RESOLVE_STATUSES = ("encoded", "documented", "dismissed", "handed-off")
LESSON_CANDIDATES = ("guard", "rule", "runbook")
H1 = re.compile(r"^#\s+(.+?)\s*$", re.MULTILINE)
CJK = re.compile("[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uac00-\ud7af]")
SHA = re.compile(r"^[0-9a-fA-F]{7,40}$")
DATE_TEXT = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")


def lessons_path(home: Path, effort: str) -> Path:
    return home / STATE_ROOT / effort / LESSON_LEDGER_NAME


def load_lessons(path: Path) -> list[dict]:
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        fail(f"cannot read {path}: {error}")
    lessons = data.get("lessons") if isinstance(data, dict) else None
    if not isinstance(lessons, list) or any(not isinstance(item, dict) for item in lessons):
        fail(f"{path}: expected a JSON object with a lessons list")
    return lessons


def save_lessons(path: Path, lessons: list[dict]) -> None:
    atomic_write(
        path, json.dumps({"lessons": lessons}, ensure_ascii=False, indent=2) + "\n"
    )


def lesson_single_line(value: str, label: str) -> str:
    text = value.strip()
    if not text:
        fail(f"{label} must not be empty")
    if "\n" in text or "\r" in text:
        fail(f"{label} must be a single line")
    return text


def pending_lessons_for(home: Path, effort: str | None = None) -> list[dict]:
    states = tracked_states(home)
    names = [effort] if effort else sorted(states)
    result: list[dict] = []
    for name in names:
        if name not in states:
            continue
        result.extend(
            lesson
            for lesson in load_lessons(lessons_path(home, name))
            if lesson.get("status") == "pending"
        )
    return result


def iter_lesson_targets(
    home: Path, change: str | None, effort: str | None
) -> list[tuple[str, str]]:
    if change or effort:
        effort_id, _, fields = resolve_target(home, change, effort)
        return [(effort_id, fields.get("change", "(unknown)"))]
    return [
        (effort_id, fields.get("change", "(unknown)"))
        for effort_id, (_, fields) in tracked_states(home).items()
    ]


def cmd_lesson_add(args: argparse.Namespace) -> None:
    home = project_home()
    effort, _, fields = resolve_target(home, args.change, args.effort)
    title = lesson_single_line(args.title, "--title")
    occurrences: list[str] = []
    for item in args.occurrence or []:
        pointer = lesson_single_line(item, "--occurrence")
        if pointer not in occurrences:
            occurrences.append(pointer)

    path = lessons_path(home, effort)
    lessons = load_lessons(path)
    existing = next(
        (
            lesson
            for lesson in lessons
            if lesson.get("status") == "pending"
            and str(lesson.get("title", "")).lower() == title.lower()
        ),
        None,
    )
    if existing is not None:
        if existing.get("candidate") != args.candidate:
            fail(
                f"pending lesson #{existing.get('id')} exists with candidate "
                f"{existing.get('candidate')!r}; use that candidate or resolve it first"
            )
        before = set(existing.get("occurrences", []))
        added = [pointer for pointer in occurrences if pointer not in before]
        if not added:
            fail(f"pending lesson #{existing.get('id')} already has all of these occurrences")
        existing.setdefault("occurrences", []).extend(added)
        save_lessons(path, lessons)
        print(
            f"lesson: {fields.get('change')} [effort={effort}] #{existing.get('id')} updated "
            f"({len(existing.get('occurrences', []))} occurrence(s))"
        )
        return

    if len(occurrences) < 2:
        fail(
            "a lesson needs at least two distinct occurrence evidence pointers; "
            "a single occurrence stays a normal ticket or defect record"
        )

    if len(pending_lessons_for(home, effort)) >= LESSON_LIMIT_EFFORT:
        fail(
            f"{fields.get('change')} [effort={effort}] already has {LESSON_LIMIT_EFFORT} "
            "pending lessons; resolve or hand off one before adding another"
        )
    if len(pending_lessons_for(home)) >= LESSON_LIMIT_TOTAL:
        fail(
            f"global pending lessons reached {LESSON_LIMIT_TOTAL}; "
            "resolve or hand off one before adding another"
        )
    next_id = max((int(lesson.get("id", 0)) for lesson in lessons), default=0) + 1
    lessons.append(
        {
            "id": next_id,
            "title": title,
            "candidate": args.candidate,
            "occurrences": occurrences,
            "status": "pending",
            "resolution": None,
            "created_at": date.today().isoformat(),
        }
    )
    save_lessons(path, lessons)
    print(
        f"lesson: {fields.get('change')} [effort={effort}] #{next_id} recorded "
        f"({len(occurrences)} occurrence(s), candidate={args.candidate})"
    )


def cmd_lesson_list(args: argparse.Namespace) -> None:
    home = project_home()
    found = False
    for effort, change in iter_lesson_targets(home, args.change, args.effort):
        for lesson in load_lessons(lessons_path(home, effort)):
            if args.status and lesson.get("status") != args.status:
                continue
            found = True
            print(
                f"{change} [effort={effort}] #{lesson.get('id')} [{lesson.get('status')}] "
                f"{lesson.get('title')} candidate={lesson.get('candidate')} "
                f"occurrences={len(lesson.get('occurrences', []))}"
            )
            if lesson.get("resolution"):
                print(f"  resolution: {lesson.get('resolution')}")
    if not found:
        print("no lessons")


def cmd_lesson_pending(args: argparse.Namespace) -> int:
    home = project_home()
    found = False
    for effort, change in iter_lesson_targets(home, args.change, args.effort):
        for lesson in load_lessons(lessons_path(home, effort)):
            if lesson.get("status") != "pending":
                continue
            found = True
            print(
                f"{change} [effort={effort}] #{lesson.get('id')} {lesson.get('title')} "
                f"candidate={lesson.get('candidate')} "
                f"occurrences={len(lesson.get('occurrences', []))}"
            )
    if not found:
        print("no pending lessons")
        return 0
    return 1


def lesson_parse_date(value: object, label: str, issues: list[str]) -> date | None:
    if not isinstance(value, str) or not DATE_TEXT.match(value):
        issues.append(f"{label} must be a YYYY-MM-DD date")
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        issues.append(f"{label} must be a valid YYYY-MM-DD date")
        return None


def runbook_title(text: str) -> str | None:
    match = FRONTMATTER.match(text)
    body = text[match.end() :] if match else text
    heading = H1.search(body)
    return heading.group(1).strip() if heading else None


def validate_runbook_entry(
    path: Path, home: Path, today: date
) -> tuple[list[str], str | None]:
    issues: list[str] = []
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as error:
        return [f"cannot read: {error}"], None
    if CJK.search(text):
        issues.append("runbook lessons must be written in English")
    match = FRONTMATTER.match(text)
    if match is None:
        return issues + ["missing frontmatter"], None
    try:
        data = yaml.load(match.group(1), Loader=FrontmatterLoader)
    except yaml.YAMLError as error:
        return issues + [f"invalid frontmatter: {yaml_error_text(error)}"], None
    if data is None:
        data = {}
    if not isinstance(data, dict):
        return issues + ["frontmatter must be a mapping"], None
    for required in ("areas", "verified_at", "verified_commit", "review_by", "source", "guard"):
        if required not in data:
            issues.append(f"missing frontmatter field {required}")
    areas = data.get("areas")
    if "areas" in data and (
        not isinstance(areas, list)
        or not areas
        or any(not isinstance(item, str) or not item.strip() for item in areas)
    ):
        issues.append("areas must be a non-empty list of strings")
    verified = (
        lesson_parse_date(data.get("verified_at"), "verified_at", issues)
        if "verified_at" in data
        else None
    )
    review = (
        lesson_parse_date(data.get("review_by"), "review_by", issues)
        if "review_by" in data
        else None
    )
    if verified and review:
        if review <= verified:
            issues.append("review_by must be after verified_at")
        elif (review - verified).days > RUNBOOK_REVIEW_DAYS:
            issues.append(
                f"review_by must be within {RUNBOOK_REVIEW_DAYS} days of verified_at"
            )
    if verified and verified > today:
        issues.append("verified_at cannot be in the future")
    if review and review < today:
        issues.append(f"review overdue since {review.isoformat()}")
    commit = data.get("verified_commit")
    if "verified_commit" in data and (
        not isinstance(commit, str) or not (commit == "none" or SHA.match(commit))
    ):
        issues.append("verified_commit must be a commit SHA or 'none'")
    source = data.get("source")
    if "source" in data and (
        not isinstance(source, str) or not source.strip() or "\n" in source or "\r" in source
    ):
        issues.append("source must be a non-empty single-line pointer")
    guard = data.get("guard")
    if "guard" in data:
        if not isinstance(guard, str) or not guard.strip() or "\n" in guard or "\r" in guard:
            issues.append("guard must be a path or 'none'")
        elif guard != "none":
            guard_path = Path(guard)
            if guard_path.is_absolute() or ".." in guard_path.parts:
                issues.append("guard must be a relative path inside the project home")
            elif not (home / guard_path).exists():
                issues.append(f"guard path does not exist: {guard}")
    body = text[match.end() :]
    title = runbook_title(text)
    if not title:
        issues.append("missing H1 failure class")
    for heading in ("Check", "Action"):
        content = section(body, heading)
        if content is None:
            issues.append(f"missing section: ## {heading}")
        elif not content.strip():
            issues.append(f"empty section: ## {heading}")
    return issues, title


def runbook_issues(home: Path, today: date) -> list[str]:
    issues: list[str] = []
    root = home / RUNBOOK_LESSONS
    files: list[Path] = []
    if root.is_dir():
        files = sorted(
            path
            for path in root.iterdir()
            if path.is_file() and path.suffix == ".md" and path.name != "README.md"
        )
    if len(files) > RUNBOOK_ACTIVE_LIMIT:
        issues.append(
            f"active runbook has {len(files)} lessons; budget is {RUNBOOK_ACTIVE_LIMIT}; "
            "retire or merge one"
        )
    titles: dict[str, str] = {}
    for path in files:
        entry_issues, title = validate_runbook_entry(path, home, today)
        for message in entry_issues:
            issues.append(f"{RUNBOOK_LESSONS / path.name}: {message}")
        if title:
            key = " ".join(title.lower().split())
            if key in titles:
                issues.append(
                    f"{RUNBOOK_LESSONS / path.name}: duplicate failure class with {titles[key]}"
                )
            else:
                titles[key] = path.name
    return issues


def cmd_lesson_runbook_check(_args: argparse.Namespace) -> int:
    home = project_home()
    issues = runbook_issues(home, date.today())
    if issues:
        for issue in issues:
            print(f"runbook issue: {issue}")
        return 1
    root = home / RUNBOOK_LESSONS
    count = 0
    if root.is_dir():
        count = len(
            [
                path
                for path in root.iterdir()
                if path.is_file() and path.suffix == ".md" and path.name != "README.md"
            ]
        )
    print(f"runbook ok: {count} active lesson(s)")
    return 0


def validate_documented_resolution(home: Path, resolution: str) -> str:
    path_text = lesson_single_line(resolution, "--resolution")
    if " " in path_text:
        fail("documented --resolution must be a single runbook lesson path")
    relative = Path(path_text)
    if relative.is_absolute() or ".." in relative.parts:
        fail("documented --resolution must be a relative path under runbook/lessons/")
    if (
        relative.parts[:2] != ("runbook", "lessons")
        or relative.suffix != ".md"
        or relative.name == "README.md"
    ):
        fail("documented --resolution must name runbook/lessons/<slug>.md")
    target = home / relative
    if not target.is_file():
        fail(f"runbook lesson does not exist: {path_text}")
    issues, _ = validate_runbook_entry(target, home, date.today())
    if issues:
        fail(f"runbook lesson {path_text} is invalid: " + "; ".join(issues))
    return path_text


def cmd_lesson_resolve(args: argparse.Namespace) -> None:
    home = project_home()
    effort, _, fields = resolve_target(home, args.change, args.effort)
    if fields.get("stage") != "retro":
        fail(
            f"{fields.get('change')} [effort={effort}] is stage={fields.get('stage')}; "
            "lessons resolve only in the retro stage"
        )
    path = lessons_path(home, effort)
    lessons = load_lessons(path)
    lesson = next((item for item in lessons if item.get("id") == args.id), None)
    if lesson is None:
        fail(f"{fields.get('change')} [effort={effort}] has no lesson #{args.id}")
    current = lesson.get("status")
    if current not in ("pending", "handed-off"):
        fail(f"lesson #{args.id} is already {current}")
    if current == "handed-off" and args.status == "handed-off":
        fail(f"lesson #{args.id} is already handed-off; resolve it to encoded, documented, or dismissed")
    resolution = args.resolution.strip()
    if args.status == "documented":
        resolution = validate_documented_resolution(home, resolution)
    else:
        resolution = lesson_single_line(resolution, "--resolution")
    lesson["status"] = args.status
    lesson["resolution"] = resolution
    lesson["resolved_at"] = date.today().isoformat()
    save_lessons(path, lessons)
    print(
        f"lesson: {fields.get('change')} [effort={effort}] #{args.id} "
        f"{args.status}: {resolution}"
    )


def cmd_doctor(args: argparse.Namespace) -> None:
    home = project_home()
    try:
        config = load_config(home)
    except ConfigError as error:
        fail(str(error))
    webhook = config["webhook"]
    print(f"project home: {home}")
    print(f"config: {home / '.vibe' / 'config.toml'}")
    print(f"worktree root: {config['worktree']['root']}")
    print(f"default_max_parallel_agents: {config['implement']['default_max_parallel_agents']}")
    print(f"webhook url: {'configured' if webhook['url'].strip() else 'not configured'}")
    print(f"webhook token: {'configured' if webhook['token'] else 'not configured'}")
    print(f"webhook timeout_seconds: {webhook['timeout_seconds']}")
    print(f"webhook enabled_events: {', '.join(webhook['enabled_events']) or '(none)'}")


def cmd_webhook(args: argparse.Namespace) -> None:
    home = project_home()
    pointers: dict[str, str] = {}
    for item in args.pointer or []:
        if "=" not in item:
            fail(f"--pointer expects key=value, got {item!r}")
        key, value = (part.strip() for part in item.split("=", 1))
        if not key or not value:
            fail(f"--pointer expects non-empty key and value, got {item!r}")
        pointers[key] = value
    context = {
        "effort": args.effort,
        "change": args.change,
        "repo": home.name,
        "stage": args.stage,
        "round": args.round,
        "pointers": pointers,
        "from_stage": args.from_stage,
        "to_stage": args.to_stage,
        "interruption_reason": args.interruption_reason,
        "head": args.head,
        "pr": args.pr,
        "run": args.run,
    }
    try:
        payload = build_payload(args.event, context)
        if args.dry_run:
            config = load_config(home)
            result = {
                "enabled": args.event in config["webhook"]["enabled_events"],
                "url_configured": bool(config["webhook"]["url"].strip()),
                "payload": payload,
            }
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return
        status, detail = deliver(home, payload)
    except ConfigError as error:
        fail(str(error))
    print(
        f"webhook: event={args.event} event_id={payload['event_id']} "
        f"status={status} detail={detail}"
    )


def add_target_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--change", help="current change name; resolves the effort tracking it")
    parser.add_argument("--effort", help="immutable effort id; optional alternative to --change")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Track vibe-mode effort state, implement-stage rounds, candidate registry, "
            "dependency frontier, webhook events, and retro candidates in the "
            "project home progress area."
        ),
        epilog=(
            "Project home is discovered upward from .vibe/config.toml; project paths resolve "
            "from its directory. "
            "State is stored under <project-home>/progress/vibe/<effort-id>/; "
            "stages are change, implement, integrating, retro, and done. "
            "The change stage writes max_parallel_agents from the project home's local "
            ".vibe/config.toml; init and set read the default budget from it. "
            "Waiting events are user-decision-required, round-ready-for-review, "
            "implementation-interrupted, and post-merge-attention-required; webhook delivery "
            "is logged to progress/vibe/<effort>/hooks.log. "
            "show prints a recovery projection by default; use show --full for the raw state.md. "
            "Commands resolve an effort from its current change name, and creating an effort requires explicit authorization. "
            "Use prune for done states or remove --change <change>."
        ),
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("status", help="show tracked efforts, dependency frontier, blocked changes, and recommendation")
    sub.add_parser("list", help="list tracked effort states")
    sub.add_parser("prune", help="remove state directories whose stage is done")
    sub.add_parser("doctor", help="show effective project-home config with webhook secrets masked")

    webhook = sub.add_parser("webhook", help="build or deliver one webhook event payload")
    webhook.add_argument("--event", required=True, choices=KNOWN_EVENTS)
    webhook.add_argument("--dry-run", action="store_true", help="print the payload without network access")
    webhook.add_argument("--effort")
    webhook.add_argument("--change")
    webhook.add_argument("--stage")
    webhook.add_argument("--round")
    webhook.add_argument("--from-stage", dest="from_stage")
    webhook.add_argument("--to-stage", dest="to_stage")
    webhook.add_argument("--interruption-reason", dest="interruption_reason")
    webhook.add_argument("--head")
    webhook.add_argument("--pr")
    webhook.add_argument("--run")
    webhook.add_argument("--pointer", action="append", metavar="KEY=VALUE", help="recovery pointer; repeatable")

    remove = sub.add_parser("remove", help="remove one local state directory")
    add_target_args(remove)
    remove.add_argument("--force", action="store_true", help="discard non-done state")

    rename = sub.add_parser("rename", help="update a tracked change pointer after its directory is renamed")
    rename.add_argument("--old", required=True, help="current tracked change name")
    rename.add_argument("--new", required=True, help="new change directory name")

    show = sub.add_parser(
        "show",
        help="print one tracked effort recovery projection (or the raw state.md with --full)",
    )
    add_target_args(show)
    show.add_argument(
        "--full",
        action="store_true",
        help="print the raw state.md unchanged, including full history",
    )

    init = sub.add_parser("init", help="initialize tracking for a committed change")
    init.add_argument("--change", required=True)
    init.add_argument("--stage", required=True, choices=STAGES)
    init.add_argument("--round", metavar="N", help="initial round for stage implement (default 0)")
    init.add_argument("--status", default="active", choices=STATUSES)
    init.add_argument("--goal")
    init.add_argument("--next")
    init.add_argument("--parent", help="parent change name or effort id for a split successor")

    update = sub.add_parser(
        "set",
        help=(
            "update stage, round, status, concurrency budget, waiting event, next action, "
            "interruption, or pointers"
        ),
    )
    add_target_args(update)
    update.add_argument("--stage", choices=STAGES)
    update.add_argument(
        "--round",
        metavar="N",
        help="implement-stage round number; validated against published spec--implement-<N> tickets",
    )
    update.add_argument("--status", choices=STATUSES)
    update.add_argument("--next")
    update.add_argument("--goal")
    update.add_argument(
        "--max-parallel-agents",
        metavar="N",
        help="effective concurrency budget for this effort (positive integer; allowed in any stage)",
    )
    update.add_argument(
        "--waiting-event",
        choices=WAITING_EVENTS,
        help=(
            "structured event awaiting user attention; 'none' clears the waiting reason "
            "and emits a webhook for other non-none values"
        ),
    )
    update.add_argument(
        "--waiting-reason",
        help="non-empty reason required when --waiting-event is not none",
    )
    update.add_argument("--interrupt", help="reason for an interruption; implies status interrupted")
    update.add_argument("--pointer", action="append", help="key=value pointer update; repeatable")
    update.add_argument("--note", help="history note")
    update.add_argument(
        "--confirm-transition",
        action="store_true",
        help="record explicit user approval for a stage transition",
    )
    update.add_argument(
        "--confirm-done",
        action="store_true",
        help="explicitly confirm closing a completed retrospective workflow to done",
    )

    candidate_intake = sub.add_parser(
        "candidate-intake", help="register pending user requirements and existing issues as candidates"
    )
    add_target_args(candidate_intake)
    candidate_intake.add_argument(
        "--requirement", action="append", help="one-line requirement or feedback summary; repeatable"
    )
    candidate_intake.add_argument(
        "--issue", action="append", type=int, help="existing Gitea issue number; repeatable"
    )

    def add_candidate_decision_args(parser: argparse.ArgumentParser, creating: bool) -> None:
        add_target_args(parser)
        parser.add_argument("--id", dest="candidate_id", required=True, help="candidate ID from candidate-intake")
        if creating:
            parser.add_argument("--disposition", required=True, choices=CANDIDATE_OUTCOMES)
        else:
            parser.add_argument("--disposition", choices=CANDIDATE_OUTCOMES)
        parser.add_argument("--category", choices=CANDIDATE_CATEGORIES)
        parser.add_argument("--summary", help="refined one-line candidate summary")
        parser.add_argument("--evidence", help="evidence pointer or 'none'")
        parser.add_argument("--reason", help="reason for not doing it now, or 'none'")
        parser.add_argument("--impact", help="impact or future consequence, or 'none'")
        parser.add_argument("--exit-ticket", help="ticket ID receiving this candidate")
        parser.add_argument("--exit-issue", type=int, help="Gitea issue number receiving this candidate")
        parser.add_argument("--exit-idea", help="idea filename receiving this candidate")
        parser.add_argument("--exit-out-of-scope", help="out-of-scope path receiving this candidate")
        parser.add_argument("--blocked-by", help="comma-separated current candidate IDs, or 'none'")

    candidate_record = sub.add_parser(
        "candidate-record", help="record a pending candidate's first disposition"
    )
    add_candidate_decision_args(candidate_record, creating=True)

    candidate_update = sub.add_parser(
        "candidate-update", help="revise a decided candidate's disposition, fields, exit, or blockers"
    )
    add_candidate_decision_args(candidate_update, creating=False)

    candidate_list = sub.add_parser("candidate-list", help="list candidates in candidates.md")
    add_target_args(candidate_list)
    candidate_list.add_argument("--disposition", choices=CANDIDATE_DISPOSITIONS)

    candidate_export = sub.add_parser(
        "candidate-export", help="print the candidate registry as JSON"
    )
    add_target_args(candidate_export)
    candidate_export.add_argument("--id", dest="candidate_id", help="restrict the export to one candidate")

    retro_add = sub.add_parser("retro-add", help="record a retro candidate during the retro stage")
    add_target_args(retro_add)
    retro_add.add_argument("--title", required=True)
    retro_add.add_argument("--destination", required=True, choices=RETRO_DESTINATIONS)
    retro_add.add_argument("--evidence")

    retro_list = sub.add_parser("retro-list", help="list retro candidates")
    add_target_args(retro_list)
    retro_list.add_argument("--status", choices=RETRO_STATUSES)

    retro_resolve = sub.add_parser("retro-resolve", help="complete or reject a retro candidate")
    add_target_args(retro_resolve)
    retro_resolve.add_argument("--id", type=int, required=True)
    retro_resolve.add_argument("--status", required=True, choices=("completed", "rejected"))
    retro_resolve.add_argument("--resolution", required=True)

    lesson_add = sub.add_parser(
        "lesson-add", help="record a recurring failure lesson (>=2 distinct occurrences) in the effort ledger"
    )
    add_target_args(lesson_add)
    lesson_add.add_argument("--title", required=True, help="failure class")
    lesson_add.add_argument("--candidate", required=True, choices=LESSON_CANDIDATES, help="proposed durable form")
    lesson_add.add_argument("--occurrence", action="append", help="evidence pointer; repeat at least twice")

    lesson_list = sub.add_parser("lesson-list", help="list lessons in one or all tracked efforts")
    add_target_args(lesson_list)
    lesson_list.add_argument("--status", choices=LESSON_STATUSES)

    lesson_pending = sub.add_parser(
        "lesson-pending", help="list pending lessons and exit nonzero when any remain"
    )
    add_target_args(lesson_pending)

    lesson_resolve = sub.add_parser(
        "lesson-resolve", help="resolve a pending or handed-off lesson during the retro stage"
    )
    add_target_args(lesson_resolve)
    lesson_resolve.add_argument("--id", type=int, required=True, help="lesson ID from lesson-list")
    lesson_resolve.add_argument("--status", required=True, choices=LESSON_RESOLVE_STATUSES)
    lesson_resolve.add_argument(
        "--resolution", required=True, help="verifier path, runbook lesson path, reason, or pointer"
    )

    lesson_runbook_check = sub.add_parser(
        "lesson-runbook-check", help="validate the active runbook lesson files"
    )

    args = parser.parse_args()
    if args.command == "status":
        cmd_status(args)
    elif args.command == "list":
        cmd_list(args)
    elif args.command == "prune":
        cmd_prune(args)
    elif args.command == "doctor":
        cmd_doctor(args)
    elif args.command == "webhook":
        cmd_webhook(args)
    elif args.command == "remove":
        cmd_remove(args)
    elif args.command == "rename":
        cmd_rename(args)
    elif args.command == "show":
        cmd_show(args)
    elif args.command == "init":
        cmd_init(args)
    elif args.command == "set":
        cmd_set(args)
    elif args.command == "candidate-intake":
        cmd_candidate_intake(args)
    elif args.command == "candidate-record":
        write_candidate_decision(args, creating=True)
    elif args.command == "candidate-update":
        write_candidate_decision(args, creating=False)
    elif args.command == "candidate-list":
        cmd_candidate_list(args)
    elif args.command == "candidate-export":
        cmd_candidate_export(args)
    elif args.command == "retro-add":
        cmd_retro_add(args)
    elif args.command == "retro-list":
        cmd_retro_list(args)
    elif args.command == "retro-resolve":
        cmd_retro_resolve(args)
    elif args.command == "lesson-add":
        cmd_lesson_add(args)
    elif args.command == "lesson-list":
        cmd_lesson_list(args)
    elif args.command == "lesson-pending":
        return_code = cmd_lesson_pending(args)
        if return_code:
            raise SystemExit(return_code)
    elif args.command == "lesson-resolve":
        cmd_lesson_resolve(args)
    elif args.command == "lesson-runbook-check":
        return_code = cmd_lesson_runbook_check(args)
        if return_code:
            raise SystemExit(return_code)
    else:  # pragma: no cover - argparse enforces choices
        fail(f"unknown command: {args.command}")


if __name__ == "__main__":
    main()
