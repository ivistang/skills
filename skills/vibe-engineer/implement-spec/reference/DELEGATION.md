# Delegation conventions

A delegation is the full run-specific input for one agent run. Every implementer, ticket reviewer, merger, and final reviewer dispatch has one delegation file and one paired report file. [ORCHESTRATOR.md](ORCHESTRATOR.md#dispatch-instruction) holds the dispatch prompt template. The delegation, not the prompt, carries the scope and context.

## Pairing and naming

Run `orchestration.py delegate --role <role> --item <item>` from the integration worktree root; omit `--item` for a final reviewer. The script resolves the current round from Vibe Mode's `state.md`, allocates the next attempt for the role/item stem across every `orchestration-round-*/delegations` directory, generates the delegation skeleton, names its paired report path, and injects pair-specific role instructions from `.vibe/role-instructions/<repo-name>/` under `## Custom instructions`. It prints the delegation and report paths.

The current round's files live under project home `progress/vibe/<effort-id>/orchestration-round-<NN>/`:

| Role | Delegation path under the round directory | Report path under the round directory |
|---|---|---|
| `implementer` | `delegations/implementer-<item>-a<attempt>.md` | `reports/implementer-<item>-a<attempt>-report.md` |
| `merger` | `delegations/merger-<item>-a<attempt>.md` | `reports/merger-<item>-a<attempt>-report.md` |
| `ticket-reviewer` | `delegations/review-ticket-<item>-a<attempt>.md` | `reports/review-ticket-<item>-a<attempt>-report.md` |
| `final-reviewer` | `delegations/review-final-a<attempt>.md` | `reports/review-final-a<attempt>-report.md` |

Attempt numbers are never reused across rounds. A final reviewer takes no `--item`.

The skeleton carries the round, item, role manual path, progress path, report path, section headings, and Custom instructions. Fill every remaining section. A failed run retries from the same delegation file; a fresh attempt requires a new `delegate` call.

## Delegation contents

Each delegation carries pointers and run-specific content for one run; the role manual defines how the role uses them. Fill every section:

- **Item**: the ticket id for an implementation or fix work item; a final reviewer carries `round final review`. Use the ticket id, never a Gitea issue identifier.
- **Worktree and branch**: the absolute worktree path, branch, and repository for the run; the dispatch prompt repeats the worktree path.
- **Base and HEAD**: the exact base SHA and HEAD SHA for this run; for a final review, the review base and reviewed HEAD.
- **Contract pointers**: the change proposal, design, complete target specs, numbered tasks, and the ticket body with its numbered acceptance criteria (for a fix ticket, the body restatement and its own acceptance criteria). Name the specific ticket comments the role must read by kind and slug.
- **Lesson pointers**: relevant runbook lesson file paths under project-home `runbook/lessons/` (absolute paths, so worktree-bound roles can read them directly) and/or matching effort lesson IDs from `vibe_state.py lesson-list` for this work item, or `none`; the role reads those files or runs `lesson-list` directly without loading a skill.
- **Repository operations**: pointers to the repository's documented development, testing, coding-standards, commit, and merge rules for this run; the coordinator's shared-guard or root-config approval pointer when the run touches one.
- **Scope pointers**: the diff range, source areas, and acceptance criteria under this run.
- **Restated requirement**: for a fix ticket dispatch, the pointer to the ticket body's defect restatement; for an implementation ticket dispatch, the pointer to the approved ticket body.
- **Verification duties**: the repository-documented commands and lanes this role must run, as pointers to the project docs, plus any targeted check this run adds.
- **Completion criteria**: the checkable conditions that end the run.
- **Custom instructions**: the pair-specific instructions injected from `.vibe/role-instructions/<repo-name>/`; edit the matching role file there before dispatch to change them.

Delegations carry pointers only; do not copy tickets, comments, or `progress.md` into them. If a requirement or acceptance criterion changes, update or reconfirm the authoritative contract before changing the delegation.

## Role-specific additions

Beyond the shared fields, each role's delegation adds:

- **Implementer**: for a ticket that draws on an upstream capability, the version-verification source and the reuse boundary.
- **Ticket reviewer**: the Decomposition comment pointer for an implementation ticket, the acceptance-criterion mapping, and the probes or tests to inspect.
- **Merger**: the exact reviewed SHA, the merge target, and the scratch handoff categories (as defined by the `scratch` skill).
- **Final reviewer**: every affected ticket's Pre-merge review and Merge verification comments.

## Agent reuse

Within a round, review findings return to that round's assigned implementer(s) through a follow-up delegation carrying the exact findings and the current merged tree. Use a fresh implementer only when the assigned one is unavailable.

Later rounds use fresh subagents: dispatch a fresh implementer for every affected work item in every new round, a fresh reviewer for every formal ticket review including a fix re-review, and a fresh final reviewer for every formal final review. Supply a reviewer with only the work-item contract, previous findings, exact fix delta, and relevant ticket comments.

## Reports

Each delegation pairs with one report path; the role manual defines the report's required contents. The coordinator rejects a report missing any required part and retries through the original delegation, and confirms each report's durable conclusions reached the cited ticket record before treating the run as complete.
