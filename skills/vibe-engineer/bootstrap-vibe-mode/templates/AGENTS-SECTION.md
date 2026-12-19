# AGENTS.md template

Use this skeleton for a new `AGENTS.md`, or update the matching parts of an existing one in place. Replace `<Project>` and `<tracker-host>`. **Issue tracker, Domain docs, and Vibe Mode are required sections** in every bootstrapped `AGENTS.md`; do not omit them. Keep the skeleton in English. Preserve every existing user edit and unrelated section; never overwrite the whole file without explicit approval.

```markdown
# <Project> project home

This directory manages <Project> project specs, domain consensus, and workflows; see `PROJECT_MAP.md` for the project artifact map.

Repository checkouts live under `repos/<pair-name>/`; their linked worktrees live flat under `worktrees/<pair-name>--<branch-sanitized>`. Pairs are independent with no primary repository; multiple pairs may point to the same repository on different branches. Before implementing or investigating a codebase, read the relevant repository's `AGENTS.md` first and run commands from that code tree root.

## Agent skills

### Issue tracker

Issues use Gitea Issues at <tracker-host>; `gitea-cli` handles `tea` operations and `issue-tracker` owns ticket semantics. The repository name follows the current Git remote.

Category labels are `bug`/`enhancement`, and state labels are `needs-triage`/`needs-info`/`ready-for-agent`/`ready-for-human`/`wontfix`; every triaged issue carries one category and one state label, with the mapping in `issue-tracker`'s `reference/ISSUE-LABEL.md`. The Rework candidate ledger lives in the effort's `triage-record.md`, and the process is carried by the `triage` and `rework-spec` skills.

### Domain docs

`domains/` is the sole authority for domain knowledge; invoke the `domain-modeling` skill and run its validation script before writing or revising a glossary, architecture doc, or ADR. Non-authoritative research and ideas live in `notes/`; when they become authoritative, promote them by type to `changes/`, `specs/`, `domains/`, `out-of-scope/`, or a ticket.

### Vibe Mode

Use the `worktree` skill for worktrees and branches; it owns worktree layout, branch rules, and merge discipline. `implement-spec` and `rework-spec` own the PR lifecycle; repository operation entry points live in `workflow/vibe/`.

### Scratch and Worktree

Use the `scratch` skill for temporary artifacts and scenario probes; worktree operations use the `worktree` skill and probe handoff/review wiring lives in `workflow/testing.md`.
```
