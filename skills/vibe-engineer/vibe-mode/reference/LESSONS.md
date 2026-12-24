# Lesson ledger and runbook lessons

A **lesson** is a recurring failure class with at least two independent occurrences, kept until a check gate, standards rule, or runbook lesson prevents it. The **effort ledger** (`progress/vibe/<effort-id>/lessons.json`) holds active lessons for one effort; the **runbook** (`runbook/lessons/<slug>.md`) holds durable English lessons across changes.

All commands below run with `python3 -B <vibe-mode-skill-dir>/scripts/vibe_state.py <command>` from inside the project home; `--change <change>` or `--effort <effort-id>` selects the target effort.

## Admission

Record a lesson only when all of these hold:

1. At least two independent occurrences, each with its own evidence pointer.
2. A one-sentence failure class that still makes sense on another change.
3. A clear expected observation and a plausible structural home for `lesson-add --candidate`: `guard` for a check gate, `rule` for a standards section, or `runbook` for a runbook lesson.
4. No existing check, standards rule, or runbook lesson already covers it.

A first occurrence stays a normal ticket or defect record. Routine progress, one-off bugs, preferences, and speculation stay in their ordinary records.

Budgets: at most 3 pending lessons per effort and 5 across all tracked efforts; merging into an existing pending lesson is always allowed. Recording and consulting never edit product code, specs, check gates, standards sections, or runbook files, and never change stage or block a round.

## Implementation and round work

When a failure class recurs, record it with two distinct occurrence pointers (`--candidate` is `guard`, `rule`, or `runbook`):

```bash
python3 -B <vibe-mode-skill-dir>/scripts/vibe_state.py lesson-add \
  --change <change> --title "<failure class>" --candidate guard \
  --occurrence "<evidence pointer 1>" --occurrence "<evidence pointer 2>"
```

A matching pending lesson (case-insensitive title, same `candidate`) merges newly supplied `--occurrence` pointers instead of creating a duplicate; adding occurrences to an existing pending lesson requires at least one new pointer.

```bash
python3 -B <vibe-mode-skill-dir>/scripts/vibe_state.py lesson-list --change <change> [--status pending]
python3 -B <vibe-mode-skill-dir>/scripts/vibe_state.py lesson-pending [--change <change>]
```

`lesson-list` and `lesson-pending` omit `--change`/`--effort` to cover all tracked efforts; `lesson-pending` exits `1` while any lesson is pending. `show` also prints `pending_lessons` for the target effort.

Before repeating a known failure, consult runbook lessons through the `lessons` QMD collection (see the `project-docs` skill) and fall back to `rg` over `runbook/lessons/` when QMD or its index is unavailable. Pending lessons stay in the effort ledger and carry into `retro`.

## Retro processing

Retro is the only stage that resolves lessons and persists runbook lessons:

1. Record any retro-discovered failure class that meets Admission with `lesson-add` instead of a duplicate retro candidate. Non-lesson improvements remain retro candidates; if a retro candidate and a lesson describe related work, point to each other by ID in their resolution text.
2. For each pending lesson (`lesson-list --change <change> --status pending`), get the user's decision and resolve it once with one of `encoded`, `documented`, `dismissed`, or `handed-off`:

   ```bash
   python3 -B <vibe-mode-skill-dir>/scripts/vibe_state.py lesson-resolve \
     --change <change> --id <id> --status documented \
     --resolution "runbook/lessons/<slug>.md"
   ```

   - `encoded`: encode the rule through `repo-verifier` into a check gate or standards section; `--resolution` is the changed config, script, or standards file path with its commit.
   - `documented`: write a concise English lesson at `runbook/lessons/<slug>.md` (optionally starting from [../templates/RUNBOOK-LESSON.md](../templates/RUNBOOK-LESSON.md)) and pass the runbook path as `--resolution`. Validation checks only that the file is non-empty English markdown with an H1. For the other statuses, pass the pointer or reason as `--resolution`.
   - `dismissed`: give the reason.
   - `handed-off`: give the ticket or change pointer. A handed-off lesson is no longer pending and does not block closing; it may later be resolved again in a later retro to `encoded`, `documented`, or `dismissed`.

   A guard action that changes repository files follows the normal review and merge flow: in `implement`, route it through the current round's ticket; in `integrating`, through the current PR or issue flow; otherwise start a ticket or change. Do not edit check scripts or configs directly after the archive.
3. After writing or updating runbook lessons, refresh the `lessons` collection from the project home root with `qmd update` (and `qmd embed -c lessons` when vector recall over new entries is needed).

## Runbook lesson format

Runbook lessons live in `runbook/lessons/<slug>.md` with a lowercase kebab-case slug, written in English and persisted or modified in `retro` after explicit user approval (or on an explicit user request to edit runbook files). One lesson is one file with an H1 title.

Lessons come from actual development work on this project. Keep the text free-form: describe the pitfall or symptom, why it happens, and what to do instead, in whatever structure reads clearest. No frontmatter, `review_by` schedule, fixed sections, or embedded evidence log is required — occurrence pointers justify promoting a candidate in the ledger, and do not belong inside the lesson document itself.

No README index is maintained; lessons are found through the `lessons` QMD collection and `rg`.

- The active set has a budget of 25 lessons. Before adding one over budget, merge or retire an existing lesson; H1 titles must not duplicate an active entry's H1.
- Retire a stale or wrong lesson by deleting its file, with the reason recorded in the retro report or resolution. Use Git history for the old content.
- When a lesson becomes mechanically checkable, encode it through `repo-verifier` and retire duplicate prose.

## Closing gate

`lesson-runbook-check` exits nonzero on a non-English, missing-H1, duplicate-title, or over-budget runbook entry. `retro → done` (`set --change <change> --stage done --confirm-done`) is refused by `vibe_state.py` unless the effort has no pending lessons and `runbook_issues` passes.
