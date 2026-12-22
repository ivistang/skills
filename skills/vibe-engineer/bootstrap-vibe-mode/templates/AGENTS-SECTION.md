# AGENTS.md template

Use this skeleton for a new `AGENTS.md`, or update the matching parts of an existing one in place. Replace `<Project>` and `<tracker-host>`. Keep the skeleton in English.

```markdown
# <Project> project home

This directory manages <Project> project specs, domain consensus, and workflows; see `PROJECT_MAP.md` for the project artifact map.

Repository checkouts live under `repos/<pair-name>/`; linked worktrees are managed by worktrunk (`wt`) and discovered with `wt list`. Pairs are independent with no primary repository; multiple pairs may point to the same repository on different branches. Before implementing or investigating a codebase, read the relevant repository's `AGENTS.md` first and run commands from that code tree root.

`tmp/` is the project home's temporary directory; temporary files may be placed there.

## Project docs

Use the `project-docs` skill to search indexed project-home docs (specs, domain consensus, kb, lessons, research, ideas) through QMD. Never treat `notes/` entries as approved requirements. The project knowledge base lives in `runbook/kb/` (business knowledge and research-derived domain knowledge not landed in code); lessons from actual development live in `runbook/lessons/`.
