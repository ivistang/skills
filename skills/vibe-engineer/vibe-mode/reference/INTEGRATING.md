# Integrating stage

Use this reference when `state.md` has `stage: integrating`.

1. Start from the user-confirmed merge commit. If `workflow/vibe/POST-MERGE.md` exists, read and execute its repository-specific monitoring and evidence instructions. If it does not exist, proceed directly to archive preparation.
2. Keep the stage active through any required fix PR. New fix PRs use `implement-spec` before their first push and `rework-spec` afterward; after each fix merges, execute the post-merge instructions again for the new merge commit. Do not archive with an outstanding red or unfinished post-merge operation.
3. After every post-merge instruction is complete, call `spec-archive`. Its delivery/acceptance confirmation, target reconciliation, retirement confirmations, apply, commit, and readback gates remain in force.
4. Complete the repository-documented scratch retention and worktree/process cleanup after archive. Record the archive commit, `spec-delta.md`, retained evidence, and cleanup readback.

The stage completes only after all post-merge operations, archive commit, retention, and cleanup are reported. Request approval for `retro`. Target-spec conflicts use `spec-propose` internally without changing the Vibe Mode stage.
