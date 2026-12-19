# Orchestrator manual

Operating manual for the coordinator running `implement-spec`. Read `docs/DEVELOPMENT.md` (code repo) and project home `workflow/testing.md`, and call the `worktree` skill for worktree operations before creating worktrees or running gates; those sources own the worktree topology, test design principles, and developer test operations. `verifier/development-rule/procedures/scratch-tests.md` owns the probe runner contract, and `CODING_STANDARDS.md` owns code standards. `issue-tracker` owns provider-neutral ticket semantics; the repository-operations pointer in each delegation selects the concrete tracker and PR adapter. This manual owns scheduling, delegation, red disposition, and durable records. Role behavior lives in the role manuals and is reached only through delegations.

## 1. Integration tree and the early record

Create or resume one local integration worktree on the integration branch (`change/<slug>` by convention, named for the linked change or the ticket set). Base it on the current local main tip and keep the main checkout on main. Keep implementation and every local merge in the integration tree; the first push is the initial PR. A linked change whose `design.md` has leading YAML frontmatter with `draft: true` is not implementable: send it back to `spec-propose` for formalization before creating the integration tree or dispatching any role.

Different workflows never share one integration branch: each effort owns its integration branch and worktree, so separate efforts cannot interleave their merges.

Before the first implementer dispatch, record on the spec coordination ticket:

- the integration worktree path and integration branch;
- the exact change base SHA;
- the contract source (the change artifacts linked by the tickets or the ticket graph itself);
- the ticket graph with the initial frontier and blocking edges;
- the user-selected concurrency cap and how it counts implementers, reviewers, and mergers;
- any source or contract conflicts already decided.

The integration tree is the single place where merges happen. Resolve the main checkout with `git worktree list`; the tracker flow document and final retention live there.

Create each implementer worktree yourself with the repository's worktree tooling and wait for its bootstrap before dispatch. An implementer must not create or bootstrap its own worktree, and no role runs worktree operations from inside the integration tree.

## 2. Orchestration state

Run `python3 -I <skill-dir>/scripts/orchestration.py init` once in the integration worktree. It resolves the project home from the standard layout (`changes/`, `specs/`, `repos/`, `worktrees/`), verifies the worktree belongs to a pair under `repos/<pair-name>/` or a flat `worktrees/<pair-name>--<branch>/` directory, and resolves the active effort from the integration branch (`change/<change>`) and its `progress/vibe/<effort-id>/state.md`, then creates one `progress/vibe/<effort-id>/orchestration/progress.md` plus `implement/delegations/`, `implement/reports/`, `rework/delegations/`, and `rework/reports/`; it refuses to overwrite an existing `progress.md` (pass `--effort <effort-id>` only when inference is ambiguous). `progress/` is local process-record state ignored by the project home repo. Use `delegate --stage implement` for every implementation-stage dispatch; `rework-spec` uses `--stage rework`. The script serializes allocation across both stages and the legacy flat layout, exclusively creates the delegation in the owning stage, and names its paired report path. Concurrent dispatches cannot reuse an attempt or overwrite a delegation. The skeleton carries the stage, absolute role-manual, shared progress, and report paths.

`progress.md` is the coordinator-only scheduling panel and is ephemeral. It lives at project home `progress/vibe/<effort-id>/orchestration/progress.md` as a local, gitignored process record and remains one shared panel across implementation and Rework; it records:

- change or task identity, integration worktree and branch, base SHA;
- ticket frontier, blockers, active dispatches, and the concurrency cap;
- reviewed SHA and merged SHA per ticket, plus the current final-review SHA;
- rework round and the user-confirmation state;
- red owners and the next action.

It links to ticket comments instead of copying them. `progress.md` is never a durable source for review or delivery; final review must not depend on it or on local reports that may be deleted.

### Material boundaries

Keep these records in their own layers:

- **Numbered tasks** are the stable plan. They carry no checklist and no execution state.
- **Ticket body** is the concrete-build contract for one ticket.
- **Ticket comments** are the durable execution record.
- **Delegation and report** are a one-run handoff pair.
- **`progress.md`** (under project home `progress/vibe/<effort-id>/orchestration/`) is the coordinator's ephemeral scheduling state.

Do not let one layer duplicate another. When a fact becomes durable, put it in its ticket comment or the PR first, then point `progress.md` at it.

## 3. Roles and concurrency

Every concrete build ticket or change-owned fix work item has one implementer, then a fresh pre-merge ticket reviewer, then a merger, then post-merge verification. A formal ticket review always uses a fresh reviewer, including a fix re-review; the reviewer reads the work-item contract, previous findings, and the exact fix delta rather than the implementer's whole evolving context. Implement-stage review fixes reuse the original implementer by default; use a fresh implementer only when the original is unavailable. After the first PR push, user-driven Rework always dispatches new rework implementers under `rework-spec` rather than resuming implement-stage subagents.

Independent tickets may run and review in parallel when their change surfaces are disjoint. Mergers are strictly serial because they share the integration tree. Count all live implementers, reviewers, and mergers against the user-selected cap; never assume a number.

Dispatch only the frontier: tickets whose blockers are merged and verified. A serial chain still uses one fresh implementer per ticket. A wide refactor is sequenced as concrete build tickets; it does not get a standalone integrate-and-verify ticket, because final verification belongs to a concrete build's acceptance criteria or this orchestration.

Tickets must be concrete builds, never gate-only tickets. A ticket that only runs a gate, repeats a review, or verifies another ticket's work is not a ticket. Existing implementation problems receive comments on the specified existing ticket; only an additional-work candidate approved for the active delivery creates or adopts a new implementation ticket. During Rework, a change-caused regression with no responsible existing ticket and no contract change becomes a change-owned fix work item on the coordination ticket with a `fix/` worktree, not a child implementation ticket.

### Milestone cursor review

At a coordinator-named milestone or phase boundary — after all tickets in that milestone have green Merge verification on the integration tree and before dependent work continues — the coordinator may optionally dispatch a fresh final reviewer with kind `cursor`. It can also serve as an explicit checkpoint on a long serial chain. It is optional (not per-ticket, not required for small changes) and never replaces per-ticket Pre-merge review or Merge verification, nor the mandatory initial final review after all builds merge. Do not use it during pending Rework, where `rework-spec` owns the user-confirmed incremental review.

Dispatch through the existing delegation flow with `orchestration.py delegate --stage implement --role final-reviewer --item cursor`; the review covers the delta since the previous cursor SHA, or the change base for the first cursor. Record durably in a coordination-ticket comment: the milestone or phase, cursor base SHA, reviewed/cursor SHA, verdict, and findings pointers. `progress.md` mirrors only the scheduling state in its cursor-review SHA field and is never the durable source; final review still must not depend on `progress.md` or local reports.

Findings route through the normal implementer → fresh ticket reviewer → merger fix path. A cursor review never authorizes PR, push, or merge, and its reviewer never edits code or specs.

## 4. Durable comments

Use exactly three durable comment types on implementation tickets and change-owned fix work items:

- **Decomposition** from the implementer: product outcome, source footprint, state/mechanism/wiring ownership, durable test placement, public-spec impact, and the acceptance-criterion to command/test/expected-observation mapping.
- **Pre-merge review** from the ticket reviewer: separate Standards and Spec verdicts, decomposition comparison, test-layering judgement, drift and shared-guard findings, and the exact reviewed SHA.
- **Merge verification** from the merger: reviewed SHA, merge commit, commands and results on the merged tree, per-criterion post-merge verdicts, handoff categories, and unresolved reds.

Implementation tickets hold these records for their own builds. A Rework change-owned fix instead holds them on the spec coordination ticket under one stable fix ID; its separate intent record is only the one-sentence restatement.

The spec coordination ticket holds cross-ticket summaries, the integration tree record, contract decisions, shared-guard approvals, and any change-owned fix records. It also holds **Final review** records for initial, incremental, and cursor reviews: review kind and range, base SHA where applicable, exact reviewed SHA, verdict, and findings pointers. A passing initial or incremental review's exact SHA is the durable final-reviewed baseline for the next stage; `progress.md` only mirrors it. The initial PR body also carries the passing initial baseline. The coordination ticket does not repeat every implementation ticket's details; point to those tickets instead.

## 5. Red ownership

Every red has a named processor at all times. Root-cause, introduction-scope, and future-impact analysis precedes any disposition.

- A failure introduced by the current scope is fixed in place, in the current round.
- A pre-existing failure that affects development blocks the current work; it gets a prerequisite or blocking fix before the work proceeds.
- Only a pre-existing, non-impacting failure may become a triage record, and only with a reproduction, evidence, and its future impact stated.
- CI or acceptance red always blocks ready and merge. Pre-existing status, a triage record, or a PR note never waives it.

When two or more fixes built on the same premise fail the same gate, stop the loop: write the premise down and test it directly before attempting another fix on that premise. A failure class recurring across reviews or gates is structural feedback; when the change is tracked in `vibe-mode`, record it through the lesson hook, and encode it through `repo-verifier` only as an approved guard action. Do not answer recurrence with another prose reminder.

When a post-merge verification goes red, the merger stops immediately, preserves the scene, reproduces the failure, and records the evidence. Do not edit product code in the merger role. During implementation the coordinator resumes the original implementer; during Rework it resumes the current round's assigned rework implementer with a follow-up fix delegation on the merged tree. The implementer diagnoses rather than guesses. The formal re-review uses a fresh reviewer with the previous findings and the exact fix delta. The ticket is not closed and the branch is not pushed until the red is resolved or a user-confirmed blocker is recorded.

After the change merges to main, a main-push red is a forward fix: branch from `origin/main`, write the delegation and report under the code main worktree's scratch, pass the same review path, and close the red only after the main rerun is green. Use a revert only when a fix cannot land promptly. Record why the red escaped to main.

Triage is not a disposition for a red this scope introduced or for a pre-existing red that blocks development. Do not create triage tickets to make a gate red disappear.

Record every implementation-created triage issue on the spec coordination ticket under **Triage handoff**, with its stable issue ID, reproduction and evidence pointer, non-impacting rationale, and future impact. Keep this list current through the initial PR push; it is the only inherited triage set Rework consumes, rather than the tracker's global queue.

## 6. Contracts, guards, and writebacks

The coordinator owns contract triage and recording; the user owns approval of contract changes. If a ticket contract, target spec, design, and observed behavior disagree, stop the affected dispatch and get the user's decision before proceeding. Never let an implementer or reviewer change the contract to match the code.

### Drift loop

Contract drift is a disagreement between the ticket or linked change contract and observed behavior, or a newly discovered requirement. It can surface at any step; handle it through this loop:

1. **Report and pause.** The implementer reports the finding in the ticket's Decomposition or a ticket comment and final report; the reviewer reports it in Pre-merge review. Pause the affected dispatch while the ambiguity is open; neither role edits proposal, design, or target specs.
2. **Request explicit approval.** The coordinator classifies the finding as an implementation defect, contract drift, or new scope. For drift, ask the user with the observed behavior and evidence, the exact contract file and text in conflict, the intended new requirement or design text, the impact on design, proposal, tasks, and tickets, and the planned writeback. The existing contract stays in force until the user approves.
3. **Write back the approved contract.** Only the coordinator edits proposal, design, or target specs, in the integration tree. Target requirement files are complete snapshots; update the capability index only when the requirement list or order changes; update `design.md`, `proposal.md`, and `tasks.md` only where the decision changes them. Use the spec-propose script rather than hand-editing and committing (`<spec-propose-skill-base-dir>` is the spec-propose skill directory):

   ```bash
   python3 -I <spec-propose-skill-base-dir>/scripts/spec_propose.py validate --change <change>
   python3 -I <spec-propose-skill-base-dir>/scripts/spec_propose.py stale-base --change <change>
   python3 -I <spec-propose-skill-base-dir>/scripts/spec_propose.py commit --change <change> --summary "<approved spec drift>"
   ```

   Reconcile any `stale-base` report as described in the `spec-propose` skill before committing. A durable technical architecture or terminology ruling also updates the owning domain docs through `domain-modeling` as a separate documentation change. For a ticket set without a linked change, update the ticket contract on the tracker instead.

   **On-the-spot coordinator commits** (spec writebacks, user-directed feedback fixes landed outside a dispatched round) pass the repository-documented development-stage checks and affected lanes before landing. The landed tree is the evidence: cite the git readback, never a script's own success output.
4. **Record the decision.** Write a **Contract decision** comment on the spec coordination ticket: observed behavior, conflicting contract text, user ruling, affected tickets, and the linked change writeback commit or updated ticket contract. The writeback commit carries the change artifacts while the coordination comment carries the decision; never leave a ruling only in a delegation, report, or `progress.md`.
5. **Resume with the revised contract.** Update affected ticket bodies, acceptance criteria, and delegations; create any new build ticket through `to-tickets` with the change cited in its `Spec change` section. The implementer reworks and updates the Decomposition; a fresh reviewer reviews against the revised contract and writeback; merge and final review continue normally. A rejected drift returns to implementation against the existing contract.

Review each decision an implementer reports — API shape, error semantics, default semantics, surface expansion — one by one. The coordinator may confirm an implementation choice that stays inside the approved ticket contract and does not change proposal, design, target specs, scope, or public behavior; record it in the ticket's documented landing. Any choice that changes the contract or exceeds the ticket's authority goes through the Drift loop and needs the user's explicit approval. Policy-level choices (ADRs, gate surface, CI policy) also go to the user for a ruling.

For a ticket that draws on an upstream capability, the delegation carries the version-verification source and the reuse boundary, and the implementer's report states how the new mechanism maps onto the upstream one. Replacing an upstream capability without that verification and approval is sent back.

When a ruling is revised, propagate it to the ADR, the directly carrying tickets, and every ticket and repository document that quotes the old wording. Scan ticket by ticket; never list affected tickets from memory. A historical decision record that quotes the original ruling is not residue.

The coordinator approves shared guards and root configuration. The ticket reviewer identifies such changes; the merger admits them only when the delegation carries the coordinator's approval pointer and stops when it is absent. Root configuration includes the shared quality-gate wiring, package boundaries, and cross-cutting guards, not ordinary ticket source.

Reviewers report drift in their review comments; implementers report it in their Decomposition or ticket comment and final report. Mergers and implementers never edit proposal or target specs. A fix that changes the public contract is a contract decision, not an implementation detail.

## 7. Subagent runtime

- Before resuming a subagent, check the target worktree's `status` and `log` and the process surface. The original agent's shell and test processes may still be alive, and two agents writing one worktree corrupt it.
- An "upstream defect" conclusion first falsifies the test harness: a stalled-looking run has to be distinguished from a healthy wait. Any diagnosis that reverses the expected direction is shown to the user with its full evidence chain before work continues.
- Run subagent long commands in the foreground with an explicit, sufficient timeout. Never leave a key verification in a background process nobody waits on.
- Before pushing or opening the PR, check `git log origin/<branch>..<branch>`, so the PR carries the commits the report claims.

## 8. Durable handoff, retention, and cleanup

At the first PR push, preserve the integration tree, affected implementation worktrees, copied probes, and shared orchestration state for Rework. Hand off the integration branch, worktree pointers, durable initial final-reviewed SHA, and the coordination ticket's complete **Triage handoff** list; an explicit empty list is required when no triage issues were created. Rework must be able to resume from ticket and PR records without depending on local reports. Implementation completion does not remove worktrees.

Before any later worktree deletion, confirm every report's durable conclusions are already in the ticket comment or PR record it cites. Reports and `progress.md` live under project home `progress/vibe/<effort-id>/orchestration/` as local, gitignored process records; they are not durable and may be cleaned, so they are never the only record.

`integrating` owns retention and removal after the user-confirmed merge. Retain selected evidence in the main worktree before removal, following the repository's scratch retention rules and one retention call per implementation-branch scratch directory. Remove implementation worktrees only after their branches are merged, their commits are preserved, the scratch handoff has happened, and `git status --porcelain` and the scratch inventory are clean.

Long-lived dev servers, daemons, and test subprocesses outlive the session. Before closing out, check worktree and process identity and clean up only your own processes that have ended; a parallel session may still hold the same worktree.

Human checkpoint material is written to a persistent file with its path given to the user, and the material self-verifies that its categories and counts are complete.

Archiving a spec change is a separate user-confirmed operation after delivery; it is not part of implementation handoff.

## 9. Completion

Implementation is complete when every concrete build ticket has a passing Pre-merge review, a green Merge verification on the integrated tree, and a closed durable record; the initial final review passes with a durable final-reviewed SHA; the first PR is pushed with its evidence; the coordination ticket names every inherited triage issue or explicitly records none; and the integration tree, worktrees, scratch evidence, and shared progress remain available for Rework. If any of those is missing, the next action stays in `progress.md` with its owner. Retention, worktree removal, archive, and post-merge cleanup are not implementation completion conditions.
