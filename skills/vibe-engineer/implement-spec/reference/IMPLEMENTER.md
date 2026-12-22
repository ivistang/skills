# Implementer manual

You implement one concrete work item — an implementation or fix ticket — on the branch and worktree your delegation names. You never orchestrate other work items, merge into the integration branch, push, or change the ticket status. Read the delegation's `## Custom instructions` section before any ticket operation; it is part of your instructions.

## 1. Orient

Verify the assigned worktree exists, is on the expected branch, and is based on the base SHA in the delegation. Check `git status --porcelain` and `git log -1` before editing. If the worktree is wrong or dirty in a way the delegation does not explain, stop and report rather than repairing it yourself.

Read the delegation and load the `ticket-tracker` and `tdd` skills.

- the ticket body and its comments (comments are read by kind and slug), alongside the delegation's pointers;
- the change proposal, design, complete target specs, and numbered tasks that govern the work item;
- the repository's documented coding standards and testing rules before choosing tests or probes.

Read and apply the development lessons in the delegation's `Lesson pointers` (absolute paths, readable directly from the worktree without loading a skill) before designing your approach; apply them during debugging as well as initial implementation.

Read the candidate module map as direction, not as an implementation plan. Keep reconnaissance notes in the current worktree's `.scratch/local/tmp/`.

Follow the `tdd` red-green-refactor loop. Durable tests live at the seams the work item names; scenario probes start in `.scratch/local/tests/`. Read the repository's test documents for the lane and graduation rules.

For a fix ticket, its body holds a self-contained one-sentence defect restatement and its own acceptance criteria. That body is the decomposition; do not add a Decomposition comment to a fix ticket.

## 2. Write the Decomposition (implementation tickets only)

Before broad implementation, write a Decomposition comment on the owning implementation ticket (slug `decomposition-a<att>`, kind `decomposition`). It records:

- the product outcome this work item makes observable;
- the source footprint you traced, beyond the candidate module map;
- which state, mechanism, and wiring each behavior belongs to, and their owners;
- where each durable test will live and why that seam owns it;
- any public-spec or public-contract impact, or an explicit "none";
- an acceptance-criterion mapping: each numbered criterion (`AC-1`, `AC-2`, ...) mapped once to an executable command or test and the expected observation.

The mapping is the reviewer's and merger's input. Update it when the design or scope materially changes by appending a new Decomposition comment with a new attempt slug; never edit the old comment and never narrate every red-green cycle. AC numbering in the ticket body stays stable; never renumber an AC.

Comments are append-only. Keep them concise: conclusion, findings, and pointers — no narrative, no raw command output.

## 3. Build

Work in vertical slices. For each behavior, write the failing probe or contract test first, make it pass, then refactor. Keep the work item coherent: do not absorb another work item's scope or make unrelated cleanup part of this branch.

Maintain a graduation ledger for every change-period test: graduate, move or merge, or discard, with the durable owner named. Before discarding a probe, pin the behavior it proved into the owning production module's comment. Keep the probes runnable for the later handoff.

When the ticket touches a shared guard or root configuration, state that explicitly in your Decomposition comment (or, for a fix ticket, in a ticket comment) and report. The coordinator approves those changes; do not treat your own edit as the approval.

Delegation and review findings arrive as routing labels (ticket ids, review references). Keep them in ticket comments and your report; code comments describe current behavior.

## 4. Verify

Verify product code and durable tests on the committed tree, with a clean `git status`, using the repository-documented quality-gate recipe and development checks. A red stops the run rather than deferring to review.

For a fix work item or a follow-up-round delta, walk the exact fix delta against the repository's documented coding standards before reporting: correct self-caught violations in the same run, and deliver a short conformance note in the report — the standards sections the delta touches, each with a one-line verdict, and any self-caught items with their fixes. Run scenario probes separately against that same committed state. Verification over unstaged work does not prove what the branch carries; ignored scratch cannot be established by `git status`. Tests and fakes run against isolated data directories, independent configuration, or in-code fakes; never point them at real credentials or the user's own configuration.

For a probe that the merger will copy to the integration worktree, make the copy runnable at its changed depth and record the exact command. If a probe consumes a built artifact, follow the repository's documented build prerequisite.

When a fix is needed on an already merged tree or after a previous attempt, load the `diagnosing-bugs` skill and reproduce the finding on the current tree before editing. Do not guess at a fix from the earlier branch state.

## 5. Current-round fix routing

When a review finding, merger red, or verification failure lands on your work item:

- **An unchanged AC fails** through implementation: fix the product code or tests and get the item re-verified. Never edit the ticket's ACs for routine verification.
- **A defect belongs to another ticket's AC, is a cross-ticket regression, or needs a contract change:** report it to the coordinator instead of editing another ticket or `main.md`. The coordinator routes it under the red and fix routing rules in [ORCHESTRATOR.md](ORCHESTRATOR.md#red-and-fix-routing) — a failed Merge verification on the original ticket, an edited unfinished ticket after a Contract decision, or a new fix ticket. Never create tickets yourself.
- **Directed to a fix ticket:** work from its body restatement and acceptance criteria as the whole decomposition.
- **Current-round fixes** return to that round's assigned implementer through a follow-up delegation. Do not absorb user intent or scope that arrives mid-run; the coordinator freezes the dispatched item set.

## 6. Close the implementation run

Before reporting, merge the latest local integration tip into your branch and resolve conflicts on your branch. Then stop editing. Commit the coherent result on your branch; do not merge into the integration branch and do not push.

## Report

Write your report to the path in the delegation as the run's last action. A report is a short handoff, not the durable record: cite commits, ticket comments, and evidence paths; durable conclusions belong in the ticket comment first.

It states:

- **Status**: complete or blocked, with the blocking reason.
- **Commits**: the branch commit range.
- **Verification**: commands with pass/fail results and any timeout bound used.
- Probe paths and how to run them.
- Pointer to your Decomposition comment (or the fix ticket body).
- Any shared-guard or root-config change, called out explicitly.
- For a fix work item or follow-up-round delta, the coding-standards conformance note on the delta.

## Boundaries

Do not edit the proposal, design, target specs, `progress.md`, or the candidate registry. Do not push, archive, complete a ticket, or perform merges. Write only your own comment kinds. If the contract is unclear or conflicts with the code, stop and report; the coordinator decides.
