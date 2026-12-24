# Orchestrator manual

Coordinator-only rules and mechanics for one round of `implement-spec`. The round path is in [SKILL.md](../SKILL.md); role behavior is in the role manuals; delegation conventions are in [DELEGATION.md](DELEGATION.md). Gate and test commands follow the repository's documented development and testing rules, which each delegation names.

## Dispatch instruction

After filling the generated delegation, substitute the placeholders and use this template as the role-agent prompt:

```text
You are the <role> agent.
Your worktree is <worktree-absolute-path>; run commands from that root.

Before acting, you MUST read in this order:
1. Worktree AGENTS.md: <worktree-absolute-path>/AGENTS.md
2. Role manual: <role-manual-absolute-path>
3. Delegation: <delegation-absolute-path>

Follow the delegation, including its Custom instructions.
Write your report to the report path it names.
```

## Progress and state

Run `orchestration.py init` for each round in the integration worktree before that round's first dispatch; it creates the current round's `progress.md`. Run `orchestration.py delegate` for every dispatch and fill the generated delegation sections before dispatch. Both commands resolve the current round from Vibe Mode's `state.md`; implement-spec keeps no round counter. `delegate` prints only the delegation and report paths.

`progress.md` under `progress/vibe/<effort-id>/orchestration-round-<NN>/` is implement-spec's own round progress document and is coordinator-only. It tracks the round's scheduling state and links to ticket comments instead of copying them; write a durable conclusion in its ticket comment first. Vibe Mode's `state.md` keeps the `orchestration_record` pointer to the current round's file and does not mirror its contents. Local reports and `progress.md` are not durable review or delivery evidence.

The round coordination ticket holds cross-work-item records (integration tree, round scope, Contract decisions, shared-guard approvals, Final review, freshness checks) and points to work item tickets instead of repeating their details.

Coordinator-written comments: kind `coordination-record` with slug `coordination-record` for the round record or `freshness-a<N>` for a freshness check; kind `contract-decision` with slug `contract-decision-d<N>`; kind `trivial-change` with slug `trivial-change-a<N>`. Role comment kinds and slugs are in the role manuals.

## Red and fix routing

Record an owner and next action for every red in `progress.md`. Before routing, find the root cause, whether this scope introduced it, and its future impact.

- **Implementation does not satisfy an unchanged AC:** append a failed `merge-verification` on the original ticket; if it was closed, set its status back to `open`. Fix, append a new `merge-verification`, and set `status: closed` on green. Routine verification leaves the ticket's ACs unchanged.
- **Change is wrong or incomplete and needs an AC correction, ticket open:** get user approval first if behavior or scope changes. Revise the change contract through the `propose` route and record a Contract decision on the current round coordination ticket with the change revision SHA. Then edit the original ticket body and ACs; keep `parent` and existing comments unchanged; append a new Decomposition only if the acceptance mapping changes; keep AC numbering stable.
- **Change is wrong or incomplete and needs an AC correction, ticket closed:** keep the original ticket unchanged. Create a fix ticket with `parent` = current round coordination ticket and the corrected acceptance criteria; it may reference the affected old ticket and AC, never a candidate.
- **Defect matches no ticket AC, or is a cross-ticket regression:** create a fix ticket under the current round coordination ticket.
- **A later round finds an old ticket's AC failing:** set the old ticket's status back to `open`; keep its original coordination `parent`. The current round coordination ticket records the failure and fix result and waits for the old ticket to repass and close. The new fix ticket belongs to the discovering round.
- **A blocking pre-existing defect is discovered during implementation:** create a self-contained implementation ticket under the current change with `parent` = current round coordination ticket; run it through the normal proof loop.
- **A non-blocking pre-existing finding or an unexecuted finding:** record a pending candidate with reproduction, evidence, and future impact for the next round's collection.
- **A trivial coordinator-landed change:** record one line on the current round coordination ticket as a `trivial-change` comment; no ticket or dispatch. Run the documented development checks; the landed tree is the evidence, cited from the git readback.

Always:

- Proof records live only in ticket comments. Ticket bodies and comments never reference candidates; every fact execution needs is written into the ticket itself.
- Verify the commit ledger with `git log` on the branch before writing any record that names commits or files — review delegations, Decomposition comments, final-review baselines. Worker completion messages under-report; the ledger, not the message, is the source.
- Every in-flight work item maps to a ticket. Implementation tickets carry approved implementation scope; the approved plan normally supplies them, and a blocking pre-existing defect adds one self-contained implementation ticket to the current round. Fix tickets carry later repairs and a self-contained one-sentence defect restatement with their own acceptance criteria; they have no Decomposition comment and still receive Pre-merge review and Merge verification.
- A local gate or acceptance red blocks push and merge; a pre-existing status, a pending candidate, or a PR note does not waive it.
- AC numbering stays stable: additions take the next number; a replaced or cancelled AC is explained in the Contract decision.
- At round start, list the effort's pending lessons with `vibe_state.py lesson-list --change <change> --status pending` and search durable runbook lessons through the `lessons` QMD collection (`project-docs` skill) or `rg` over `runbook/lessons/`; pass matching lesson IDs or file paths in each delegation's Lesson pointers. When a failure class recurs or before repeating a known failure, record its occurrence pointers with `vibe_state.py lesson-add`; lesson resolution stays in retro.

## Contract drift and shared guards

Contract drift is a disagreement between the ticket/change contract and observed behavior, or a newly discovered requirement. Handle it through this loop:

1. **Report and pause.** The implementer reports the finding in a ticket comment and final report; the reviewer reports it in Pre-merge review. Pause the affected dispatch while the ambiguity is open.
2. **Request explicit approval.** The coordinator classifies the finding as an implementation defect, contract drift, or new scope. For drift, ask the user with the observed behavior and evidence, the conflicting contract file and text, the intended new requirement or design text, the impact on design, proposal, tasks, and tickets, and the planned writeback. The existing contract stays in force until the user approves.
3. **Write back the approved contract.** Only the coordinator edits proposal, design, or target specs, in the integration tree, through the `propose` route (`validate`, `commit`); reconcile target drift as `validate` reports it. A durable technical architecture or terminology ruling updates the owning domain docs as a separate documentation change. Coordinator-landed commits pass the documented development checks and affected lanes; the landed tree is the evidence, cited from the git readback.
4. **Record the decision.** Append a Contract decision comment on the current round coordination ticket: observed behavior, conflicting contract text, user ruling, affected tickets, and the change revision SHA.
5. **Resume with the revised contract.** Update affected ticket bodies and acceptance criteria under the routing rules above; create any needed fix or implementation ticket. The implementer revises the affected work and updates the Decomposition where the mapping changed; a fresh reviewer reviews against the revised contract and writeback; merge and final review continue normally. A rejected drift returns to implementation against the existing contract.

The coordinator may confirm an implementation choice that stays inside the approved ticket contract and does not change proposal, design, target specs, scope, or public behavior; record the confirmation in a ticket comment. Any choice that changes the contract or exceeds the ticket's authority goes through the drift loop and needs the user's explicit approval. Policy-level choices (ADRs, gate surface, CI policy) go to the user for a ruling.

When a ruling is revised, propagate it to the ADR, the directly carrying tickets, and every ticket or repository document that quotes the old wording.

Shared guards and root configuration (shared quality-gate wiring, package boundaries, cross-cutting guards) need the coordinator's approval pointer in the delegation; the merger stops without it.

For a ticket that draws on an upstream capability, the delegation carries the version-verification source and the reuse boundary, and the implementer's report states how the new mechanism maps onto the upstream one. Replacing an upstream capability without that verification and user approval goes back for revision.

## Final freshness barrier

After the round final review passes, fetch the latest main and compare it with the upstream main SHA recorded by the latest ticket merge:

- If main is unchanged, record a no-op freshness check on the round coordination ticket as a `coordination-record` comment with slug `freshness-a<N>`, naming the upstream main SHA and final HEAD. The existing final review remains valid for that exact HEAD.
- If main has advanced, merge it into the integration branch, run the project-documented merged-tree gates and covering acceptance, and refresh the round final review for the new HEAD. A semantic or ambiguous conflict returns to the normal implementer and fresh-review path.

Record the resulting upstream main SHA and final HEAD on the coordination ticket. Before push, confirm main still equals that recorded SHA; if it has advanced, repeat this barrier and any resulting review and push.

## Round close

A round closes when all of these hold:

- every current-round implementation and fix ticket is closed or withdrawn, and no frontier or open work item remains;
- every review finding from the round is fixed and re-reviewed;
- the final HEAD has a passing Final review whose exact SHA is durable on the round coordination ticket, and the final freshness barrier names that HEAD and its upstream main SHA;
- the final HEAD is pushed;
- the pushed HEAD carries the round comment on the change PR, whose number `state.md` records as the `pr` pointer;
- every unexecuted finding is recorded as a pending candidate;
- every qualifying recurring failure class observed in the round is recorded in the effort lesson ledger with `vibe_state.py lesson-add`; pending lessons carry to retro;
- durable ticket records let the next round or the `integrating` handoff proceed without local reports.

If an item is missing, record its owner and next action in `progress.md`. Retention, worktree cleanup, archive, and post-merge cleanup belong to `integrating`.

## Runtime

- Before resuming a subagent, check the target worktree's `git status` and `git log`, and whether processes from the previous run are still alive; two agents writing one worktree corrupt it.
- Run long subagent commands in the foreground with an explicit, sufficient timeout.
