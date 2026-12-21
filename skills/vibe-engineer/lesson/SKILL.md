---
name: lesson
description: "Record, consult, and resolve recurring failure-class lessons across implementation and retro: maintain the effort lesson ledger, search durable runbook lessons, and persist them only during retro."
---

A **lesson** is a recurring failure class with at least two independent occurrences, kept until a guard, rule, or runbook lesson prevents it. The **effort ledger** holds active lessons for one change; the **runbook** holds durable English lessons across changes.

## Admission

Record a lesson only when all of these hold:

1. At least two independent occurrences, each with its own evidence pointer.
2. A one-sentence failure class that still makes sense on another change.
3. A clear expected observation and a plausible structural home: a guard, a rule document, or a runbook operational lesson.
4. No existing verifier, rule document, or runbook lesson already covers it.

A first occurrence stays a normal ticket or defect record. Routine progress, one-off bugs, preferences, and speculation stay in their ordinary records.

## Records

- **Effort ledger** (`progress/vibe/<effort-id>/lessons.json`): keyed by the immutable effort; a split successor starts fresh. Open the ledger with the target effort's `--change <change>` or `--effort <effort-id>`.
- **Runbook lessons** (`runbook/lessons/<slug>.md`): written in English and persisted only in `retro` after explicit user approval. Entry format, review cadence, and retirement rules are in [reference/RUNBOOK.md](reference/RUNBOOK.md).
- A guard or rule encoding belongs to `repo-verifier`; a runbook lesson points to it through its `guard` field instead of repeating the rule text.

Run commands inside the project home or any descendant with `python3 -B <skill-base-dir>/scripts/lesson_tracker.py <command>`, where `<skill-base-dir>` is the directory containing this skill's `SKILL.md`. The script discovers `.vibe/config.toml` upward and resolves the target effort from the tracked state.

## Implementation

When a failure class recurs, load this skill and record it with two distinct occurrence pointers. `--candidate` is `guard`, `rule`, or `runbook`:

```bash
python3 -B <skill-base-dir>/scripts/lesson_tracker.py add \
  --change <change> --title "<failure class>" --candidate guard \
  --occurrence "<evidence pointer 1>" --occurrence "<evidence pointer 2>"
```

A matching pending lesson merges the new occurrences instead of creating a duplicate. The script enforces the bounded pending budget and rejects a single occurrence. List the current effort's lessons with:

```bash
python3 -B <skill-base-dir>/scripts/lesson_tracker.py list --change <change> [--status pending]
```

Before repeating a known failure, load the `qmd` skill and search this project's `lessons` collection (covering `runbook/lessons/`); get its collection name with:

```bash
python3 -B <skill-base-dir>/scripts/lesson_tracker.py collection
```

When qmd or its collection is unavailable, search `runbook/lessons/` with `rg`. Recording and consulting never edit product code, specs, `verifier/`, or runbook files, and never change stage or block a round. Pending lessons stay in the effort ledger and carry into `retro`.

## Retro processing

Retro is the only stage that resolves lessons and persists them:

1. Record any lesson-worthy retro failure class through the same `add` command. Non-lesson improvements remain retro candidates, linked to a lesson only when the lesson record exists.
2. For each pending lesson, get the user's decision and resolve it once with one of `encoded`, `documented`, `dismissed`, or `handed-off`:

   ```bash
   python3 -B <skill-base-dir>/scripts/lesson_tracker.py resolve \
     --change <change> --id <id> --status documented \
     --resolution "runbook/lessons/<slug>.md"
   ```

   - `encoded`: load `repo-verifier` and perform the guard or rule action; `--resolution` is the verifier or rule path with its commit.
   - `documented`: write the runbook lesson from [templates/RUNBOOK-LESSON.md](templates/RUNBOOK-LESSON.md) and pass the runbook path as `--resolution`. For the other statuses, pass the pointer or reason as `--resolution`.
   - `dismissed`: give the reason.
   - `handed-off`: give the ticket or change pointer; a handed-off lesson may later be resolved to `encoded`, `documented`, or `dismissed`.

   A guard action that changes repository files follows the normal review and merge flow: in `implement`, route it through the current round's ticket; in `integrating`, through the current PR or issue flow; otherwise start a ticket or change. Do not edit verifier code directly after the archive.
3. After writing or updating runbook lessons, load the `qmd` skill and refresh this project's `lessons` collection using that skill's maintenance operations.
4. Before `retro → done`, require both gates to pass:

   ```bash
   python3 -B <skill-base-dir>/scripts/lesson_tracker.py pending --change <change>
   python3 -B <skill-base-dir>/scripts/lesson_tracker.py runbook-check
   ```

   `pending` exits nonzero while a lesson is pending; `runbook-check` exits nonzero on an overdue, invalid, duplicated, or over-budget runbook entry. Resolve those issues by verifying, updating, replacing, or removing the entry before closing.

## Boundaries

This skill manages lesson records, lesson resolution, the runbook lesson check, and its collection name. Do not edit product code, specs, verifier files, or runbook lessons outside an approved guard or retro action; never record secrets or credentials. Write the report and stop.
