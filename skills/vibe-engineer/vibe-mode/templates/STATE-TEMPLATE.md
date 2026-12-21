# `state.md` template

The script owns this file's frontmatter and history; agents update pointers through `set --pointer`.

```markdown
---
# Immutable generated ID; matches progress/vibe/<effort-id>/.
effort: document-search-a1b2
# Current change directory base name; the effort's one mutable change pointer
# and the lookup key for --change. Use --effort to disambiguate duplicate matches.
change: document-search
# Parent effort ID for a split successor, otherwise none.
parent: none
# One-line outcome, never a copy of spec text.
goal: Find and replace documents through the existing editor write gate
# change | implement | integrating | retro | done.
# Legacy reads normalize explore/propose to change, after-merged to integrating,
# tickets to implement round 0, and rework to implement round 1.
stage: implement
# Zero-based implement round. Entering implement from change resets it to 0;
# only a published spec--implement-<N> coordination ticket recorded by set --round
# advances it. The script validates N against changes/<change>/tickets/.
round: 1
# active: running normally.
# paused: deliberately stopped and resumable at next.
# interrupted: stopped mid-stage; interruption carries the reason.
# blocked: waiting on the dependency, user decision, or external condition in next.
# done: closed after explicit retro confirmation and eligible for prune.
status: active
# Local calendar date of the latest write.
updated_at: 2026-12-17
# Concrete next action and current stage reference.
next: execute round 1 through implement-spec (reference/IMPLEMENT.md)
# Current interruption reason, or none. Setting a reason also records it in history.
interruption: none
# Effort-local concurrency budget. init reads the configured default (fallback 3);
# set --max-parallel-agents changes it. Runtime authority is this field, not the
# prompt or configured default. Entering implement fills a missing legacy budget.
max_parallel_agents: 3
# none | user-decision-required | round-ready-for-review |
# implementation-interrupted | post-merge-attention-required.
# A non-none event records what waits for user decision or review. Interrupting
# sets implementation-interrupted; resuming clears it.
waiting_event: none
# One-line reason paired with waiting_event, otherwise none.
waiting_reason: none
---

## Pointers

# Paths, SHAs, ticket IDs, PR numbers, and worktree/branch names. Keep pointers,
# not copied requirement, proof, frontier, or review content. During implement,
# point to the current round ticket (or tickets_dir), integration tree, and
# orchestration_record progress file as they appear. Always keep the candidates pointer.
- change_dir: changes/document-search
- exploration_commit: abc1234
- tickets_dir: changes/document-search/tickets
- round_ticket: changes/document-search/tickets/spec--implement-1
- orchestration_record: progress/vibe/document-search-a1b2/orchestration-round-01/progress.md
- candidates: progress/vibe/document-search-a1b2/candidates.md

## History

# Full append-only effort history; entries are never trimmed.
- 2026-12-15 init: stage=change status=active
- 2026-12-16 stage change -> implement (user-approved); note: formalized change approved to start
- 2026-12-17 round 0 -> 1; note: published spec--implement-1 after user feedback
```
