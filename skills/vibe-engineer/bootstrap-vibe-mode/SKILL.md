---
name: bootstrap-vibe-mode
description: "Bootstrap or refresh a vibe-mode project home: create fixed folders, write README.md and AGENTS.md, and semantically merge PROJECT_MAP.md."
disable-model-invocation: true
---

# Bootstrap Vibe Mode

Scaffold or refresh this directory as a vibe-mode project home. Run from the project root. The fixed layout and file contracts live in [reference/PROJECT-HOME.md](reference/PROJECT-HOME.md).

**Never overwrite an existing file silently.** Read the existing file, show the proposed change, and ask the user's intent before editing it. This applies to `README.md`, `PROJECT_MAP.md`, and `AGENTS.md`.

## Process

### 1. Explore

Read the current root: existing `README.md`, `PROJECT_MAP.md`, `AGENTS.md`, fixed directories, repository checkouts under `repos/<pair-name>/`, worktree directories under `worktrees/<pair-name>--<branch-sanitized>`, and any project-specific docs such as `PRODUCT.md` or `ROADMAP.md`. Identify missing fixed directories and user edits that must survive.

Check repository layout against the `repos/<pair-name>/` and `worktrees/<pair-name>--<branch-sanitized>` convention; note existing pairs and any missing or misnamed entries. There is no primary repository; pairs are independent and may point to the same repository on different branches.

End when you know the existing files, repository layout, missing fixed directories, and what the user already owns.

### 2. Confirm intent

Ask the user what they want for every existing file before changing it. Present:

- repository pairs (`repos/<pair-name>/` + `worktrees/<pair-name>--<branch-sanitized>`), current vs proposed;
- missing directories to create;
- for each existing file: keep / update specific parts / semantically merge / replace (replace only if explicitly requested);
- the AGENTS section to insert or update.

Confirm the required AGENTS facts — issue tracker host and label vocabulary, domain docs authority, and vibe-mode workflow pointers — when the directory does not already settle them. Ask only for values that remain open; never infer permission to overwrite from an earlier run.

End when the user approves the changes file by file.

### 3. Create fixed directories

Run:

```bash
python3 -I <skill-base-dir>/scripts/bootstrap_dirs.py --root <project-home> [--dry-run]
```

It creates missing project-home directories: `changes/`, `specs/`, `out-of-scope/`, `domains/`, `workflow/`, `runbook/`, `notes/` (with `research/` and `idea/`), `progress/` (with `handoffs/`), and `tmp/`. It does not create code repositories, worktrees, `progress/vibe/<effort-id>/` (vibe-mode creates that on effort init), or content docs such as `PRODUCT.md` and `ROADMAP.md`.

End when the script exits 0 and reports the directories present.

### 4. Write or merge files

- `README.md`: write from [templates/README.md](templates/README.md) if missing; if present, keep its title and change only the approved parts.
- `PROJECT_MAP.md`: semantically merge. Preserve existing wording and user edits; add missing fixed entries, update stale descriptions, and remove entries only for paths that no longer exist. Use [templates/PROJECT_MAP.md](templates/PROJECT_MAP.md) when creating it. Keep the file to the single `# Project Artifacts` code block. Include project-specific files such as `PRODUCT.md` only when they actually exist at the root; never create them.
- `AGENTS.md`: use [templates/AGENTS-SECTION.md](templates/AGENTS-SECTION.md) for the top intro and `## Agent skills` sections. **Issue tracker, Domain docs, and Vibe Mode must exist**; update matching sections in place, add missing ones, preserve every existing user edit and unrelated line. Use the English skeleton and never overwrite the whole file without explicit approval.

End when each file matches the approved plan and no unrelated content changed.

### 5. Verify

Read back the changed files and `git diff --stat`. Confirm: fixed directories exist; README is the short entry; MAP is the single `# Project Artifacts` code block and reflects real paths; AGENTS has an accurate top intro plus the required Issue tracker, Domain docs, and Vibe Mode sections and its other Agent skills sections; repository paths follow the `repos/<pair-name>/` and `worktrees/<pair-name>--<branch-sanitized>` convention.

End when the readback matches the approved plan and no unrelated file changed.
