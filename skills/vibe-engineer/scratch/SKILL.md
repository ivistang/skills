---
name: scratch
description: Manage worktree-local .scratch directories, artifact inventory, integration handoff, and dated main-worktree retention.
---

# Scratch

This skill is designed around Git primary checkouts, linked worktrees, and branch identities. `init` and `list` also work in plain directories without Git. `handoff` and `retain` accept plain directories too; when branch inference is unavailable, warn the user and request an explicit `--branch` instead of rejecting the directory solely because it is not a Git checkout.

`.scratch/` is entirely local to a worktree and never enters Git. Use these directory forms:

```text
.scratch/
├─ local/                         # Produced by the current worktree
│  ├─ tests/
│  ├─ artifacts/
│  ├─ tmp/
│  └─ vibe/        # Local workflow state owned by vibe-mode
├─ <change>/<branch>/             # Implementation evidence handed to integration
│  ├─ tests/
│  └─ artifacts/
└─ YYYY-MM-DD-<change>/<branch>/  # Dated evidence retained in the main worktree
   ├─ tests/
   └─ artifacts/
```

`<branch>` is the branch that originally produced the evidence, with `/` replaced by `-`. Handoff assigns the implementation branch. Retention preserves an existing source branch; retaining integration `local/` assigns the integration branch instead. The retention date uses the local calendar date and never replaces the branch identity.

Handoff and retention copy only `tests` by default, with `artifacts` as an explicit option. `tmp` and `vibe` stay local. Copies replace only the selected target categories and leave sources in place. Scratch disappears with its owning worktree; dated main copies are explicit local retention rather than shared Git history.

Generic structure and operations are defined above. Repository-specific scratch integration such as public test recipes, quality gates, CI artifact paths, and review-flow conventions lives in the repository's own docs; read it only when needed.

Resolve `<skill-dir>` as the absolute directory containing this `SKILL.md`. Run scripts with `python3 -I`; directory arguments may name primary checkouts, linked worktrees, or plain directories used as scratch roots.

## Initialize

```bash
python3 -I <skill-dir>/scripts/scratch-init.py <worktree>
```

Prepare a worktree for scratch use without clearing existing content. Done when the local categories exist and scratch is ignored.

## Inventory

```bash
python3 -I <skill-dir>/scripts/scratch-list.py [worktree]
```

List local and named tests, artifacts, tmp, and vibe categories with file counts, sizes, and totals. The worktree defaults to the current directory. This operation is read-only.

## Hand off

```bash
python3 -I <skill-dir>/scripts/scratch-handoff.py \
  [--branch <branch>] \
  <implementation-worktree> <integration-worktree> <change> [tests] [artifacts]
```

Copy local categories into `.scratch/<change>/<implementation-branch>/`. Omit categories to copy only tests. Pass `--branch` when the implementation branch cannot be inferred from Git. Done when the named targets reflect the selected source categories, stale target files are gone, and the implementation source remains in place.

## Retain

```bash
python3 -I <skill-dir>/scripts/scratch-retain.py \
  [--branch <branch>] \
  <integration-worktree> <main-worktree> <change> <source-branch|local> [tests] [artifacts]
```

Copy evidence into `.scratch/YYYY-MM-DD-<change>/<branch>/` in the main worktree. A source branch keeps its identity and needs no Git metadata. For `local`, pass `--branch` when the integration branch cannot be inferred. Done when the dated targets contain the selected categories and the source branch component is unchanged.
