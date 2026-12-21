---
name: worktree
description: Create, discover, bootstrap, and remove linked worktrees with worktrunk (wt) under this project's layout.
---

# Worktree

Use worktrunk (`wt`) for linked worktrees and branches. Never use `wt merge`, and never move a worktree directory manually; use `wt` or `git worktree move`. If worktree metadata is already broken, repair it with `git worktree repair <path>` from the repository checkout.

## Layout

Repository checkouts live under `repos/<pair-name>/`. Linked worktree locations are owned by worktrunk (`wt`) and discovered with `wt list`; do not assume or hardcode a worktree directory. The project-home `.vibe/config.toml` records the expected worktree root (`[worktree] root`).

- Install worktrunk if `wt` is missing (for example `cargo install worktrunk`).
- Configure `worktree-path` in `~/.config/worktrunk/config.toml` (or its `[projects."<id>"]` entry) so it targets the project's `[worktree] root`; worktrunk ignores `worktree-path` in repo `.config/wt.toml`.
- `wt list` discovers existing worktrees and their paths.
- Create worktrees with `wt`; never place them in `/tmp` or ad hoc paths.

## Operations

### Create or attach

```bash
wt switch --create <branch> -b <base>
wt switch <branch>
```

- Use `-b <base>` to base a new branch on a non-default branch; the default base is the main branch.
- Use `wt switch <branch>` when the branch already exists.

### Bootstrap

- On first use of project hooks on a machine, approve once: `wt config approvals add --yes`.
- Dependencies are installed by the post-start hook when the worktree is created. If a command reports missing dependencies, run `wt hook post-start` (idempotent).

### Remove

```bash
wt remove <branch>
```

- A dirty worktree is refused.
- A merged branch is removed with its branch; an unmerged branch is kept.
- Delete a remote branch manually with `git push origin --delete <branch>`.

## Branch and topology rules

- Keep the repository's main checkout on `main`; never check out an integration branch there.
- Integration branches: `change/<change-name>`.
- Work branches: `<type>/<change-name>-t<ticket>` or `<type>/<slug>`; `<type>` is one of `feat`, `fix`, `docs`, `refactor`, `test`, `chore`, `build`, `ci`, `perf`, `style`.
- Keep branch names flat; do not nest one branch under another (for example, no `change/x/ticket`).
- Merge with `git merge --no-ff` in the integration worktree; do not use `wt merge`.
