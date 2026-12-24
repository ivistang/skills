# Integrating stage

Use this reference when `state.md` has `stage: integrating`.

At entry, load `pr`, `gitea-cli`, `spec-change`, `ticket-tracker`, `scratch`, and `worktree`.

1. **Open the PR and confirm the merge.**
   - Check that `main` equals the upstream main SHA recorded by the final freshness barrier. If it has advanced, stop with `vibe_state.py set --change <change> --waiting-event user-decision-required --waiting-reason "<text>"`.
   - If `state.md` already carries a `pr` pointer, update that PR instead of opening one: final title from the change name without the `WIP:` prefix, body regenerated from the ticket store (each round's passing Final review and Merge verification pointers), ready for review. Otherwise open the PR against `main` with that final title and body. Record its number as the `pr` pointer in `state.md`.
   - Ask the user to review and merge. When the user confirms the full merge SHA, check again that `main` equals the upstream main SHA; if it has advanced, stop with the same `user-decision-required` command; otherwise record `merge_sha=<full-sha>` as a `state.md` pointer with `set --pointer`. If the user requests changes instead of merging, record the decision in `state.md` `next` and stop without verification or archive.
   End when the PR number is recorded and either the `merge_sha` pointer or the stop decision is set.
2. **Verify the actual main tree.** Start from the user-confirmed full merge SHA. In the main worktree, confirm `main` names that exact commit and run the repository-documented local gates and covering acceptance on that tree. Write a `coordination-record` comment on the latest round coordination ticket (slug `actual-main-verification-a1`; increment the attempt number on repeats) recording the merge SHA, commands, and durable evidence pointers, then record `actual_main_verification=<comment-path>` as a `state.md` pointer with `set --pointer`. When local verification fails, preserve the evidence and stop with `vibe_state.py set --change <change> --waiting-event post-merge-attention-required --waiting-reason "<text>"`. End when the verification record exists or the stop is recorded.
3. **Handle any main-tree defect.** Skip to step 4 when step 2 found none. Otherwise, for each defect, create a bug issue with the merge SHA and local failure evidence; link an existing issue when one already tracks the defect. A defect confined to an obvious repair with no contract change is trivial: fix it with a focused PR linked to the bug issue. A non-trivial or contract-changing defect starts a new change. Ask the user whether the fix blocks this archive:
   - Blocking: stay in `integrating`; after the fix merges, repeat step 2 on the new main merge SHA.
   - Non-blocking: obtain the user's explicit acceptance of the open issue before this change archives.
   End when every defect has a bug issue carrying the merge SHA and evidence and the user has decided whether it blocks this archive.
4. **Confirm delivery and acceptance.** Use `ticket-tracker show` to confirm every implementation and fix ticket in the delivered change's rounds is closed or withdrawn. Raise any incomplete numbered task with the user. Ask the user explicitly to confirm delivery and acceptance; end when the user confirms.
5. **Reconcile and archive.** Archive the change with `spec-change`. Obtain explicit user confirmation for every capability retirement before archiving. End when the archive commit exists and its readback and `spec-delta.md` path are reported.
6. **Close the source issue.** Close the source issue named by the proposal's `Source:` line with a pointer to the archived change; when there is no source issue or it is already closed, report that and continue. End when the source issue disposition is reported.
7. **Retain evidence and clean up.** Retain evidence, remove implementation worktrees, and stop repository processes as the repository's instructions document. Add pointer lines in `state.md` for `archive_commit`, `spec_delta`, `retained_evidence`, and `cleanup_readback`. End when the cleanup readback is reported and those pointers are recorded.

End when every step's outcome satisfies the `integrating → retro` gate in [TRANSITIONS.md](TRANSITIONS.md), then request explicit user approval for `retro`.
