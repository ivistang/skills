# Vibe Mode transitions

Vibe Mode maintains this state graph. The reference for the current stage owns its entry, skill invocations, and completion conditions.

```text
explore ⇄ propose ⇄ tickets → implement → rework → integrating → retro → done
```

Every stage change requires explicit user approval. Present the outcome and ask first; only after approval run `set --change <change> --stage <next> --confirm-transition`. For `retro → done`, use `--confirm-done`. The approval is recorded in `state.md` history, and the script refuses unconfirmed transitions.

## Pre-implement transitions

Before `implement`, stages are iterative. These transitions are allowed, including re-entering the same stage:

- `explore → explore`: refresh exploration or design on the existing change.
- `propose → propose`: revise the existing change through `spec-propose`.
- `explore ⇄ propose`: return when the question or design direction needs re-exploration; routine baseline refresh stays in `spec-propose`.
- `propose → tickets`: only after the change is formalized, numbered tasks exist, validation passes, and stale targets are reconciled.
- `tickets → propose`: breakdown exposes a missing, contradictory, or changed requirement/design contract.
- `tickets → implement`: only after explicit approval to start and a published, verified ticket graph.

Each transition or re-entry requires explicit approval and a recorded next step.

## Recording splits and renames

Change splitting is planned by `spec-propose`; Vibe Mode records scheduling state. Each effort handles one change. Keep the original effort and its change pointer for the existing slice, and initialize each successor only after its committed explore as a child effort:

```bash
vibe_state.py init --change <successor> --stage explore --parent <parent-change-or-effort>
```

Dependencies stay in each proposal's `Change dependencies:` declaration and drive the frontier; do not copy them into state. When a tracked change directory is renamed, run `vibe_state.py rename --old <old> --new <new>` to update its pointer; the state directory, lessons, and retro candidates stay in place. Remove a discarded state with `remove --force`. The implement lock is unchanged: after implementation starts, use the current stage's contract-drift flow and start later slices as dependent changes after the current slice archives.

## Implement lock and interruptions

Once `tickets → implement` happens, Vibe Mode never moves the change back to `explore`, `propose`, or `tickets`.

- `implement-spec` owns pre-PR contract drift; `rework-spec` owns it after the first PR push. New tickets and re-review stay inside the current stage.
- `implement → rework` requires the first pushed PR and a complete Rework handoff, including every inherited triage issue ID or an explicit empty handoff.
- `rework → integrating` requires no pending triage candidates, a filed implementation ticket and passing proof for every current candidate, and the user-confirmed merge.
- `integrating → retro` requires completed post-merge instructions, archive commit, retention, and cleanup.
- A session may stop in any active stage. Record:

  ```bash
  vibe_state.py set --change <change> --status interrupted --interrupt "<reason>"
  ```

  Leave implementation proof in tickets and project home `progress/vibe/<effort-id>/orchestration/progress.md`; keep the Rework pending intake, dispositions, and candidate blockers in `triage-record.md`, without mirroring per-ticket review state in `state.md`.
- Resume through the current stage reference with `--status active`. Unexpected contract drift follows the current stage's approved drift loop before work continues.

## Lesson interaction

Lesson hooks and guard actions never create or reverse a stage transition. A guard action that changes repository code is implementation work: route it through the current ticket/rework/PR while implementation is active, or through a new ticket/change when out of scope. Project-document candidates follow their owning flow, and skill improvements stay in separate skill maintenance.
