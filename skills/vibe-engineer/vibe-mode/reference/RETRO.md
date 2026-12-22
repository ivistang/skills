# Retro stage

Use this reference when `state.md` has `stage: retro`.

At entry, load `retro` and `repo-verifier`; candidate and lesson encoding below use `repo-verifier`'s check/gate terms and routing directly.

1. **Run retro and record its report.** Run `retro` on the current session and tracked change. Record each reported improvement candidate with `retro-add` as `pending`. For a reported recurring failure class that meets [LESSONS.md](LESSONS.md) admission, record it with `lesson-add` and its occurrence pointers instead of a duplicate retro candidate; cite the lesson ID in any related candidate. When no candidates or lessons exist, continue to step 4.
2. **Apply authorized candidate modifications.** For each retro candidate, ask the user whether to apply or reject it, then act on the decision:
   - repository structure: place the rule into its owning tool config, root recipe, test layer, or standards section per `repo-verifier`;
   - project documentation: edit the repository document the candidate names through the repository's normal documentation and review flow;
   - agent-environment documents and skills: load `writing-for-agents` and edit them directly.
   Resolve each candidate as `completed` or `rejected` with its evidence pointer. End when every retro candidate has an outcome and evidence pointer.
3. **Resolve lessons and persist runbook lessons.** Read [LESSONS.md](LESSONS.md) and list pending lessons with `lesson-list --change <change> --status pending`. For every pending lesson, get the user's decision and resolve it with `lesson-resolve`: encode the rule into a check gate or standards section per `repo-verifier` (`encoded`), write a runbook lesson under `runbook/lessons/` (`documented`), dismiss it (`dismissed`), or hand it off (`handed-off`). Only this stage writes or edits runbook lessons. After any runbook write, run `qmd update` and `qmd embed -c lessons` from the project home root. End when `lesson-pending --change <change>` exits 0 and `lesson-runbook-check` exits 0.
4. **Close the workflow.** Report each candidate's outcome and each lesson's outcome and evidence pointer. Ask the user explicitly whether to close; only after explicit confirmation run `set --change <change> --stage done --confirm-done`.

Retro may span multiple sessions.
