# Vibe Mode state

State is a local scheduling pointer kept in the project home at `progress/vibe/`, keyed by an immutable effort ID. Each effort owns exactly one mutable change pointer:

```text
<project-home>/progress/vibe/<effort-id>/
  state.md        # effort identity, change pointer, stage, round, status, pointers, history
  candidates.md   # candidate registry: intake, dispositions, exits, and blocked_by
  lessons.json    # effort lesson ledger managed by vibe_state.py lesson-* commands
  retro.json      # retro candidates with completed/rejected dispositions (retro stage)
  hooks.log       # webhook delivery log (last line reported by show/status)
```

Run script commands inside the project home or any descendant; `.vibe/config.toml` is discovered upward and all project paths resolve from its directory. State is local and never committed, and is never stored in a code worktree.

## `state.md`

`state.md` is the effort's local scheduling and recovery file. The script owns its frontmatter and history lines; agents add pointer lines through `set --pointer`. See [STATE-TEMPLATE.md](../templates/STATE-TEMPLATE.md) for the file shape and field comments.

State writes are authoritative. Only after a state write succeeds does `vibe_state.py` send the enabled webhook event for a recorded wait or interruption; failure never rolls back state and is logged in `progress/vibe/<effort-id>/hooks.log`. `show`/`status` report the last webhook log line. Events are `user-decision-required` (ticket-plan approval, contract decision, merge confirmation, or an execution or actual-main verification stop needing user action), `round-ready-for-review`, `implementation-interrupted`, and `post-merge-attention-required`. The payload carries a stable `event_id`, event, `occurred_at`, effort, change, repo, stage, round, recovery pointers, and relevant stage/HEAD/PR/interruption fields; it carries no code, spec, or comment bodies and no secrets. Retries are bounded; `vibe_state.py webhook --event <event> --dry-run` validates without network.

History saves the full effort history; entries are never trimmed. `status` prints the tracked summary (stage/round, status, budget, updated date, next, interruption, waiting event/reason, last webhook result) plus the dependency frontier, blocked changes, errors, and recommendation. Default `show` prints the recovery projection for one effort: stage, status, budget, next, interruption, waiting event/reason, pointers, the last few history entries, and the last webhook result. `show --full` prints the raw `state.md` including full history.

`state.md` describes effort scheduling and pointers. When a durable requirement or proof fact exists in a spec file, local ticket comment, PR, check output, or runbook lesson, point at it from `state.md`; do not duplicate its content. During `implement`, implementation and review progress lives in local tickets under `changes/<change>/tickets/` and project home `progress/vibe/<effort-id>/orchestration-round-<NN>/progress.md` (local process record); `state.md` keeps the `orchestration_record` pointer to the current round's file and does not mirror its contents. Candidate intake, dispositions, exits, and blockers live in the separate `candidates.md`, leaving `state.md` semantics unchanged.

## Candidate registry

The registry is `progress/vibe/<effort-id>/candidates.md`; `state.md` carries only its `candidates` pointer. Every item not executed immediately — an unexecuted implementation finding or new user feedback in a follow-up round — is first registered as a candidate, then disposed. Each candidate has one record under `## Candidates`:

```bash
vibe_state.py candidate-intake --change <change> \
  [--requirement "<one-line summary>" ...] [--issue <number> ...]
vibe_state.py candidate-record --change <change> --id <candidate-id> \
  --disposition <current|deferred|wontfix> [--category bug|enhancement] \
  [--summary "..."] [--evidence "..."] [--reason "..."] [--impact "..."] \
  [--exit-ticket <ticket-id> | --exit-issue <number> | --exit-idea <filename> | --exit-out-of-scope <path>] \
  [--blocked-by <c2,c3|none>]
vibe_state.py candidate-update --change <change> --id <candidate-id> \
  [--disposition <current|deferred|wontfix>] [--category bug|enhancement] \
  [--summary "..."] [--evidence "..."] [--reason "..."] [--impact "..."] \
  [--exit-ticket <ticket-id> | --exit-issue <number> | --exit-idea <filename> | --exit-out-of-scope <path>] \
  [--blocked-by <c2,c3|none>]
vibe_state.py candidate-list --change <change> \
  [--disposition pending|current|deferred|wontfix]
vibe_state.py candidate-export --change <change> [--id <candidate-id>]
```

Record shape (the script owns the format; field order is preserved):

```text
- id: c1
  disposition: pending
  category: none
  summary: <one-line summary, at most 240 characters>
  evidence: none
  reason: none
  impact: none
  exit: none
  blocked_by: none
```

Field values:

- `id`: stable candidate ID `c1`, `c2`, ...; new candidates take the next number.
- `disposition`: `pending | current | deferred | wontfix`.
- `category`: `none | bug | enhancement`.
- `summary`: one line, at most 240 characters.
- `evidence`, `reason`, `impact`: one-line pointer/text, or `none`; they record reproduction/evidence pointers, the reason not to execute now, and the future impact.
- `exit`: `none`, `ticket:<ticket-id>`, `issue:#<n>`, `idea:<filename>`, or `out-of-scope:<path>`.
- `blocked_by`: comma-separated candidate IDs or `none`.

Commands and rules:

- `candidate-intake`, `candidate-record`, and `candidate-update` are available only in stage `implement`. `candidate-list` and `candidate-export` are readable in any stage.
- `candidate-intake` registers each requirement or existing issue as `pending` with category `none`; a new candidate takes the next `c<N>` ID. Intake is idempotent: an identical requirement summary or an issue already recorded by `#<n>` evidence returns the existing candidate. `--issue <n>` creates or returns a candidate with summary `Issue #<n>` and evidence `#<n>`. Every write uses an effort-local `.candidates.lock` file lock plus atomic replacement so parallel loops cannot allocate duplicate IDs or lose updates.
- `candidate-record` writes a pending candidate's first outcome and requires `--disposition`; it refuses an already decided candidate. `candidate-update` revises a decided candidate, refuses a pending one, and requires at least one change option.
- Only `current` candidates may carry `blocked_by`. The script rejects unknown blockers, self-dependencies, cycles, and blockers that are `deferred` or `wontfix`. A `pending` blocker may be recorded but is not executable until it is current. Setting a candidate to a non-current disposition clears `blocked_by`; supplying a non-empty `blocked_by` for a non-current candidate is refused.
- Duplicate candidate IDs, unknown candidate IDs, out-of-order/malformed records, unknown fields, and invalid field values fail parsing or recording.
- `candidate-list` prints one line per candidate with ID, disposition, category, exit, blocked_by, and summary. `candidate-export` prints the records as JSON in registry order (fields as stored).
- Candidate disposition routes the exits: a deferred `bug` becomes a Gitea issue (`issue:#<n>`); a deferred `enhancement` becomes an idea file `notes/idea/YYYY-MM-DD-<slug>.md` (`idea:<filename>`); a refused `enhancement` goes to `out-of-scope/<path>` (`out-of-scope:<path>`); a refused `bug` closes its issue, or needs no exit when it has no issue. A `current` candidate records its exit ticket ID (`ticket:<ticket-id>`).
- A candidate is not durable. Every candidate has an exit; the exit is persistent and self-contained, so cleaning the registry does not affect reading, verifying, or closing the ticket, idea, issue, or out-of-scope record. Persistent artifacts never point back to candidate IDs; tickets, ideas, and issues do not record candidate IDs.
- Presentation requirement: after ticket publication and exit recording, and before dispatching any work in a follow-up round, the coordinator presents all candidates' status first, generated from the registry (one line per candidate via `candidate-list`). For each `current` candidate it also appends that ticket's status from `ticket-tracker show`; ticket status is never copied into the registry.
- Leaving `implement` (`implement → integrating`) is refused while any candidate is `pending`, any `deferred` candidate has exit `none`, or any `current` candidate has no `ticket:` exit. Every candidate at round close must be registered; the script checks the candidate gates on the transition.

## Change lookup and authorization

`--change <change>` resolves the single effort whose `change` pointer matches. The pointer matches either an active `changes/<change>` directory or an archived `changes/archive/YYYY-MM-DD-<change>` directory, so the archive → retro path stays reachable without changing the pointer to an archive path.

- No matching effort: the script fails and reports that creating one requires explicit user authorization to run `init`. It never creates an effort implicitly.
- Multiple matching efforts: the script reports the ambiguity; use `--effort <effort-id>`.
- A change pointer absent from active and archived changes is reported as an error.
- New efforts, split successors, and re-entry after discarding state all require the user to authorize `init --change <change>`.

## Initialization rule

Only track a change whose directory exists and is committed in `HEAD` through the exploration gate; unfinished or abandoned exploration has no Vibe Mode state. Wayfinder runs outside Vibe Mode and is not tracked here: recommending or choosing it exits Vibe Mode without creating state, and re-entry requires a committed change plus explicit `init`.

`init --change <change> --stage change` generates the immutable effort ID from the change name plus a short random suffix, records the initial `change` pointer, and rejects a change that another effort already tracks. It writes `max_parallel_agents` from the configured default budget (fallback 3); first entry into `implement` fills a missing legacy budget, and a default change never overrides an existing effort budget. It writes `round` as `0`, or accepts `--round <N>` for `--stage implement` (validated against the ticket store). When a later session needs to re-enter `change` for an already tracked change, keep the same effort and append a transition to history instead of creating another state.

## Splits and renames

Each effort handles one change. A split produces separate changes; keep the current effort for its existing change and initialize each successor as a child effort only after its change is committed:

```bash
vibe_state.py init --change <successor> --stage change --parent <parent-change-or-effort>
```

The child effort records the parent effort ID, starts with fresh lessons/retro, and tracks only its own change. Blocked-by relationships between slices stay in each proposal's `blocked_by` frontmatter.

When the change stage renames a tracked change directory (`spec-change rename`), update the pointer with `vibe_state.py rename --old <old> --new <new>`; the state directory, lessons ledger, and retro candidates stay in place. The new change directory must exist, and no other effort may already point to it.

## Dependency frontier

`vibe_state.py status` reads active changes and archived change names (`archive/YYYY-MM-DD-<name>`), maps each tracked effort by its `change` pointer, and reports:

- active `blocked_by` change → unresolved blocker;
- archived `blocked_by` change → delivered and satisfied;
- unknown name → reported error;
- cycles → reported error.

It prints tracked efforts with their change names, effort IDs, stage (and round during `implement`), and status, the frontier, blocked changes, errors, and a recommendation. `status` exits nonzero when the graph or state pointers have errors. Run it before choosing a new change or resuming a session.

## Cleanup

State, the candidate registry, and the lesson ledger are local workflow records; cleaning them never removes Git, local ticket, PR, archive, or runbook records.

- `vibe_state.py prune` removes every effort whose `stage` is `done`. Run it after the post-archive retro closes the workflow or when tidying completed workflows.
- `vibe_state.py remove --change <change>` removes one state directory only when `stage` is `done`. Use `--force` for an abandoned workflow, a tracked change switching to wayfinder, or to discard local state; remove deletes the effort's local lesson ledger with the state directory. A discarded state can be recreated later only by an explicit new `init --change <change>`.
- `vibe_state.py rename --old <old> --new <new>` updates a tracked change pointer when the change stage renames the change directory; it does not move the state directory or its lesson/retro files, and records the rename in history.
- During `retro`, `vibe_state.py retro-add/list/resolve` records candidates and their `completed` or `rejected` dispositions, and `vibe_state.py lesson-list/resolve` resolves pending lessons per [LESSONS.md](LESSONS.md). `set --stage done --confirm-done` refuses to close while any retro candidate or lesson for this effort is pending or while `lesson-runbook-check` fails; after all pass, the user must explicitly confirm closing.
- `progress/vibe/` is local workflow state, not handed off or retained by the `scratch` skill. Never copy it as product evidence; durable conclusions belong in tickets, PRs, specs, check outputs, or runbook lessons.
