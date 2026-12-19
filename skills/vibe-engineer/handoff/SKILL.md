---
name: handoff
description: Compact the current conversation into a handoff document for another agent to pick up.
argument-hint: "What will the next session be used for?"
disable-model-invocation: true
---

Write a handoff document summarising the current conversation so a fresh agent can continue the work. Save it in project home `progress/handoffs/` (local, gitignored; never project home `tmp/`, which is disposable-only). To resolve the project home from a code checkout or worktree, walk up parent directories until one contains `changes/` and `specs/`; when invoked from project home, use the current directory. Create `progress/handoffs/` if missing. Return the absolute path.

Revise the current handoff in place when the user gives feedback on it before it has been consumed. Once a handoff has been used as input to resume work in a new session, it is historical: a subsequent handoff creates a new document instead of overwriting or extending the consumed one. An explicit user request to edit a historical handoff is an edit to that document, not permission to reuse it as the next handoff.

Include a "suggested skills" section in the document, naming which skills the next agent should call the Skill tool for.

Do not duplicate content already captured in other artifacts (specs, plans, ADRs, issues, commits, diffs). Reference them by path or URL instead.

Redact any sensitive information, such as API keys, passwords, or personally identifiable information.

If the user passed arguments, treat them as a description of what the next session will focus on and tailor the doc accordingly.
