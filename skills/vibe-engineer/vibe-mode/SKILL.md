---
name: vibe-mode
description: Coordinate multi-session spec work across explore, propose, tickets, implementation, rework, integrating (post-merge close and spec archive), and retro with project-home progress-backed effort state, a separate Rework triage-record ledger, dependency-aware frontier guidance, and bounded lesson hooks.
disable-model-invocation: true
---

# Vibe Mode

Maintain one repository's spec workflow across sessions. Vibe Mode owns the state machine, session pickup, interruption records, and transition approval. Each stage has one reference that directs skill invocation and any repository-specific operations; the invoked skills own their artifacts and gates.

| Stage | Read this reference |
|---|---|
| `explore` | [EXPLORE.md](reference/EXPLORE.md) |
| `propose` | [PROPOSE.md](reference/PROPOSE.md) |
| `tickets` | [TICKETS.md](reference/TICKETS.md) |
| `implement` | [IMPLEMENT.md](reference/IMPLEMENT.md) |
| `rework` | [REWORK.md](reference/REWORK.md) |
| `integrating` | [INTEGRATING.md](reference/INTEGRATING.md) |
| `retro` | [RETRO.md](reference/RETRO.md) |
| `done` | none — terminal |

`repo-verifier` is a guard-action destination for selected lessons and authorized retro candidates, not a stage. Skill maintenance uses `writing-for-agents` directly and never enters project tickets or changes.

Run script commands from the project home root. In the commands below, `<skill-base-dir>` is the directory containing this skill's `SKILL.md`.

```bash
python3 -I <skill-base-dir>/scripts/vibe_state.py status
python3 -I <skill-base-dir>/scripts/vibe_state.py show --change <change>
python3 -I <skill-base-dir>/scripts/vibe_state.py init --change <change> --stage <stage> [--parent <parent-change>] [--goal "..."] [--next "..."]
python3 -I <skill-base-dir>/scripts/vibe_state.py set --change <change> [--stage <stage> --confirm-transition] [--status <status>] [--next "..."] [--pointer key=value ...] [--note "..."]
python3 -I <skill-base-dir>/scripts/vibe_state.py triage-intake --change <change> [--requirement "<summary>" ...] [--issue <number> ...]
python3 -I <skill-base-dir>/scripts/vibe_state.py triage-record --change <change> --id <candidate-id> --disposition <current|deferred|wontfix> [--issue <number>] [--blocked-by <c2,c3|none>] [--summary "<refined summary>"]
python3 -I <skill-base-dir>/scripts/vibe_state.py triage-update --change <change> --id <candidate-id> [--disposition <current|deferred|wontfix>] [--issue <number>] [--blocked-by <c2,c3|none>] [--summary "<refined summary>"]
python3 -I <skill-base-dir>/scripts/vibe_state.py triage-list --change <change> [--disposition <pending|current|deferred|wontfix>]
python3 -I <skill-base-dir>/scripts/vibe_state.py triage-export --change <change> [--id <candidate-id>]
python3 -I <skill-base-dir>/scripts/vibe_state.py set --change <change> --status interrupted --interrupt "<reason>"
python3 -I <skill-base-dir>/scripts/vibe_state.py rename --old <old-change> --new <new-change>
python3 -I <skill-base-dir>/scripts/vibe_state.py retro-add --change <change> --title "<candidate>" --destination repo-verifier|project-docs|skill-maintenance [--evidence "..."]
python3 -I <skill-base-dir>/scripts/vibe_state.py retro-list --change <change>
python3 -I <skill-base-dir>/scripts/vibe_state.py retro-resolve --change <change> --id <n> --status completed|rejected --resolution "..."
python3 -I <skill-base-dir>/scripts/vibe_state.py prune
python3 -I <skill-base-dir>/scripts/vibe_state.py remove --change <change> [--force]
```

State lives in the project home root at `progress/vibe/<effort-id>/`; its format and dependency declaration are in [reference/STATE.md](reference/STATE.md). Each effort has an immutable ID and one mutable `change` pointer: commands with `--change <change>` resolve the owning effort, so you never need to remember the generated ID (`--effort <effort-id>` is an optional disambiguator). State is created only by an explicit, user-authorized `init` after the change is committed; there is no pre-change state. Every stage change requires explicit user approval: run `set --stage <next> --confirm-transition` only after the user approves, and close `retro → done` with `--confirm-done`; the script records the approval in history and refuses unconfirmed transitions. `prune` removes `done` states; `remove` requires a `done` state with no pending lessons unless `--force` discards them. Cleanup only deletes local scheduling pointers; Git, tickets, and archive records remain. Global transition rules are in [reference/TRANSITIONS.md](reference/TRANSITIONS.md). Lesson hooks, caps, and guard actions are in [reference/LESSONS.md](reference/LESSONS.md).

## Operating principles

- **Make operations idempotent.** Reconcile state against Git and tickets at pickup, apply only differences, and assume a session may stop at any transition; writer scripts replace state files atomically.
- **Guard the context window.** Keep `state.md` as pointers and bounded history, with the Rework candidate ledger in its separate `triage-record.md`; read only the current stage reference and authoritative artifacts rather than past transcripts or copied spec text.
- **Encode lessons in structure.** Repeated workflow friction or failure classes go into a script check, guard, or rule document through the guard action, not into more reminders.
- **Build the lever.** Repeated mechanical steps belong in scripts; product judgment, slicing, and approvals do not.
- **Minimize reader load.** One fact has one authoritative home; link to it instead of restating it.
- **Do not block on reversible mechanics; never bypass human gates.** Complete and report reversible internal steps, but stop for explore consensus, design stability, ticket approval, contract drift, merge confirmation, and archive delivery/acceptance.

## Session loop

The session loop is repeated in every conversation. It is not the stage order: stage gates, back edges, and the implement lock live in [reference/TRANSITIONS.md](reference/TRANSITIONS.md).

1. **Pick up a change.** Run `status`. Continue the single tracked change, use an explicitly named change, or choose from the dependency frontier when nothing is tracked. A pre-change exploration has no state: follow [reference/EXPLORE.md](reference/EXPLORE.md) and initialize tracking only after the change exists, is committed, and the user authorizes it. End when the active change and its current stage are named.
2. **Reconcile state with repository truth.** Run `show`, then read the pointers and authoritative artifacts the state names: Git status, project home `changes/<change>/`, the spec coordination ticket and implementation tickets, and project home `progress/` process records when present. Update stale fields with `set`. The separate `triage-record.md` is authoritative for candidate intake, dispositions, and blockers, while Git, tickets, and specs own their content and proof; never prefer Vibe scheduling records over those artifacts for their facts. End when the reported stage, status, next action, interruption facts, and triage records match reality.
3. **Brief before acting.** Report the goal, current stage and status, interruption reason if any, next action, pending user decision, and the relevant paths/ticket numbers. For `implement` and `rework`, read implementation progress from tickets and project home `progress/vibe/<effort-id>/orchestration/progress.md`; do not mirror that proof progress in `state.md`. During `rework`, report pending intake and current/deferred/wontfix outcomes from the separate `triage-record.md`. End when the user can see where work stands without reading prior transcripts.
4. **Execute the current stage.** Read only the current stage's reference from the table above and follow its skill invocations and repository-operation pointers. Pass pointers and user decisions, not copied spec text. Respect every human gate of the invoked skills; Vibe Mode never approves on the user's behalf. End when the stage returns a result, a recorded candidate, a user gate, or a blocker.
5. **Record the outcome and hand off.** Use `set` to update stage, status, next action, pointers, and history. Every stage change requires explicit user approval: ask first, then record it with `--confirm-transition` (or `--confirm-done` for `retro → done`); never advance a stage on your own. On interruption, record `--status interrupted --interrupt "<reason>"`; on resume, return to the current stage reference with `--status active --note "..."`. Before ending a session, write `next` and any blocker, then report the state path and pointers so the next session can resume from authoritative records alone. End when the state matches the outcome and the handoff is reported.

## Cross-cutting hooks

These can fire during any stage and are not stages or session-loop steps:

- **Lesson hook.** When a qualifying failure class appears, follow [reference/LESSONS.md](reference/LESSONS.md) and record it with `lesson-add`. It only records; it never edits product code or `verifier/` and never changes the stage.
- **Guard action.** When the user selects a pending lesson or authorizes a structural retro candidate, invoke `repo-verifier` to add or update a guard or rule document, then resolve the lesson or candidate with its pointer. Repository edits follow the owning change and review flow; skill edits stay in separate skill maintenance.

## Guardrails

- Own routing and scheduling only. Do not reimplement, edit, or shortcut another skill's artifacts or verification steps.
- State is a local scheduling pointer, with Rework candidates in the separate `triage-record.md`; neither is a durable requirement or proof record. Requirements and evidence live in Git (project home `changes/`/`specs/` and code repo), tickets, PRs, and verifier files.
- State is keyed by an immutable effort ID; the change is a mutable pointer. Resolve by `--change`; when no tracked effort exists, report it and ask the user to authorize `init` before creating state. Never auto-create an effort.
- Do not initialize state before a committed change exists. Wayfinder and other pre-change exploration run outside Vibe Mode and leave no effort state.
- Never move an `implement`, `rework`, or `integrating` change back to `explore`, `propose`, or `tickets`. Contract drift and new tickets stay inside the current stage's skills; acceptance-feedback fix rounds belong to `rework-spec`.
- Never auto-approve explore consensus, design stability, ticket breakdown, contract drift, merge confirmation, archive delivery/acceptance, or any stage transition. Stop and ask; only record an approved transition with `--confirm-transition` (or `--confirm-done` for `retro → done`).
- Never push; keep all commits local unless the invoked skill's own flow says otherwise.
- Lesson hooks record only rule-worthy, repeat-occurring failure classes and stay within the caps; guard actions and retro modifications are explicit and reviewable; never mix skill edits with project tickets or changes.
