# Implement stage

Use this reference when `state.md` has `stage: implement`.

1. Require the published coordination ticket and implementation graph, readable change contracts, and explicit user approval to start. A change name alone is not an entry point.
2. Read `workflow/vibe/IMPLEMENT.md` when it exists and pass its pointer through orchestration so repository-specific tracker operations and local implementation rules reach the relevant roles. Without that file, use the repository's configured operations path.
3. Call `implement-spec` with the coordination ticket, graph, user decisions, and repository-operations pointer. The skill owns integration-tree orchestration, per-ticket proof, contract drift, initial final review, and the initial PR.
4. Keep ticket progress in tickets and project home `progress/vibe/<effort-id>/orchestration/progress.md`. `state.md` stores only pointers, status, interruption, and next action.

The stage completes at the first PR push with a durable initial final-reviewed SHA and a Rework handoff that preserves the integration tree, affected worktrees, scratch evidence, shared progress, and the exact triage issue IDs or an explicit empty handoff. Record the PR and handoff pointers, then request approval for `rework`. Contract drift and pre-PR fixes stay in this stage and never route back to planning stages.
