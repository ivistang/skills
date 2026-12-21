# Retro stage

Use this reference when `state.md` has `stage: retro`.

At entry, load `retro`.

1. **Run retro and record its report.** Run `retro` on the current session and tracked change. Record each reported improvement candidate with `retro-add` as `pending`. For a reported recurring failure class, load the `lesson` skill and record it as a lesson with its occurrence pointers instead; keep one pending record per fact and cite the lesson ID from any related candidate. When no candidates or lessons exist, continue to step 4.
2. **Apply authorized candidate modifications.** For each retro candidate, ask the user whether to apply or reject it, then act on the decision:
   - repository structure: load `repo-verifier` and perform its guard action;
   - project documentation: edit the repository document the candidate names through the repository's normal documentation and review flow;
   - agent-environment documents and skills: load `writing-for-agents` and edit them directly.
   Resolve each candidate as `completed` or `rejected` with its evidence pointer. End when every retro candidate has an outcome and evidence pointer.
3. **Resolve lessons and persist runbook lessons.** Load the `lesson` skill. For every pending lesson, get the user's decision and resolve it under the skill's rules: load `repo-verifier` for guard or rule encoding, write a runbook lesson under `runbook/lessons/`, dismiss it, or hand it off. Only this stage writes or edits runbook lessons and refreshes the `lessons` collection with the `qmd` skill. Run the `lesson` skill's `pending` gate for this change and its `runbook-check`; end when no lesson is pending and the runbook check passes.
4. **Close the workflow.** Report each candidate's outcome and each lesson's outcome and evidence pointer. Ask the user explicitly whether to close; only after explicit confirmation run `set --change <change> --stage done --confirm-done`.

Retro may span multiple sessions.
