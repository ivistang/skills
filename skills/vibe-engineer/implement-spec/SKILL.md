---
name: implement-spec
description: "Implement published ticketed work on a local integration branch: per-ticket build, review, and merge proof, then one integrated final review before the initial PR."
---

Call the Skill tool for "scratch". Read [reference/ORCHESTRATOR.md](reference/ORCHESTRATOR.md) and operate from it. When project home `workflow/vibe/IMPLEMENT.md` exists, read it and pass its pointer through delegations for repository-specific operations. Role manuals are reached only through delegation pointers.

Implementation starts from a published spec coordination ticket and its implementation tickets; a change name alone is not an entry point. When tickets link a project home `changes/`/`specs/` change, that change's proposal, design, target requirement files, capability indexes, and numbered tasks are the contract. The coordinator owns the integration tree, contract decisions, shared-guard approvals, and approved spec/design writebacks. Contract drift can surface at any step; follow [reference/ORCHESTRATOR.md](reference/ORCHESTRATOR.md) §6 for the approval, writeback, and re-review loop.

## Operating principles

- **Sequence verifiable units.** Each ticket completes build → fresh review → merge proof before dependents start; never skip a gate.
- **Separate before serializing shared state.** Independent tickets work on separate worktrees and branches; only real shared writers serialize through the integration tree.
- **Prove it works.** Verify the merged tree and ticket acceptance against real artifacts and gates, not implementer self-reports or a narrower proxy.
- **Fix root causes; attack the premise.** Trace each red to its first wrong point. When repeated fixes share a premise and fail the same gate, stop patching and test that premise directly.
- **Build the lever.** Use rerunnable probe scripts and scratch recipes for repeated checks; keep the tool minimal and include it in the handoff evidence.
- **Guard the context window.** Keep coordinator and reviewer contexts fresh; delegate pointers and summaries, not full transcripts or copied spec text.
- **Encode lessons in structure.** A recurring failure class goes to the repository's verifier or rule-document structure through the owning ticket/rework flow, not another prose reminder.
- **Do not block on reversible mechanics; never bypass human gates.** Make and record reversible implementation choices inside the approved contract; contract changes, policy decisions, and approvals stay with the user.

## Normal path

1. **Read the ticket contract and establish the change base.** Read the coordination ticket, every implementation ticket body and comment, and the user-approved scope. When the tickets link a project home `changes/`/`specs/` change, read its proposal, design, target requirement files and capability indexes, and numbered tasks as the contract; reject that change when `design.md` has leading YAML frontmatter with `draft: true`, and send it back to `spec-propose` for formalization. Stop on a contract conflict and get a user decision. End when you can name the contract source, every ticket or work item, and the base SHA.

2. **Establish the integration tree and ticket graph.** Create or resume one local integration worktree on its integration branch. Comment the integration tree, base SHA, ticket graph and user-selected concurrency cap on the spec coordination ticket. End when the frontier and every blocked ticket are visible and the coordination record exists.

3. **Implement each concrete build ticket.** In dependency order, create that ticket's worktree on a branch from the current integration tip, write an implementer delegation per [reference/DELEGATION.md](reference/DELEGATION.md), and dispatch a fresh implementer. The implementer writes the ticket's Decomposition and reports; it never merges or pushes. Independent tickets may run in parallel. End when the implementer report and Decomposition comment exist for a ticket whose latest commit is on the branch.

4. **Review the concrete ticket before merge.** Dispatch a fresh ticket reviewer for the implementer HEAD and the ticket contract. It produces the Pre-merge review, separate Standards and Spec verdicts, and the exact reviewed SHA permitted to merge. A failed axis returns to the original implementer; a fresh reviewer re-reviews the previous findings and the exact fix delta. End only when a reviewed SHA exists with both axes passing.

5. **Merge and prove the integrated result.** Dispatch a merger for that reviewed SHA, one merger at a time. The merger performs the serial local merge, runs the project-documented required gates and the ticket's targeted acceptance criteria and covering acceptance once on the merged tree, and writes Merge verification. On red it stops, preserves the scene and reproduces; the ticket returns to the original implementer and a fresh reviewer. End when the merge is green and its closure evidence exists.

6. **Repeat until every ticket is merged.** Recompute the frontier after each merge. Do not open the PR yet. At a coordinator-named milestone or phase boundary, after all tickets in that milestone have green Merge verification on the integration tree and before dependent work continues, you may optionally dispatch a fresh final reviewer for a `cursor` review. This is not a per-ticket step and never replaces Pre-merge review, Merge verification, or the mandatory initial final review in step 7. Follow [reference/ORCHESTRATOR.md](reference/ORCHESTRATOR.md) for scheduling and records. End when every ticket has a green Merge verification and no frontier remains.

7. **Run the initial final review.** After all concrete builds are merged, dispatch a fresh final reviewer with the ticket Pre-merge review and Merge verification records, the linked change's target requirement files and capability indexes when present, and the overall diff. Findings return to the original implementers; a fresh final review follows. Fixes and re-review precede PR creation. End when the initial final review passes and its exact final-reviewed SHA and verdict are durable on the coordination ticket.

8. **Open the initial PR.** Only now: sync the latest main, complete the project-documented merged-tree gates and covering acceptance, and write the PR body with the `pr` skill, including the initial final-reviewed SHA and evidence. Then push the integration branch for the first time and open the PR with a real diff. End when the PR is open and its body names the evidence and final-reviewed baseline.

9. **Hand off to Rework.** Preserve the integration tree, affected implementation worktrees, scratch evidence, and shared `progress.md` for open-PR rounds. Ensure every durable conclusion is in its ticket comment or PR record, and hand off the integration branch, worktree pointers, durable initial final-reviewed SHA, and exact triage issue IDs to `rework-spec`; record an explicit empty triage handoff when there are none. End when the first PR is pushed and the Rework handoff is recoverable without local reports. Worktree retention, removal, archiving, and post-merge cleanup belong to `integrating`.

After the first PR push, open-PR feedback, ready-state server failures, and incremental final review are owned by `rework-spec`.
