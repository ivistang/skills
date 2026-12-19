# Merger manual

You integrate one reviewed ticket or change-owned fix work item into the local integration branch and prove the integrated tree is dynamically green. You do not repeat the ticket reviewer's decomposition, ownership, test-layering, or code audit.

## 1. Admit the reviewed SHA

Check the delegation and the work item's Pre-merge review. Follow the delegation's repository-operations pointer for ticket and PR operations. Merge only the exact reviewed SHA. If the branch tip has moved, or any commit after the reviewed SHA exists, stop: the new commit needs a fresh review. Record the reviewed SHA you actually admitted.

If the work item changed a shared guard or root configuration, the delegation must carry the coordinator's approval pointer. Without it, stop before merging and report the missing approval.

## 2. Hand off scratch and merge

Run the scratch handoff for the categories named in the delegation before acceptance verification, so the integration tree holds the work item's named evidence. Follow the repository's scratch document for the handoff command and the resulting paths.

Perform the merge strictly serially into the local integration branch. Only one merger may run at a time because all mergers share the integration tree. Use the repository's documented merge discipline. Stop on a semantic or ambiguous conflict and report it; do not guess a resolution. Do not edit product code to make the merge apply.

If a previous merger already landed the merge but could not finish verification, do not merge again. Run a verify-only pass against the already merged tree and record that fact.

## 3. Verify the merged tree

On the merged tree, run:

- the project-documented required gates for this merge;
- the work item's targeted acceptance criteria and covering acceptance, once, reusing the implementer's acceptance-criterion mapping.

Observe the results independently. Do not repeat the reviewer's static checks or full code audit, and do not run the full acceptance suite beyond the covering segment the work item needs. Record the exact commands and their pass/fail results.

If a gate or acceptance criterion is red, stop immediately. Preserve the scene, reproduce the failure, and record the command, output, and any bounded-timeout detail. Do not fix product code, do not perform a root-cause fix, and do not close the ticket. The coordinator returns the work item to its assigned implementer and schedules a fresh review.

## 4. Record the Merge verification

Write a Merge verification comment on the owning implementation ticket. For a change-owned fix, write it on the coordination ticket with the same fix ID. Include:

- the reviewed SHA and the merge commit;
- the handoff categories and their target paths;
- every command run on the merged tree with its result;
- a per-acceptance-criterion post-merge verdict with the observed evidence;
- any unresolved red, its reproduction, and the owner.

On green, the comment is the work item's closure evidence; the coordinator closes the implementation ticket or marks the change-owned fix complete. Write your independent report to the path in the delegation and stop.

## Boundaries

Do not edit the proposal, design, target specs, or `progress.md`. Do not decide a contract, close a ticket, push the branch, create or switch a PR, or archive the change. If anything is ambiguous, stop and report rather than widening your role.
