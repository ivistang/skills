# Command map

All commands are flat top-level subcommands of `spec_change.py`.

| Command | Lifecycle step | Role |
|---|---|---|
| `status` | Check | Read-only: project inventory, or one change's artifact presence, dirty state, and exploration baseline drift with `--change`. |
| `scaffold` | Create | Create missing change, design, exploration, proposal, task, and target artifacts without overwriting existing work. |
| `validate` | Validate | Read-only gate check: validate exploration records, design, proposal, tasks, sparse targets, retirements, and target drift against delivered specs. |
| `reconcile` | Reconcile targets / repair | When `validate` reports stale targets or conflicts, preview or write clean three-way merges of stale targets and report remaining conflicts. |
| `fix-citations` | Repair exploration records | When `validate` reports dead or out-of-range exploration citations (typically after the change retired the cited files), rewrite each backticked token to a bare path without the line anchor; bare `:line` tokens become prose. Warn when a record would keep no live citation or URL. |
| `commit` | Commit | Validate, check target drift, stage owned paths, create the scoped active-change commit, and print the readback. |
| `rename` | Rename | Rename an active change before implementation, update `blocked_by` references in active proposals, and create the scoped rename commit. |
| `archive` | Archive | Run archive plan checks, apply the archive to delivered specs, move the change to archive, and create the scoped archive commit. |

Run from the project home root or any directory inside it:

```bash
python3 -B <skill-base-dir>/scripts/spec_change.py <command> ...
```

The commands locate the project home by searching upward from the working directory for `.vibe/config.toml`; if no marker is found, the command fails with an explicit error. Every command validates the root first: the resolved project home must be the Git toplevel, `repos/` must hold at least one checkout (`repos/<pair-name>/` with `.git`), and `changes/` and `specs/` must resolve inside the project home. The archive target must resolve under `changes/archive/`. Root failures print `spec-change: error: <message>` and exit 2; argparse usage errors exit 2. Commands take no lock; each reads current Git and working-tree state.

| Command | Exit codes |
|---|---|
| `status` | 0; Fail => 2 |
| `scaffold` | 0; Fail => 2 |
| `validate` | 0 valid; 1 validation, stale, or conflict errors; Fail => 2 |
| `reconcile` | 0 no conflict; 1 conflict or error; Fail => 2 |
| `commit` | 0 committed; 1 validation or stale errors; Fail => 2 |
| `rename` | 0 renamed and committed; 1 validation or stale errors; Fail => 2 |
| `archive` | 0 applied and committed; Fail => 2 |

## status

Purpose: read-only check. Use without `--change` for project inventory before choosing or naming a change; use with `--change` to see artifact presence, dirty state, and whether exploration baselines still match code HEAD.

Syntax: `status [--change <change>]`

Without `--change`, prints the project inventory, one per line:

- `HEAD: <project home SHA>`
- `code HEAD: <sha>` when one checkout exists, otherwise `code HEAD [<pair>]: <sha>` per checkout
- `capabilities:` capabilities that have `specs/<capability>/spec.md` (comma-separated, or `none`)
- `changes:` active directories under `changes/` except `archive` (comma-separated, or `none`)
- `adrs:`, `glossaries:`, `architecture:` Git-tracked docs under `domains/` matching `domains/.../adr/*.md`, `domains/.../glossary.md`, and `domains/.../architecture/*.md` (comma-separated, or `none`)

With `--change`, prints the project home `HEAD`; if the change directory is absent, prints `change: absent`, a note to run the change stage first, and exits 0. For an existing change it prints:

- `change: changes/<change>`
- `exploration:` record file names or `none`
- `design.md:`, `proposal.md:`, `tasks.md:` each `present` or `missing`
- `design draft: yes|no`
- `targets:` sparse target capability names or `none`
- `dirty change: none` or the `git status --porcelain` output for the change directory, followed by a note to confirm uncommitted edits
- `exploration baseline: changes/<change>/exploration/<file> @ <sha>` per record with a SHA, plus a note when no code HEAD begins with that baseline (code facts may be stale)
- a note when a record's frontmatter commit has no SHA, and notes when `exploration/` is absent (allowed for revising an existing full-state change; a new change needs committed exploration records and `design.md`)

## scaffold

Purpose: create missing artifacts without overwriting existing work. It creates `design.md` and exploration templates on request, and creates `proposal.md`, `tasks.md`, completed design sections, and target skeletons once the change's exploration inputs are committed.

Syntax: `scaffold --change <change> [--exploration SLUG ...] [--repo NAME] [--capability CAP ...]`

Always ensures the change directory and `design.md` exist:

- `--change` is a kebab-case change name (`archive` reserved), resolved under `changes/`.
- `design.md` is created from a template (`draft: true`, `skip_specs: false`) and prints `created: <path>`; when it already exists, prints `exists: <path> (unchanged)` and leaves it alone.
- Each `--exploration SLUG` (repeatable, deduplicated in order) creates `changes/<change>/exploration/<slug>.md` from a template and prints `created: <path>`; an existing record prints `exists: <path> (unchanged)`. Slugs must be kebab-case and not `archive`, otherwise Fail. The exploration template frontmatter pins `commit: <SHA>` (HEAD of the selected checkout) and `updated_at: <YYYY-MM-DD>` (today). `--repo NAME` selects the checkout under `repos/`; it is required when multiple checkouts exist and validated against available names when passed.
- Refuses retired `research.md` or `research/` paths with Fail.

Artifact scaffolding beyond design/exploration runs for an existing full-state change, or for a new change whose exploration records and `design.md` exist in `HEAD` and match it (`git diff --quiet HEAD`). When a new change's exploration inputs are not committed, only change/design/exploration scaffolding runs; passing `--capability` before that commit Fails ("must be committed by the exploration commit"). When a new change has no exploration records or `design.md` and `--capability` is passed, it Fails ("new changes need committed exploration records and design.md").

Additional scaffolding:

- Creates `proposal.md` and `tasks.md` from templates when absent and prints `created: <path>`. When `design.md` still has `draft: true`, `tasks.md` is not created and a note is printed. Missing `Design restatement`, `Decisions`, or `Risks / Tradeoffs` sections in `design.md` are appended and reported as `updated: ...`.
- For an existing full-state change, absent `exploration/` prints a note.
- Each `--capability CAP` (repeatable) must match kebab-case capability paths (slash-separated segments). A capability with a delivered `specs/<capability>/spec.md` gets a note to add only changed requirement files and a new index only when the list changes, and no skeleton. An absent capability gets `specs/<capability>/spec.md` skeleton (`created: ... (new capability skeleton)`) or `exists: ... (unchanged)`. With `skip_specs: true`, no target specs are created and a note is printed.

## validate

Purpose: read-only gate check. It validates whatever the change currently declares: exploration records and design, proposal, tasks, sparse targets, retirements, and—when targets exist—that each sparse target already includes the current delivered spec. It never writes files.

Syntax: `validate --change <change> [--list]`

Prints notes and errors to stderr (`note:`, `error:`); on any error returns 1. Otherwise prints `ok: <change>: <N> target(s), <M> retirement(s)` to stdout. `--list` adds `target <capability>`, `retire <capability>`, and `remove <capability>/<filename>` lines.

Validation covers:

- change absent => `change not found`.
- Exploration: `research.md`/`research/` retired; exploration records required for a new change (absent `exploration/` is a note for revising an existing full-state change). Each record must be a `.md` file directly under `exploration/` with a kebab-case name, YAML frontmatter with `commit: <7-40 hex SHA>` and `updated_at: YYYY-MM-DD`, non-empty `## Question`, `## Evidence`, `## Current behavior`, `## Constraints`, `## Related specs and changes`, `## Unknowns`, and `## Conclusions` sections, and at least one `` `path:line` `` citation or `http(s)://` URL. Every `` `path:line` `` citation must resolve to an existing file within the project home or a `repos/` checkout, must not escape it (`..` or absolute paths), and its line must exist in the file.
- `design.md` exists with `Design restatement`, `Decisions`, `Risks / Tradeoffs`. It supplies `draft:` and `skip_specs:` frontmatter flags.
- `proposal.md`: required unless draft (then a note); needs YAML frontmatter with `blocked_by` as a list of unique kebab-case change names (excluding `archive` and the change itself); needs content outside `## Retired capabilities`; at most one `Source:` line whose value is `none` (case-insensitive) or `#<positive integer>`; retired capability entries need a valid capability, evidence, and no duplicates.
- `tasks.md`: required unless draft (then a note); checkboxes rejected; needs at least one numbered task (`1.2`, `1.2.3`, or `1.`).
- Sparse targets under `changes/<change>/specs/<capability>/`: capability names valid; only markdown files; effective index is the change's `spec.md` else the delivered `specs/<capability>/spec.md`. Index must start with `# Specification`, have non-empty `## Purpose` and `## Requirements`, no `### Requirement:` blocks, no `ADDED|MODIFIED|REMOVED|RENAMED Requirements` headings, links only under `## Requirements`, entries of the form `- [Name](./<kebab-slug>.md)`, no duplicate links, at least one link. Requirement files: first line `# Requirement: <name>`, exactly one H1, no `### Requirement:` blocks, only `## Scenario: <name>` second-level headings, at least one scenario. Every requirement file must be a direct child linked by the effective index. Files in the change capability not linked by its own index error. Delivered requirement files omitted from an updated change index produce removal notes. Requirement word counts over 800 (CJK chars / 2 + alphanumeric words) produce notes.
- Removals: retirement cannot also be a target capability and must have a delivered `specs/<capability>/spec.md`. `skip_specs: true` requires an empty change `specs/` and no declared targets or retirements. A change must declare a target spec, a retirement, or `skip_specs: true`, except while `design.md` has `draft: true` and `proposal.md` is absent.
- `tickets/` inside the change directory is not validated or rejected, so compacted tickets can be present.

### Target drift check

After structural validation passes, `validate` checks each sparse target file independently against delivered `specs/` at `HEAD`, using the target file's history as the three-way merge base. Any stale target, merge conflict, or unreadable file is reported as an `error:` line and exits 1.

Base anchors come from the change's target history: for a target `spec.md`, the latest commit touching that target index at which the target file is a full-state index (`# Specification`, `## Purpose`, `## Requirements`, no `### Requirement:` blocks, no operation headings); for other target files, the latest commit touching that target file. The base is the delivered file at that anchor (`HEAD` when there is no anchor), or empty when the delivered file did not exist at the anchor.

Statuses: `same` (target equals delivered `HEAD`) and `clean` (three-way merge equals target) pass. `merged` (merge result differs from target => stale), `conflict` (merge conflicts => error; reporting includes base description), and `error` (unreadable file) fail. Requirement files merge scenario blocks semantically when all three versions have valid `## Scenario:` headings; otherwise line-based `git merge-file --diff3`. A target index omitting a delivered requirement link is a removal check; changed delivered requirements after the anchor produce a removal conflict.

## reconcile

Purpose: resolve target drift reported by `validate`. Without `--write` it previews auto-merges and conflict points; with `--write` it writes only clean auto-merge results to target files. It never commits and leaves conflicts for a complete-snapshot edit, followed by `validate` again.

Syntax: `reconcile --change <change> [--write]`

Runs the same merge plan as the target drift check in `validate`. Prints:

- `auto-merge: <capability>/<file>` for a clean merge preview, or `merged: <label>` when `--write` writes the merged result to the target file
- `conflict: <label> (<N> hunk(s), base: <base description>)` followed by current/base/target excerpts; semantic requirement conflicts report each conflicted scenario or requirement preamble
- `conflict: target <capability>/<file>: removal conflict; ...` for removal conflicts
- `error: <label>: cannot read: ...` to stderr
- `merge summary: <total> target file(s): <same> current, <clean> reconciled, <merged> auto-merged, <removals> removal conflict(s), <conflicts> conflict(s), <errors> error(s)`

Returns 1 when any conflict or error remains, otherwise 0. Without `--write`, target files are never modified.

## commit

Purpose: record the active change artifacts in Git. It revalidates the change, checks target drift, stages only owned paths (the change directory minus its `tickets/` subtree plus explicitly included domain docs), refuses unrelated staged work, creates the scoped commit, and prints the Git readback.

Syntax: `commit --change <change> [--message MSG] [--include PATH ...] [--accept-conflicts]`

- Revalidates (`validate` rules, including target drift, notes/errors to stderr); validation errors return 1.
- `--accept-conflicts` skips merge-conflict errors and removal conflicts so manually resolved target files can be committed. Stale or unaccepted errors return 1.
- `--include PATH` (repeatable) accepts only user-authorized domain doc paths matching `domains/glossary-map.md`, `domains/architecture-map.md`, `domains/<name>/glossary.md`, `domains/<name>/architecture/<file>.md`, or `domains/<name>/adr/<file>.md`; other paths Fail.
- Scope is the entire `changes/<change>/` directory except its `tickets/` subtree (tickets stay uncommitted until the archive route commits them) plus included paths. Any unrelated staged path is refused with Fail before and after staging, and a pre-staged ticket file is refused with Fail. Stages with `git add -A -- changes/<change>` plus included paths, excluding `changes/<change>/tickets`. Fails if no owned changes are staged or the staged diff is empty.
- `--message` is used verbatim and must have a non-empty subject line. When omitted, the message defaults to `docs(spec): propose <change>` when `HEAD:changes/<change>/proposal.md` is absent, else `docs(spec): update <change>`.
- Commits and prints the HEAD, `git show --stat --oneline -1`, and status readback.
- Unstaged unrelated work is left untouched.

## rename

Purpose: rename an active change before implementation and commit the rename with its dependency references. Refused once `changes/<old>/tickets/` contains any ticket, because implementation has started.

Syntax: `rename --old <old> --new <new> [--message MSG]`

- Validates the old change with the same structural and target-drift checks as `validate` before moving; validation errors return 1.
- Refuses an invalid or existing new name, an archived change name, unrelated staged files, and uncommitted changes in any active proposal whose `blocked_by` references the old name.
- Moves `changes/<old>` to `changes/<new>`, rewrites `blocked_by` entries naming the old change to the new name in every active `proposal.md`, stages both change paths plus the updated proposals, refuses unrelated staged files, and commits.
- `--message` defaults to `docs(spec): rename <old> to <new>`; a custom message is used verbatim and must have a non-empty subject line.
- Prints `renamed: changes/<old> -> changes/<new>`, each `updated blocked_by: <path>`, and the HEAD/stat/status readback.
- Does not update Vibe Mode state; run `vibe_state.py rename --old <old> --new <new>` for a tracked effort.

## archive

Purpose: execute the archive operation and its Git commit after the caller has confirmed delivery and retirements. It refuses conflicts and unconfirmed retirements before syncing or moving.

Syntax: `archive --change <change> [--date YYYY-MM-DD] [--confirm-retirement] [--message MSG]`

`--date` defaults to today (`YYYY-MM-DD`); an invalid date Fails with `--date must be YYYY-MM-DD: <value>`. The archive target is `changes/archive/<date>-<change>`, or `changes/archive/<change>` when the change name already starts with `YYYY-MM-DD-`.

- Builds the archive plan:
  - change exists and `design.md` is not `draft: true`;
  - `proposal.md` `Source:` line: absent or `none` => `source: none`; `#<positive integer>` => that value; multiple lines or an invalid value Fail;
  - validates the change structure with the same checks as `validate` (without the target drift check); validation errors Fail;
  - archive target must not already exist;
  - unrelated staged files are refused; uncommitted change and spec inputs are staged by the archive commit.
- If the change has retirements and `--confirm-retirement` is not passed, Fails listing the capabilities.
- Computes per-target added/modified/removed counts, previews reconcile, and on remaining conflicts prints the reconcile output then Fails ("merge conflicts remain; resolve them in the target files and rerun archive"). Runs reconcile with `--write`; a nonzero result Fails ("merge changed while applying; ...").
- Compacts active ticket directories under `changes/<change>/tickets/` into one `<ticket-id>.md` per ticket (equal to `show <ticket-id> --full`), verifying each compacted file splits back byte-for-byte before deleting the directories.
- Writes `changes/<change>/spec-delta.md` (target capabilities as `## <capability>` sections with index/added/modified/removed status; a `## Retired capabilities` section for retirements).
- Applies each target capability over `specs/<capability>/`: copies changed or added requirement `.md` files, replaces `spec.md` when the change index exists and removes delivered requirement files omitted from its links. Removes delivered directories for confirmed retirements.
- Moves the change directory to `changes/archive/<target name>` (compacted `tickets/` move with it), then removes the archived change's duplicate sparse `specs/` directory.
- Scope for the commit is the old active path, the archived change path, and affected delivered spec paths derived from `spec-delta.md` capabilities (historical archives: sparse `specs/`) plus retirements parsed from archived `proposal.md`. Unrelated staged paths are refused before staging and after staging. Stages with `git add -A --` over the scope. Fails when no archive changes are staged or the staged diff is empty.
- Message defaults to `docs(spec): archive <change>`; a custom `--message` is used verbatim (stripped, no prefix added).
- On commit failure Fails with the note that sync and move are complete and Git recovery is needed, plus Git's error. On success prints `sync:` / `retire:` lines, `tickets: <n> compacted, <m> comments folded` when tickets were compacted, per-capability summaries, `source: <source>`, `delta: <path>`, `archived: <archived path>`, and the HEAD/stat/status readback. Closing a source issue named by `Source:` is the caller's job, not this command's.
