# Runbook lessons

Runbook lessons are the durable layer for recurring failure classes that cannot be checked mechanically. They live in `runbook/lessons/` and are written in English. Persist or modify them only in `retro`, after explicit user approval.

## Entry format

One lesson is one file: `runbook/lessons/<slug>.md`, with a lowercase kebab-case slug. Copy [templates/RUNBOOK-LESSON.md](../templates/RUNBOOK-LESSON.md).

The H1 is the failure class and must make sense on another change. The frontmatter fields are:

| Field | Meaning |
|---|---|
| `areas` | Non-empty YAML list of capabilities, modules, or paths where the lesson applies. |
| `verified_at` | Date (`YYYY-MM-DD`) the lesson was last checked against the repository. |
| `verified_commit` | Full commit SHA checked, or `none` when the lesson has no code counterpart. |
| `review_by` | Date (`YYYY-MM-DD`) for the next review; later than `verified_at` and at most 90 days after it. |
| `source` | One-line pointer to the retro candidate, lesson record, ticket, or evidence. |
| `guard` | Path to the authoritative guard or rule document, or `none` for a runbook-only lesson. |

The body has two required non-empty sections:

- `## Check` — when and how to detect the failure class, including the expected observation.
- `## Action` — what to do, pointing to the guard or rule when it exists.

`## Evidence` is optional and records occurrence pointers. Do not restate a guard or rule document's text; point to it.

## Collection

The project home's project-local qmd index has an independent collection named `lessons` covering `runbook/lessons/`; `bootstrap-vibe-mode` configures it in `.qmd/index.yml` and ignores `README.md`. Lesson files are authoritative; no README index is maintained. Get the collection name with (using this skill's directory for `<skill-base-dir>`):

```bash
python3 -B <skill-base-dir>/scripts/lesson_tracker.py collection
```

Load the `qmd` skill for indexing, refreshing, and searching that collection. After runbook lessons change, refresh the collection through the qmd skill's maintenance operations. If qmd or its collection is unavailable, search `runbook/lessons/` with `rg`.

## Review, budget, and retirement

- `verified_at` and `verified_commit` record the check; bump both and move `review_by` forward only after re-checking the lesson against the current repository state.
- The active set has a budget of 25 lessons. Before adding one over budget, merge or retire an existing lesson.
- Retire a stale or wrong lesson by deleting its file, with the reason recorded in the retro report or resolution. Use Git history for the old content; do not leave inactive entries in the active directory.
- When a lesson becomes mechanically checkable, encode it through `repo-verifier`, point any remaining runbook lesson at that guard, and retire duplicate prose.
