---
name: bootstrap-vibe-mode
description: "Bootstrap or refresh a vibe-mode project home: create fixed folders and config, initialize the project-local qmd index for idea, research, domains, specs, kb, and lessons, write README.md and AGENTS.md, and semantically merge PROJECT_MAP.md."
disable-model-invocation: true
---

# Bootstrap Vibe Mode

Scaffold or refresh this directory as a vibe-mode project home. Run from the project home root.

**Get explicit user approval before overwriting an existing file.**

## 1. Create fixed directories and local config

Confirm the worktree root with the user (default `repos/.worktrees`); pass `--worktree-root <path>` when creating `.vibe/config.toml`, or edit an existing config with user approval. Run:

```bash
python3 -B <skill-base-dir>/scripts/bootstrap_dirs.py --root <project-home> [--dry-run]
python3 -B <skill-base-dir>/scripts/vibe-init --root <project-home> [--worktree-root <path>] [--dry-run]
```

`bootstrap_dirs.py` creates the fixed project-home directories and skips existing ones. `vibe-init` creates `.vibe/config.toml` from its template and the configured worktree root, and ensures `.vibe/config.toml` is listed in `.gitignore`; it also prints repo pairs with worktree counts from the configured root. Role instruction files are created on demand by `orchestration.py delegate`, not during bootstrap. The bootstrap scripts check that the running `python3` can import PyYAML, which the skill scripts require, and fail with an installation hint when it is missing. Existing files are left untouched. Remind the user to install worktrunk (`wt`, for example `cargo install worktrunk`) and configure its user-level `worktree-path` to match the configured `worktree.root`.

## 2. Write or merge files

Read existing `README.md`, `PROJECT_MAP.md`, and `AGENTS.md`. For each existing file, show the proposed change and get the user's decision on keeping it, updating specific parts, semantically merging, or replacing it (replace only if explicitly requested). When the directory does not already settle them, confirm the required AGENTS facts — issue tracker host, label vocabulary or its owning skill, domain docs authority, and vibe-mode workflow pointers.

Create missing files from [templates/README.md](templates/README.md), [templates/PROJECT-MAP.md](templates/PROJECT-MAP.md), and [templates/AGENTS-SECTION.md](templates/AGENTS-SECTION.md); create a missing runbook index from [templates/runbook-README.md](templates/runbook-README.md); update existing files in place per the approved plan. `README.md` is the short English entry linking `PROJECT_MAP.md`; `PROJECT_MAP.md` is the single `# Project Artifacts` code block reflecting real paths with hidden directories omitted; `AGENTS.md` keeps the required Issue tracker, Domain docs, and Vibe Mode sections and preserves unrelated lines; under its Agent skills sections, ensure a short pointer to the `project-docs` skill for searching indexed project-home docs. Lessons are discovered through their files and the `lessons` QMD collection (`project-docs`), without a README index; lesson ledgers and durable lesson writes belong to vibe-mode (`vibe-mode/reference/LESSONS.md`).

## 3. Initialize the project-local qmd index

After the fixed directories exist, initialize or verify the project-local `.qmd/` index with six collections:

| Collection | Directory |
|---|---|
| `idea` | `notes/idea/` |
| `research` | `notes/research/` |
| `domains` | `domains/` |
| `specs` | `specs/` |
| `kb` | `runbook/kb/` |
| `lessons` | `runbook/lessons/` |

```bash
python3 -B <skill-base-dir>/scripts/qmd-init --root <project-home> [--dry-run]
```

The script runs `qmd init` when the project-local index is missing, keeps `.qmd/` in the project-home `.gitignore`, writes all six collections into `.qmd/index.yml` with `README.md` ignored, removes the legacy whole-directory `runbook` and `notes` collections, runs `qmd update`, and verifies every collection path. It is idempotent and skips with a message when the `qmd` CLI is unavailable. A qmd index tolerates an empty folder. Use the `qmd` skill for embedding and search maintenance.

## 4. Verify

Read back the changed files and `git diff --stat`. Confirm: fixed directories exist; `.vibe/config.toml` and the configured worktree root exist and `.vibe/config.toml` is gitignored; README is the short entry; MAP is the single `# Project Artifacts` code block and reflects real paths; the runbook index exists, `.qmd/` is gitignored, and the project-local qmd index has `idea`, `research`, `domains`, `specs`, `kb`, and `lessons` collections over their exact directories with `README.md` ignored when qmd is installed; AGENTS has an accurate top intro plus the required Issue tracker, Domain docs, and Vibe Mode sections and its other Agent skills sections; repository checkouts follow the `repos/<pair-name>/` convention and linked worktrees are discovered through worktrunk.
