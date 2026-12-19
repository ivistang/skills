# Retro stage

Use this reference when `state.md` has `stage: retro`.

1. **Invoke `retro` and record its report.** Pass the session and change evidence. The skill only investigates and reports candidates; it does not edit repository rules or workflow state. Record each reported candidate with `retro-add` as `pending`; if none exists, continue.
2. **Apply authorized modifications.** For each candidate, obtain the user's decision and route repository structure to `repo-verifier`, project documentation to its owning flow, and agent-environment skills to direct maintenance with `writing-for-agents`. Repository edits follow the owning change and review flow; skill maintenance stays separate from project tickets and changes. Resolve each candidate as `completed` or `rejected` with its evidence pointer.
3. **Close the workflow.** When no candidates are pending, report the result and ask the user explicitly whether to close. Only after explicit confirmation, run `set --stage done --confirm-done`.

Retro may span multiple sessions; keep `stage: retro` while any candidate or report is pending. `repo-verifier` is a guard-action destination, not a stage. The terminal `done` state has no stage reference.
