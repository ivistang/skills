# Delegation conventions

A delegation is the full input for one agent run. Every implementer, ticket reviewer, merger, and final reviewer dispatch has its own delegation file and a paired report file. The subagent receives a short prompt containing only the delegation's absolute path; the delegation, not the prompt, carries the scope and context.

## Pairing and naming

Run `orchestration.py delegate --stage <implement|rework> --role <role> --item <item>` in the integration worktree. It allocates the next attempt across both stages and the legacy flat layout, creates the delegation skeleton, and names its paired report path. The shared progress remains at project home `progress/vibe/<effort-id>/orchestration/progress.md`; one-run artifacts use the owning stage (`progress/` is local process state ignored by the project home repo):

| Role | Delegation path under `progress/vibe/<effort-id>/orchestration/` | Report path under the same root |
|---|---|---|
| `implementer` | `<stage>/delegations/implementer-<item>-a<N>.md` | `<stage>/reports/implementer-<item>-a<N>-report.md` |
| `merger` | `<stage>/delegations/merger-<item>-a<N>.md` | `<stage>/reports/merger-<item>-a<N>-report.md` |
| `ticket-reviewer` | `<stage>/delegations/review-ticket-<item>-a<N>.md` | `<stage>/reports/review-ticket-<item>-a<N>-report.md` |
| `final-reviewer` | `<stage>/delegations/review-final-<kind>-a<N>.md` | `<stage>/reports/review-final-<kind>-a<N>-report.md` |

For a final reviewer, `<kind>` is `initial` or `cursor` in stage `implement`, and `incremental` in stage `rework`.

The script writes the stage and absolute paths for the role manual, shared `progress.md`, and the report into the skeleton. Fill every remaining field. A failed dispatch leaves the delegation in place for retry without reconstructing the long prompt.

## Required fields

Every delegation carries:

- **Stage and attempt**, plus the exact role manual path.
- **Item pointer**: the ticket number, change task, change-owned fix ID, or named work item; for a final review, its kind (`initial`, `incremental`, or `cursor`).
- **Contract pointers**: any linked change artifacts, complete target specs, ticket body or change-owned fix record, and the specific ticket comments the role must read.
- **Repository-operations pointer**: the repository document that selects the concrete issue-tracker/PR adapter and local implementation rules; use it for provider operations instead of embedding provider commands in this delegation.
- **Worktree and branch** for the run, with the exact base SHA and HEAD SHA.
- **Scope pointers** to the diff range, source areas, and acceptance criteria under this run, rather than pasted copies.
- **Restated requirement** for a Rework dispatch: one sentence naming the goal, problem, and expected effect, plus any user-supplied or user-confirmed implementation detail and the authoritative record pointer.
- **Verification duties**: the repository-documented commands and lanes this role must run, expressed as pointers to the project docs, plus any role-specific targeted check.
- **Completion criteria**: what must be true for the run to count as complete.
- **Paired report path** and the report minimums for this role.

Delegations carry run-specific content only. Point to specs, comments, and `progress.md`; do not copy them into the delegation. If a requirement or acceptance criterion changes, update or reconfirm the authoritative contract before changing the delegation. Finding IDs, ticket numbers, and review references are routing labels: they live in the delegation, ticket comments, and PR records — code comments describe current behavior and carry none of them.

## Role-specific minimums

- **Implementer**: ticket body or change-owned fix record and comments, base/HEAD, the branch to commit on, the change-period probe and graduation duties, and the Decomposition comment duty. For a ticket that draws on an upstream capability, the version-verification source and the reuse boundary. The implementer never pushes or merges.
- **Ticket reviewer**: the work-item build contract, the implementer HEAD diff, the Decomposition comment, the acceptance-criterion mapping, and the probes/tests to inspect. Name the exact diff range so the review covers this work item only.
- **Merger**: the exact reviewed SHA, the merge target, the coordinator's shared-guard/root-config approval pointer when applicable, the handoff categories, and the work item's acceptance criteria. The merger admits only the reviewed SHA.
- **Final reviewer**: the complete target specs and change design when a change is linked (otherwise the ticket set and approved contract), the overall diff range, every affected ticket and change-owned fix's Pre-merge review and Merge verification comments, the review kind (`initial`, `incremental`, or `cursor`), and the last passing final-reviewed SHA for an incremental review. For a cursor review also the milestone or phase name, base cursor SHA (or change base), tickets and merge evidence in the range, and the diff range.

## Reuse and freshness

Implement-stage same-ticket review fixes reuse the original implementer by default, through a follow-up delegation that carries the exact findings and the current merged tree. Use a fresh implementer only when the original is unavailable.

User-driven Rework dispatches a new rework implementer for every affected work item; it never resumes an implement-stage subagent. Within one Rework round, review findings return to that round's assigned implementer. Every formal ticket review uses a fresh reviewer, including a fix re-review. Supply the reviewer with only the work-item contract, previous findings, exact fix delta, and relevant comments; do not carry the implementer's whole evolving context into a new review.

The final reviewer is also fresh for each formal final review. Implement-stage findings return to the corresponding original implementers; Rework findings return to the current round's assigned rework implementers. A fresh final review then covers the delta.

## Verification duties

Delegations point to the repository's development and testing documents for the actual command set; they do not invent a parallel recipe. For every role:

- The implementer verifies its committed tree with the project-documented commands and keeps scenario probes under the worktree's scratch area.
- The ticket reviewer checks acceptance-criterion verifiability statically and runs only a minimal targeted check where evidence is high-risk and insufficient. It does not rerun the full acceptance suite.
- The merger runs the project-documented required gates and the ticket's targeted acceptance criteria and covering acceptance once on the merged tree, independently observing the results.
- The final reviewer uses the ticket proofs and merge evidence rather than re-running every ticket check; it may sample a high-risk acceptance path when the record is insufficient.

Probes copied from an implementation worktree to the integration worktree change depth. Follow the repository's scratch document for the handoff path and the import discipline that keeps the named copy runnable.

## Reports

Each role writes its report as the run's last action. A report is a short handoff, not the durable record: it cites commits, ticket comments, and evidence paths instead of restating them. Durable conclusions land in the ticket comment or PR first.

Required in every report:

- **Status**: complete or blocked, with the blocking reason.
- **Commits**: the branch commit range or the merge commit.
- **Verification**: commands with pass/fail results and any bounded timeout.

Role minimums:

- **Implementer**: probe paths and how to run them; pointer to its Decomposition comment; shared-guard or root-config changes called out explicitly; a fix or rework round adds a short coding-standards conformance note on the delta.
- **Ticket reviewer**: separate Standards and Spec verdicts, findings by severity, reviewed SHA, and the acceptance-criterion verification table.
- **Merger**: reviewed SHA, merge commit, per-criterion post-merge verdicts with evidence pointers, handoff categories, and unresolved reds.
- **Final reviewer**: requirement/scenario to work-item/commit/merge evidence matrix, cross-item findings, verdict, review kind/range, exact reviewed SHA, and durable Final review record pointer; a passing initial or incremental review names the new final-reviewed SHA, while a failed review leaves the previous baseline unchanged. For a cursor review also the milestone or phase, cursor base SHA, and reviewed/cursor SHA.

The coordinator rejects a dispatch whose report is missing or lacks these parts, retries through the original delegation, and before cleanup confirms each report's durable conclusions reached the cited ticket or PR record.

## Boundaries

No implementation, review, or merge role pushes a branch, creates or switches a PR, edits proposal or target specs, decides a contract, closes a ticket, or archives a change. Those are coordinator or user operations. The coordinator owns `progress.md`; subagents never write it.
