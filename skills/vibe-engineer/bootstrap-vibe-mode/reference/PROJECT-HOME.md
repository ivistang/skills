# Vibe-mode project home scheme

A project home is the project root repository. It owns project artifacts and agent consensus; code lives in separate repositories and their linked worktrees. All documentation files are written or semantically merged by the agent from templates; the script only creates fixed directories.

## Files

- `README.md` — short English entry (template: [templates/README.md](../templates/README.md)): project root purpose plus a link to `PROJECT-MAP.md`.
- `AGENTS.md` — user-owned agent manual. Use [templates/AGENTS-SECTION.md](../templates/AGENTS-SECTION.md) for the top intro and `## Agent skills` sections; `Issue tracker`, `Domain docs`, and `Vibe Mode` are required. Update matching sections in place, add missing ones, and preserve all other lines. Never overwrite the whole file without explicit approval.
- `PROJECT-MAP.md` — English Markdown merged semantically from the current file and actual paths: one `# Project Artifacts` heading containing a code block of fixed folders and entry files, path plus `#` comment; user-managed hidden directories omitted. Skeleton: [templates/PROJECT-MAP.md](../templates/PROJECT-MAP.md). Repository/worktree pairing is path-based and not repeated in the map.

## Repository layout

Repository checkouts live under `repos/<pair-name>/`, each paired with linked worktrees named flat under `worktrees/<pair-name>--<branch-sanitized>`. The pairing is derived from the directory-name prefix, with no config file and no primary repository; several pairs may point to the same repository on different branches.

```text
repos/<pair-name>/                    # Repository checkout
worktrees/<pair-name>--<branch>/      # Linked worktrees for that checkout's repository
```

## Fixed layout

```text
AGENTS.md              # Agent operating manual for this project home
README.md              # Short project home entry point
PROJECT-MAP.md         # This map of fixed folders and entry files
changes/               # Spec change lifecycle (active and archive); single source
specs/                 # Delivered current specs by capability; single source
out-of-scope/          # Out-of-scope rulings and decisions
domains/               # Domain knowledge; start at architecture-map.md / glossary-map.md
workflow/              # Execution norms: vibe/, testing.md
runbook/               # Operational troubleshooting notes; index in runbook/README.md
notes/                 # Non-authoritative notes: research/ (dated), idea/
progress/              # Local process records: vibe/<effort-id>/, handoffs/
tmp/                   # Local one-off artifacts; disposable, never for handoff
```

Project-specific content docs such as `PRODUCT.md` and `ROADMAP.md` are not fixed bootstrap files; do not create them. List them in the map only when they exist in the project root.

## Directory ownership

The bootstrap script creates all fixed project-home directories: `changes/`, `specs/`, `out-of-scope/`, `domains/`, `workflow/`, `runbook/`, `notes/` (with `research/` and `idea/`), `progress/` (with `handoffs/`), and `tmp/`. `progress/vibe/<effort-id>/` is created by `vibe-mode` when an effort is initialized. Code repositories, worktrees, and content docs such as `PRODUCT.md` and `ROADMAP.md` are not created.

## Rules carried by the AGENTS top intro

- Repository checkouts live under `repos/<pair-name>/` and worktrees flat under `worktrees/<pair-name>--<branch-sanitized>`; pairs are independent with no primary repository.
- Code repositories and worktrees do not store `changes/`, `specs/`, or `domains/`; edit domain docs only in the project home.
- `progress/` holds local gitignored process records; `tmp/` holds disposable one-off artifacts only and is never for handoff or cross-session recovery.
- Hidden user-managed directories are not part of the project map.
