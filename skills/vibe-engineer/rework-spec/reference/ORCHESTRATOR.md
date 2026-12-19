# Rework orchestrator manual

Operating manual for the coordinator running `rework-spec`. Read `docs/DEVELOPMENT.md` (code repo) and project home `workflow/testing.md`, and call the `worktree` skill for worktree operations before creating worktrees or running gates. This manual owns the open-PR current-work execution process. `issue-tracker` owns provider-neutral ticket semantics; the caller owns single-candidate triage and disposition records; the repository-operations pointer in each delegation selects the concrete tracker and PR adapter. The [shared orchestration manual](../../implement-spec/reference/ORCHESTRATOR.md) owns integration-tree scheduling, durable proof types, red disposition, contract drift, and subagent runtime; the [shared delegation conventions](../../implement-spec/reference/DELEGATION.md) own delegation and report fields. Shared role behavior is reached only through delegations.

## 1. Entry and PR state

Enter after `implement-spec` has opened and pushed the initial PR, or immediately when a server check fails after a ready push. Switch the PR to draft before any fix. All fixes stay local while the PR is draft.

Resume the integration worktree, integration branch, shared `progress.md`, and existing ticket records. Read the last passing final-reviewed SHA from the durable Final review comment on the coordination ticket; `progress.md` only mirrors that baseline. Read the caller-supplied current triage issue IDs and their Agent Briefs. Deferred and wontfix candidates are not execution inputs.

Rework uses the same single progress panel as implementation under project home `progress/vibe/<effort-id>/orchestration/`; its delegations and reports live under `progress/vibe/<effort-id>/orchestration/rework/`. Use the shared delegation command with `--stage rework` for every dispatch. The caller's triage ledger is an input boundary, not a second progress record owned by this skill.

## 2. Lightweight exploration and restatement

Begin each round with a bounded clarification step inside Rework; this is not a Vibe Mode return to `explore` and produces no separate exploration change.

For every user request or newly surfaced item:

1. Identify the goal, the observed problem, and the expected effect.
2. Restate the request in one sentence. Use discussion to resolve ambiguity before dispatch.
3. Record implementation details only when the user supplied them or explicitly confirmed them in discussion.
4. Use ticket bodies, triage briefs, acceptance criteria, and change artifacts as references instead of copying their content.

The confirmed restatement is the downstream intent input. Original wording, screenshots, and logs may help the coordinator understand the request, but are not a second requirement source for implementers or reviewers. Visual evidence produced for acceptance remains verification evidence, not a restatement substitute.

When an item is an additional defect or requirement rather than an existing ticket obligation or change-caused regression, return that one-sentence candidate to the caller for single-candidate triage. Do not dispatch it until the caller returns a `current` disposition with a real issue ID. This return is inside the active Rework flow, not a Vibe stage transition.

End this step when every item is bound to current work or has a named caller-owned triage action.

## 3. Current-work classification and authoritative records

Classify current work by contract ownership, not apparent effort:

| Type | Disposition | Authoritative record |
|---|---|---|
| **Current triaged issue** | Adopt the supplied issue as a child implementation ticket, or create approved slices through `to-tickets` when triage identifies overly broad work; write back the change only when its contract changes. | The adopted ticket's Agent Brief or the new implementation ticket bodies, plus the updated change when applicable. |
| **Ticket-owned fix** | Append a one-sentence correction to each responsible implementation ticket, citing its existing acceptance criteria wherever possible. The change stays unchanged unless the user approves contract drift. | The responsible implementation ticket body and comments. |
| **Change-owned fix** | For a regression caused by this change with no responsible existing implementation ticket and no contract change, create a `fix/<slug>` branch and worktree without a child implementation ticket. | One `fix-<n>` coordination-ticket comment containing only the one-sentence restatement. |

For a current issue adopted directly, add `impl`, set the current coordination ticket as Parent, add the issue to its implementation list, and use the Agent Brief as the implementation contract. Update the current change through `spec-propose` only when the issue changes its requirements or design; an unrelated pre-existing bug does not manufacture a spec change.

A ticket-owned fix that changes the existing ticket contract is contract drift or an additional requirement candidate, not a detail adjustment. A genuinely pre-existing problem unrelated to this change returns to the caller for triage rather than automatically becoming current or change-owned.

A defect already owned by an existing implementation ticket or caused by this change is current under its approved contract. If the user reconsiders that obligation, return it to the caller for triage; a deferred or wontfix outcome still requires the corresponding user-approved contract/scope change or removal of the causing work. A disposition or label never waives an acceptance failure or red.

For change-owned fixes, the coordination ticket holds both the one-sentence restatement and the stable fix ID. Every change-owned fix receives a `fix/` worktree.

## 4. Candidate scheduling and small loops

Record each current candidate in the shared `progress.md` ledger with its restatement pointer, ticket `blocked_by`, owner, evidence, and small-loop state. Keep the ledger bounded and point to durable records rather than copying ticket text. Do not mirror the caller's pending/current/deferred/wontfix ledger here.

Schedule each candidate independently:

- An adopted or newly split implementation ticket starts only when every ticket blocker has green Merge verification; unrelated pending or active candidates are not blockers.
- A ticket-owned fix restores the responsible ticket worktree on a branch from the current integration tip.
- A change-owned fix creates its `fix/` worktree from the current integration tip.
- Independent small loops may triage, implement, and review in parallel within the user-selected cap; shared writers serialize, and mergers remain strictly serial.
- Admitting a new current candidate does not pause triage of the next pending candidate or require existing implementations to finish.
- A current item that depends on work the caller has deferred has an unresolved scope decision, not a valid frontier.

Freeze the dispatched item set for each delegation. Clarify and schedule later feedback through another delegation; an implementer does not absorb new user intent mid-run.

## 5. Rework roles and full proof

Dispatch a **new rework implementer** for every agent-owned current work item. Never resume an implement-stage subagent for user-driven Rework. The delegation carries the restated requirement and authoritative ticket or fix-record pointers, current worktree and SHAs, verification duties, and paired report path; old implement-stage conversations, delegations, and reports are not intent inputs.

Within the same Rework round, review findings return to that round's assigned implementer. Every formal ticket review and final review uses a fresh reviewer. The merger admits only the exact reviewed SHA and merges serially.

Every agent-owned current work item repeats the complete proof loop:

1. implementer fix and updated Decomposition;
2. fresh pre-merge reviewer for the fix delta and previous findings;
3. fix or re-review until both review axes pass;
4. merger for the newly reviewed SHA;
5. post-merge acceptance and gate verification.

Write Decomposition, Pre-merge review, and Merge verification to the owning implementation ticket for adopted issues, newly split tickets, and ticket-owned fixes. For a change-owned fix, write the same three records to the coordination ticket with its fix ID. The one-sentence requirement record stays lightweight; acceptance mappings, commands, observations, and evidence remain complete in the proof records.

## 6. Report and repeat by effect

Report every current item in the coordinator conversation with its concise outcome and evidence pointer. Return additional candidates separately for caller-owned triage rather than reporting them as implemented. Do not make the user reconstruct the round from commits or reconstruct intent from raw feedback.

A candidate's small loop is complete when its current agent-owned work has full green proof on the integration tree, any current human-owned or information-blocked work is complete, and its result has been reported. While that loop is active, the caller may continue intake and single-candidate triage within the concurrency cap. Caller-deferred or wontfix items close without implementation and never block other loops.

New feedback starts clarification and candidate scheduling while the PR remains draft. Only after the caller reports no pending or active small loops and the user explicitly confirms there are no new issues may the coordinator schedule incremental final review; silence is not confirmation.

## 7. Incremental final review

Dispatch a fresh final reviewer with kind `incremental` and stage `rework` for the delta since the last passing final-reviewed SHA. Supply every current implementation-ticket proof **and every current change-owned-fix proof** in range, any approved contract/scope writebacks, and the durable Final review comment that establishes the baseline. Deferred and wontfix candidates have no fabricated implementation evidence.

The reviewer writes a durable Final review comment on the coordination ticket with the exact reviewed SHA and verdict. Only a passing review advances the final-reviewed baseline; a failed review leaves the previous baseline unchanged. `progress.md` mirrors the passing SHA but is never its authoritative source.

Findings return to the current round's assigned rework implementers. Repeat the full work-item proof and then dispatch a fresh incremental final review. This user-confirmed review is distinct from the optional implementation-stage cursor review and never inherits implement-stage subagent contexts.

## 8. Ready and server checks

After incremental final review passes, sync the latest main, complete final merged-tree verification and covering acceptance, and update the PR body with final evidence. Only then switch the PR ready and push.

If a server check fails after the ready push, return the PR to draft and start a new Rework round. Apply the shared red analysis: root cause, introduction scope, and future impact first. Fix what this scope introduced; a pre-existing failure that blocks development gets a prerequisite fix. Repeat incremental final review after the fix. Never merge red, and never treat pre-existing status, a caller's deferred or wontfix outcome, a triage record, or a PR note as a waiver.

New user feedback after a passing incremental review likewise returns the PR to draft and starts another round; the next incremental review covers the subsequent delta.

## 9. Blockers and completion

With pending questions affecting current scope, no actionable finding, or an unfixable current-scope blocker, preserve the draft and local state, record the owner and next action, and report in the coordinator conversation. Do not create worktrees for unclear intent or use triage outcomes to make a red disappear.

Rework ends only at the user-confirmed merge, with durable pointers to every current implementation ticket and change-owned fix. Archive, retention, worktree cleanup, and post-merge workflow watch belong to `integrating`.
