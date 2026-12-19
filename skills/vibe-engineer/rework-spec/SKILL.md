---
name: rework-spec
description: "Rework an open implementation PR through incremental feedback rounds: execute caller-supplied current triage issues and in-scope fixes with fresh implementation/review/merge proof, then finish with incremental final review before ready and push."
---

Call the Skill tool for "scratch" and "gitea-cli". Read [reference/ORCHESTRATOR.md](reference/ORCHESTRATOR.md) and operate from it. When project home `workflow/vibe/REWORK.md` exists, read it and pass its pointer through delegations for repository-specific operations. Shared role manuals are reached only through delegation pointers.

Rework starts after `implement-spec` has opened and pushed the initial PR, or when a server check fails after a ready push. It owns PR state protection, incremental intent clarification, current-work execution, feedback rounds, and incremental final review through the user-confirmed merge. The caller owns single-candidate triage and its current/deferred/wontfix ledger; pre-PR implementation and contract drift remain with `implement-spec`.

## Operating principles

- **Restate intent.** Turn each incremental request into one clear sentence naming the goal and the problem to solve; the restatement and ticket pointers are the downstream intent contract.
- **Execute current work.** Start implementation only from caller-supplied current issue IDs and existing in-scope fixes. Return new defect or requirement candidates to the caller for single-candidate triage instead of creating a parallel disposition ledger.
- **Keep intent light and proof full.** Reference triage briefs and ticket bodies where possible, but never omit implementation, fresh review, merged-tree verification, or durable evidence for current work.
- **Run independent small loops.** Accept each filed current candidate as soon as it is ready; its implementation does not block triage of other candidates. Independent TDD and review loops may run in parallel, while shared writers and mergers serialize.
- **Use fresh rework contexts.** Dispatch new rework implementers instead of resuming implement-stage subagents; keep every formal review fresh.
- **Protect the PR.** Keep the PR draft and all fixes local until the user confirms there are no new issues and incremental final review passes.

## Normal path

1. **Protect the PR and resume the integration state.** Switch the PR to draft, resume its integration worktree and the project home shared `progress.md`, identify the last passing final-reviewed SHA from the durable Final review record, and read the caller-supplied current issue IDs. End when the PR is draft and the current branch, SHAs, outstanding checks, and current work inputs are named.

2. **Clarify and bound the current round.** Use lightweight exploration to restate each user request or newly surfaced item in one sentence, recording only user-supplied or user-confirmed implementation details. Existing ticket fixes and change-owned regressions stay in the flow; return each additional defect or requirement candidate to the caller for triage and wait for a current issue ID before including it. End when every item is either bound to current work or has a named caller-owned triage action.

3. **Classify and record current work.** For a current triaged issue, write back the change only when its contract changes, then adopt it as a child implementation ticket or split it through `to-tickets` when needed. Route ticket-owned fixes to the responsible implementation ticket and change-owned fixes to a one-sentence coordination-ticket fix record with a `fix/` worktree. End when every current item has exactly one owner and an authoritative contract pointer.

4. **Schedule each candidate frontier.** Restore or create the candidate's worktree from the current integration tip, read its ticket `blocked_by` dependencies and shared surfaces, and record its small loop in `progress.md`. Start when its own blockers have green Merge verification; unrelated pending, deferred, or active candidates impose no barrier. End when every dispatch is stage `rework`, every active current work item has a fresh rework implementer assignment or a named human owner, and no active delegation silently absorbs later feedback.

5. **Run the full proof loop for every agent-owned current item.** Execute implementer → fresh ticket reviewer → serial merger → merged-tree verification. Adopted and newly split implementation tickets use the full implementation flow; change-owned fixes use the same proof records on the coordination ticket under their fix IDs. End when every agent-owned current item has a current Decomposition, a passing Pre-merge review, and green Merge verification evidence.

6. **Report each small loop and keep the intake loop running.** Reply to each original item with a concise outcome and evidence pointer. While its implementation or review is active, the caller may triage and register other candidates within the concurrency cap. New feedback enters clarification and candidate scheduling without waiting for unrelated loops. End the integrated round only when the caller reports no pending or active small loops and the user explicitly confirms there are no new issues.

7. **Run incremental final review.** Dispatch a fresh final reviewer for the delta since the last passing final-reviewed SHA, including every current implementation-ticket and change-owned-fix proof in range and any approved contract or scope writeback. Rework implementers fix findings and a fresh final review covers the new state. End when incremental final review passes and its exact final-reviewed SHA and verdict are durable on the coordination ticket.

8. **Ready, push, and handle server checks.** Sync the latest main, complete final merged-tree verification and covering acceptance, update the PR evidence, then switch ready and push. A server red returns the PR to draft and enters a new rework round. End when the ready PR is green or a new round owns the red.

9. **Close at user-confirmed merge.** Preserve durable pointers to every current ticket and fix work item. The stage ends only when the user confirms the merge; archive, retention, and cleanup belong to `integrating`.
