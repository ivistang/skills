# Propose route

The propose route is the change's own lifecycle: inspect, create, fill, validate, reconcile targets, and commit.

```mermaid
flowchart LR
    status --> scaffold --> validate
    validate -->|clean| commit
    validate -->|conflict/stale| reconcile
    reconcile --> validate
```

1. **Check with `status`.** Without `--change`, inspect project inventory (HEADs, capabilities, active changes, domain docs). With `--change`, inspect that change's artifacts, dirty state, and exploration baselines.
2. **Create with `scaffold`.** Create the change directory, `design.md`, exploration templates, and target skeletons with the requested flags; missing `proposal.md` and `tasks.md` are created once the change's exploration inputs are committed.
3. **Fill the artifacts.** Write `design.md`, exploration records, `proposal.md`, `tasks.md`, and target requirement files using the artifact templates under [templates/](../templates/); keep `proposal.md` frontmatter `blocked_by` as the list of change names that must land first, and remove `draft: true` from `design.md` when the artifacts are ready. Keep scaffolded opening and closing `---` frontmatter fences intact and edit sections in place rather than retyping frontmatter. In exploration records, cite full paths relative to the project home or repository root (such as `repos/shoal-agent/package.json:1` or `domains/architecture-map.md:1`), never bare filenames, and write `http(s)://` URLs without surrounding backticks. Keep `## Conclusions` to verified facts and constraints, and place candidate solutions or unconfirmed design choices in `## Unknowns` for interview and design confirmation.
4. **Validate with `validate`.** Run `validate` to check change structure, targets, and target drift against delivered specs. It never writes files; stale or conflict errors send you to `reconcile`.
5. **Reconcile targets with `reconcile`.** Run `reconcile [--write]` to preview or write clean merges of stale targets, or to inspect remaining conflicts. Edit conflicts as complete snapshots, then run `validate` again; repeat until `validate` is clean. `reconcile --write` writes only clean auto-merges.
6. **Commit with `commit`.** Revalidate, check target drift, stage the owned paths (change directory plus included domain docs), create the scoped commit, and report the readback.

A change whose scope materially changes can be renamed before implementation with `rename --old <old> --new <new>`; it moves the directory, updates `blocked_by` references in active proposals, validates, and commits. Rename is refused once tickets exist.

The calling workflow owns what the change should contain and when to run these steps; these commands only inspect and write the change's mechanical artifacts.

Command syntax, options, exit codes, and detailed behavior: [commands.md](commands.md).
