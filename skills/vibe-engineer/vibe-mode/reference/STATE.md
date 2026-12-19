# Vibe Mode state

State is a local scheduling pointer kept in the project home at `progress/vibe/`, keyed by an immutable effort ID. Each effort owns exactly one mutable change pointer:

```text
<project-home>/progress/vibe/<effort-id>/
  state.md        # effort identity, change pointer, stage, status, pointers, history
  triage-record.md # Rework candidate intake, dispositions, issues, and blocked_by
  lessons.json    # bounded pending-lesson ledger (see LESSONS.md)
  retro.json      # retro candidates with completed/rejected dispositions (retro stage)
```

Run script commands from the project home root; state is local and never committed, and is never stored in a code worktree.

## `state.md`

The script owns the frontmatter and history lines in `state.md`, and the separate triage ledger described below; agents may add pointer lines through `set --pointer`:

```markdown
---
effort: document-search-a1b2
change: document-search
parent: none
goal: Find and replace documents through the existing editor write gate
stage: rework
status: active
updated_at: 2026-12-15
next: execute current issue #123 through rework-spec
interruption: none
---

## Pointers

- change_dir: changes/document-search
- explore_commit: abc1234
- spec_ticket: (none)
- triage_record: progress/vibe/document-search-a1b2/triage-record.md

## History

- 2026-12-15 init: stage=tickets status=active
- 2026-12-15 stage tickets -> implement (user-approved); note: published graph approved
- 2026-12-15 stage implement -> rework (user-approved); note: initial PR pushed
```

Fields:

- `effort`: immutable generated ID; matches `progress/vibe/<effort-id>/`.
- `change`: current change directory base name; the one mutable pointer for this effort. Commands with `--change <change>` resolve the owning effort from this field, so the user never needs to remember the generated ID; `--effort <effort-id>` is an optional disambiguator.
- `parent`: parent effort ID when the change is a split successor, otherwise `none`.
- `goal`: one-line outcome; never a copy of spec text.
- `stage`: `explore | propose | tickets | implement | rework | integrating | retro | done`. Legacy `after-merged` state is normalized to `integrating` when read.
- `status`: one of:
  - `active` — normal running state;
  - `paused` — deliberately stopped, resumable at the recorded `next` action;
  - `interrupted` — stopped mid-stage with a reason; resume through the current stage reference;
  - `blocked` — waiting on a dependency, user decision, or external condition named in `next`;
  - `done` — workflow closed after an explicit retro confirmation; eligible for `prune`.

Every stage change requires explicit user approval: pass `--confirm-transition` only after the user approves, and use `--confirm-done` for `retro → done`. History records the approval as `(user-approved)` or `(user-confirmed)`; the script refuses unconfirmed stage changes.
- `updated_at`: local calendar date.
- `next`: the concrete next action and current stage reference.
- `interruption`: current interruption reason, or `none`; a reason is recorded in history when it is set.
- Pointers: paths, SHAs, ticket/PR numbers, worktree/branch names. Update keys as they appear; keep them as pointers rather than copies. For `implement` and `rework`, point to the spec coordination ticket, integration worktree/branch, and progress record; do not copy ticket frontier or review state here.

History keeps the most recent 20 entries; older entries are trimmed with an omitted-count marker. `state.md` describes effort scheduling and pointers. When a durable requirement or proof fact exists in a spec file, ticket comment, PR, or verifier document, point at it from `state.md`; do not duplicate its content. During `implement` and `rework`, implementation and review progress lives in tickets and project home `progress/vibe/<effort-id>/orchestration/progress.md` (local process record), not in Vibe Mode state. Rework candidate intake and dispositions live in the separate `triage-record.md`, leaving `state.md` semantics unchanged.

## Rework triage record

The ledger is `progress/vibe/<effort-id>/triage-record.md`; `state.md` carries only its `triage_record` pointer. The Rework reference batch-registers raw requirements and existing triage issues as pending candidates, then judges them one at a time while independent current candidates run their own implementation loops:

```bash
vibe_state.py triage-intake --change <change> \
  [--requirement "<one-sentence requirement>" ...] [--issue <number> ...]
vibe_state.py triage-record --change <change> --id <candidate-id> \
  --disposition <current|deferred|wontfix> [--issue <number>] \
  [--blocked-by <c2,c3|none>] [--summary "<refined one-sentence summary>"]
vibe_state.py triage-update --change <change> --id <candidate-id> \
  [--disposition <current|deferred|wontfix>] [--issue <number>] \
  [--blocked-by <c2,c3|none>] [--summary "<refined one-sentence summary>"]
vibe_state.py triage-list --change <change> \
  [--disposition pending|current|deferred|wontfix]
vibe_state.py triage-export --change <change> [--id <candidate-id>]
```

Record shape:

```text
- pending | c1 | none | none | newly registered requirement
- current | c2 | #442 | none | existing issue selected for current work
- current | c3 | #500 | c2 | current work blocked by candidate c2
- deferred | c4 | none | none | unfiled requirement preserved for later
- wontfix | c5 | none | none | unfiled rejected requirement
```

Fields are disposition, stable candidate ID, optional issue, candidate-ID `blocked_by`, and one-sentence summary. Intake assigns IDs `c1`, `c2`, ... and starts every new candidate as `pending`. Repeating an existing issue or identical unfiled summary returns the existing candidate instead of duplicating it.

- Creation and revision are separate commands. `triage-record` writes a pending candidate's first outcome and refuses an already decided one; `triage-update` revises a decided candidate's issue, `blocked_by`, summary, or disposition and refuses a pending one or an empty change. Leaving `current` clears `blocked_by`.
- Issue links are optional for every disposition. An existing issue is preserved automatically; an unfiled current requirement receives its issue link after the decision through `triage-update --id <id> --issue <number>`.
- Only current candidates carry `blocked_by`. The script rejects unknown blockers, self-dependencies, cycles, and dependencies on deferred/wontfix candidates. Pending or unfiled blockers are recorded but do not become executable until they are filed, current, and merged.
- `triage-export` prints the ledger as provider-neutral JSON: per candidate its disposition, issue, summary, and each blocker's filed issue. The repository's blocker-sync script decides by type from that export: only filed current candidates get a ticket `## Blocked by` section, and only once every blocker is filed. Unfiled requirements and non-current candidates keep their dependencies in this ledger alone.
- Only filed current issues enter `rework-spec`, and each starts as soon as its own dependencies have green Merge verification. One candidate's implementation never creates a barrier for another candidate's triage. Deferred and wontfix candidates need no ticket.
- `triage-intake`, `triage-record`, and `triage-update` are available only in stage `rework`; `triage-list` and `triage-export` remain readable in later stages. Every ledger write uses an effort-local file lock plus atomic replacement so parallel small loops cannot allocate duplicate IDs or overwrite each other.
- Unknown candidate IDs, duplicate issue links, and invalid issue numbers are refused. The summary is one line of at most 240 characters without `|`; duplicate candidate/issue IDs and malformed records fail parsing.
- The `triage` skill owns only single-candidate evaluation and any existing issue's triage record; `rework-spec` owns each filed current candidate's TDD, fresh review, serial merge, and merged-tree proof.

## Change lookup and authorization

`--change <change>` resolves the single effort whose `change` pointer matches. The pointer matches either an active `changes/<change>` directory or an archived `changes/archive/YYYY-MM-DD-<change>` directory, so the archive → retro path stays reachable without changing the pointer to an archive path.

- No matching effort: the script fails and reports that creating one requires explicit user authorization to run `init`. It never creates an effort implicitly.
- Multiple matching efforts: the script reports the ambiguity; use `--effort <effort-id>`.
- A change pointer absent from active and archived changes is reported as an error.
- New efforts, split successors, and re-entry after discarding state all require the user to authorize `init --change <change>`.

## Initialization rule

Only track a change that exists and is committed in `HEAD`; there is no pre-change state. Unfinished or abandoned exploration before a change is created has no Vibe Mode state. Wayfinder runs outside Vibe Mode and is not tracked here: recommending or choosing it exits Vibe Mode without creating state, and re-entry requires a committed change plus explicit `init`.

`init --change <change>` generates the immutable effort ID from the change name plus a short random suffix, records the initial `change` pointer, and rejects a change that another effort already tracks. When a later session needs to re-enter `explore` or `propose` for an already tracked change, keep the same effort and append a transition to history instead of creating another state.

## Splits and renames

Each effort handles one change. A split produces dependent changes; keep the current effort for its existing change and initialize each successor as a child effort only after its change is committed:

```bash
vibe_state.py init --change <successor> --stage explore --parent <parent-change-or-effort>
```

The child effort records the parent effort ID, starts with fresh lessons/retro, and tracks only its own change. Dependencies between slices stay in each proposal's `Change dependencies:` declaration.

When `spec-propose` renames a tracked change directory, update the pointer with `vibe_state.py rename --old <old> --new <new>`; the state directory, lessons ledger, and retro candidates stay in place. The new change directory must exist, and no other effort may already point to it.

## Dependency declaration

The dependency frontier is derived from each active change's `changes/<change>/proposal.md`. In the `## Dependencies` section, declare change names in a single machine-readable line:

```markdown
## Dependencies

Change dependencies: `document-navigation`, `document-tabs`

- Prose notes explaining the dependency...
```

Use `Change dependencies: none` when there are no change prerequisites. Keep prose notes below the line; backticked non-change terms belong in the notes, not in the `Change dependencies:` line.

`vibe_state.py status` reads active changes and archived change names (`archive/YYYY-MM-DD-<name>`), maps each tracked effort by its `change` pointer, and reports:

- active change dependency → unresolved blocker;
- archived dependency → delivered and satisfied;
- unknown name → reported error;
- cycles → reported error.

It prints tracked efforts with their change names and effort IDs, the frontier, blocked changes, errors, and a recommendation. `status` exits nonzero when the graph or state pointers have errors. Run it before choosing a new change or resuming a session.

## Cleanup

State, the triage ledger, and lessons are local workflow records; cleaning them never removes Git, ticket, PR, or archive records.

- `vibe_state.py prune` removes every effort whose `stage` is `done`. Run it after the post-archive retro closes the workflow or when tidying completed workflows.
- `vibe_state.py remove --change <change>` removes one state directory only when `stage` is `done` and no pending lessons remain. Use `--force` for an abandoned workflow, a tracked explore switching to wayfinder, or to discard pending lessons deliberately; it prints the discarded lesson count. A discarded state can be recreated later only by an explicit new `init --change <change>`.
- `vibe_state.py rename --old <old> --new <new>` updates a tracked change pointer when `spec-propose` renames the change directory; it does not move the state directory or its lesson/retro files, and records the rename in history.
- During `retro`, `vibe_state.py retro-add/list/resolve` records candidates and their `completed` or `rejected` dispositions. `done` is refused while any candidate is pending; after all are resolved, the user must explicitly confirm closing with `--confirm-done`.
- `progress/vibe/` is local workflow state, not handed off or retained by the `scratch` skill. Never copy it as product evidence; durable conclusions belong in tickets, PRs, specs, or verifier files.
