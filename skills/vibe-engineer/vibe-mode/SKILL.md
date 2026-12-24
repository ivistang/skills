---
name: vibe-mode
description: Coordinate a repository's spec workflow across change, round-based implement, integrating, and retro stages.
disable-model-invocation: true
---

# Vibe Mode

Maintain one repository's spec workflow across sessions: state machine, session pickup, interruption records, and transition approval. Each stage has one reference listed below.

Stage references:

- `change`: [SPEC-INTERVIEW.md](reference/SPEC-INTERVIEW.md)
- `implement`: [IMPLEMENT.md](reference/IMPLEMENT.md)
- `integrating`: [INTEGRATING.md](reference/INTEGRATING.md)
- `retro`: [RETRO.md](reference/RETRO.md)
- `done`: terminal, no stage reference

Run script commands inside the project home or any of its descendants with `python3 -B <skill-base-dir>/scripts/...`, where `<skill-base-dir>` is the directory containing this skill's `SKILL.md`; scripts discover `.vibe/config.toml` upward and resolve project paths from its directory. Use `<command> --help` for flags. State lives at `progress/vibe/<effort-id>/` in the project home; see [reference/STATE.md](reference/STATE.md) and [reference/TRANSITIONS.md](reference/TRANSITIONS.md) for state and transitions. Lesson recording and runbook lessons follow [reference/LESSONS.md](reference/LESSONS.md).

## Session loop

The session loop repeats in every conversation; it is not the stage order. Stage gates, back edges, rounds, and the implement lock live in [reference/TRANSITIONS.md](reference/TRANSITIONS.md) and [reference/IMPLEMENT.md](reference/IMPLEMENT.md).

1. **Pick up a change.** Run `status`. Continue the single tracked change, use an explicitly named change, or choose from the dependency frontier when nothing is tracked. There is no state before the exploration commit: follow [reference/SPEC-INTERVIEW.md](reference/SPEC-INTERVIEW.md), and initialize tracking at stage `change` only after the change directory is committed and the user authorizes it. A tracked change revision stays in `change`. End when the active change and its current stage are named.
2. **Reconcile state with repository truth.** Run `show`, then read the pointers and authoritative artifacts the state names: Git status, project home `changes/<change>/` including local tickets in `changes/<change>/tickets/` (via `ticket-tracker show`), the candidate registry `progress/vibe/<effort-id>/candidates.md`, and project home `progress/` process records when present. Update stale fields with `set`. Git, specs, tickets, and the candidate registry are authoritative for their facts; Vibe scheduling records never override them. End when the reported stage, status, round, next action, interruption facts, and candidate records match reality.
3. **Brief before acting.** Report the goal, current stage and status, interruption reason if any, waiting event/reason if any, next action, pending user decision, and the relevant paths, ticket IDs, and any PR number. In `implement` or `retro`, include the `pending_lessons` count from `show`. For `implement`, read implementation progress from local tickets and project home `progress/vibe/<effort-id>/orchestration-round-<NN>/progress.md`; do not mirror that proof progress in `state.md`. During `implement`, report the round number and candidate status from `candidates.md` (`candidate-list`, one line per candidate), appending each `current` candidate's ticket status from `ticket-tracker show`; before dispatching any work in a round, present all candidate status first as [reference/IMPLEMENT.md](reference/IMPLEMENT.md) requires. End when the user can see where work stands without reading prior transcripts.
4. **Execute the current stage.** Read only the current stage's reference from the list above and follow its skill-loading entry and operations. Pass pointers and user decisions, not copied spec text. Respect every human gate of the loaded skills; Vibe Mode never approves on the user's behalf. End when the stage returns a result, a recorded candidate, a user gate, or a blocker.
5. **Record the outcome and hand off.** Use `set` to update stage, round, status, budget, waiting event/reason, next, pointers, and history. Ask for explicit user approval before every stage transition and record it with `--confirm-transition` (`--confirm-done` for `retro → done`); record a round only after its coordination ticket is published (`set --round <N>`). On interruption record `--status interrupted --interrupt "<reason>"`; on resume return to the current stage reference with `--status active --note "..."`. Before ending a session, write `next` and any blocker, then report the state path and pointers so the next session can resume from authoritative records alone. End when the state matches the outcome and the handoff is reported.

## Operating principles

- **Make operations idempotent.** Reconcile state against Git, local tickets, and the candidate registry at pickup, apply only differences, and assume a session may stop at any transition; writer scripts replace state files atomically.
- **Guard the context window.** Keep `state.md` as pointers and effort history, with candidates in `candidates.md`; read `status` and the default `show` projection, use `show --full` only for history auditing, and read only the current stage reference and authoritative artifacts instead of past transcripts or copied spec text.
- **Encode repeated friction in structure.** Repeated mechanical steps belong in scripts; repeated failure classes go into a check gate or standards section through the guard action, not into more reminders. Product judgment, slicing, and approvals stay with the user.
- **Keep one authoritative home.** One fact has one authoritative place; link to it instead of restating it.
- **Complete reversible mechanics; stop at human gates.** Reversible internal steps proceed and are reported; change consensus, design stability, round 0 breakdown and round scope confirmation, contract drift, merge confirmation, and archive delivery/acceptance stop for the user.

## Cross-cutting operations

These can occur during a stage and are not stages or session-loop steps:

- **Lesson recording.** When a failure class recurs or before repeating a known failure, consult the effort lessons (`lesson-list`) and runbook lessons (`lessons` QMD collection via `project-docs`, or `rg runbook/lessons/`), and record qualifying occurrences in the effort ledger with `vibe_state.py lesson-add` per [reference/LESSONS.md](reference/LESSONS.md). Recording never edits product code, check gates, standards sections, or runbook lessons and never changes the stage.
- **Guard action.** During `retro`, when the user selects a pending lesson or authorizes a structural retro candidate, route the rule into an existing check gate or standards section per `repo-verifier` (loaded by the retro stage reference), then resolve the lesson or candidate with its pointer. Repository edits follow the owning change and review flow.

## Guardrails

- State is a local scheduling pointer; requirements and proof live in Git, `changes/`, `specs/`, local tickets, PRs, and check outputs.
- Initialize state only with explicit user authorization (`init`) after the change directory is committed in `HEAD`; re-entry and split successors need the same authorization.
- Ask for explicit user approval at every human gate; never approve on the user's behalf.
- Keep commits local; push only at the round skill's coordinator push points, and let `spec-change archive` commit local ticket files.
- Keep skill edits separate from project changes and local ticket work.
