# Ticket planning

Break an approved spec change or a round's approved scope into an approved ticket plan with blocking edges. Application is handed to the caller or repository hook; vibe-mode's implement stage applies locally with `apply-plan`.

## Operating principles

- **Sequence verifiable units.** Every ticket ends at a checkable state and fits one fresh context; order tickets by real blocking edges so each frontier unit can be completed and verified before the next.
- **Laziness protocol.** Create only concrete build tickets the approved work needs; no speculative, duplicate, or gate-only tickets.
- **Filing is a commitment.** A published ticket enters the full proof loop — implementation, review, merge verification. Tickets come only from an approved change (or a round's approved scope); ad-hoc filing is not part of planning. In-flight feedback and findings become candidates for disposition or a later round.
- **Minimize reader load.** Ticket bodies state observable behavior and acceptance criteria; point to the linked change and ticket graph instead of restating spec text, layers, or file lists.

## Process

### 1. Identify the source and gather context

A formalized spec change is required. Read project home `changes/<name>/` directly: its proposal, design, numbered tasks, every target requirement file, and any capability index. Use the target specs and design as the contract and the tasks as a decomposition aid, not as a mandatory one-task-per-ticket mapping. Treat a requirement omitted from a changed capability index as a deletion that needs a ticket, and every entry under `## Retired capabilities` in `proposal.md` as work that needs a retirement outcome.

A bug issue adopted as the change source is recorded in `proposal.md`'s `Source:` line; it does not become a ticket directly. Tickets derive only from the approved change.

For a follow-up round, the change is still the contract, and the caller supplies the round's approved scope and feedback as additional scope input.

Refuse a spec change whose `design.md` has leading YAML frontmatter with `draft: true`; send it back to the vibe-mode `change` stage (`spec-change` propose route) for formalization (remove the marker, add numbered tasks, and validate). Work from what is already in context when it is sufficient, and fetch every explicitly named source in full.

When the source leaves the current codebase state or slice boundaries unclear, explore the codebase. Ticket titles and descriptions should use the project's domain glossary vocabulary, and respect ADRs in the area you're touching. Look for opportunities to prefactor the code to make the implementation easier. "Make the change easy, then make the easy change."

End when you can name the contract source, the in-scope requirements including deletions and retirements, every ticket or work item, and any conflict that needs a user decision.

### 2. Draft vertical slices

Break the work into **tracer bullet** tickets.

<vertical-slice-rules>

- Each slice cuts a narrow but COMPLETE path through every layer (schema, API, UI, tests): vertical, NOT a horizontal slice of one layer
- A completed slice is demoable or verifiable on its own
- Each slice is sized to fit in a single fresh context window
- Any prefactoring should be done first

</vertical-slice-rules>

Give each ticket its **blocking edges**: the other tickets that must complete before it can start. A ticket with no blockers can start immediately.

When the source has spec tasks, account for every in-scope task in the draft. Regroup or split tasks when that produces better vertical slices.

**Wide refactors are the exception to vertical slicing.** A **wide refactor** is one mechanical change (rename a column, retype a shared symbol) whose **blast radius** fans across the whole codebase, so a single edit breaks thousands of call sites at once and no vertical slice can land green. Don't force it into a tracer bullet; sequence it as **expand–contract**. First expand: add the new form beside the old so nothing breaks. Then migrate the call sites over in batches sized by blast radius (per package, per directory), each batch its own ticket blocked by the expand, keeping CI green batch to batch because the old form still exists. Finally contract: delete the old form once no caller remains, in a ticket blocked by every migrate batch. When even the batches can't stay green alone, keep the sequence and let them share an integration branch; final verification belongs to a concrete contract build's acceptance criteria or to `implement-spec`'s orchestration, never to a standalone integrate-and-verify ticket.

**Every ticket is a concrete build and ticket-review unit.** It delivers observable behavior and can be reviewed on its own. Never create a gate-only ticket that only runs checks, repeats a review, or verifies another ticket's work. A new requirement approved for active implementation scope creates a new implementation ticket in a later round's plan (or, inside the same round before dispatch, via `new --type implementation`); a defect in already-approved work goes back to the existing ticket through a failed merge-verification or a fix ticket, not a new fixed implementation ticket.

When the source contains a feature or route retirement, or a formal surface replacing an old driver page, the breakdown carries one explicit retirement close-out criterion stating what is retired or what replaces it — a retirement is a step with its own acceptance criterion, not a side effect.

End when every in-scope task, deletion, and retirement is covered, each ticket is a demonstrable vertical slice with its acceptance criteria, and every blocking edge is minimal and real.

### 3. Quiz the user

Present the proposed breakdown as a numbered list. For each ticket, show:

- **Title**: short descriptive name
- **Blocked by**: which other tickets (if any) must complete first
- **What it delivers**: the end-to-end behaviour this ticket makes work

Ask the user:

- Does the granularity feel right? (too coarse / too fine)
- Are the blocking edges correct: does each ticket only depend on tickets that genuinely gate it?
- Should any tickets be merged or split further?

This approval is also the confirmation step for a follow-up round. End when the user approves the breakdown.

### 4. Produce and hand off the ticket plan

Write the approved breakdown as `<plan.toml>` following the contract comments in [templates/plan.toml](../templates/plan.toml). The plan describes one new **`spec--implement-<N>` coordination ticket** as the round's entry point for `implement-spec` and the parent of every **`impl--<NN>-<slug>` implementation ticket**.

- Local tickets carry no labels, category, or source; do not add those fields to the plan or to ticket bodies. `status` is managed by the ticket store, not plan fields.
- Give every implementation ticket a stable plan-local `key`; express every dependency through `blocked_by` keys. Keys are not ticket IDs, and list position is not identity.
- Keep graph relationships in the plan rather than encoding parent, blocker, or implementation-list markup in ticket bodies. `apply-plan` writes `status`, `parent`, `created`, and `blocked_by` into ticket frontmatter on publication.
- Keep change provenance in `proposal.md`'s `Source:` line, not in tickets.
- Ticket bodies are self-contained contracts: a reader understands the ticket without the candidate registry or a source issue, and bodies never mention candidate IDs.
- Coordination and implementation body sections follow the ticket templates: `## Scope` and `## Notes` for coordination; `## What to build` and `## Acceptance criteria` for implementation, with numbered `- AC-1 ...` criteria and never checkboxes.
- Do not close or withdraw the coordination ticket or the change's source issue; Vibe Mode's `integrating` stage closes the source issue after archive based on `proposal.md`'s `Source:`.

Before handoff, check that every ticket is a concrete build rather than a gate-only ticket and that no spec file was edited to record ticket identifiers.

Hand the plan and its contract source to the caller or repository hook. The hook owns plan application, graph verification, and readback; vibe-mode's implement stage applies locally with `apply-plan`. Relay its application result; after a partial failure, preserve the created tickets and report created mappings plus remaining keys rather than recreating them.

Keep ticket bodies free of specific file paths and code snippets: they go stale fast. Exception: if a prototype produced a snippet that encodes a decision more precisely than prose can (state machine, reducer, schema, type shape), inline it and note briefly that it came from a prototype. Trim to the decision-rich parts, not a working demo, just the important bits.

End when the user-approved plan satisfies the plan contract and has been handed off, any synchronous publication result has been relayed, and no spec file or tracking backlink was edited.
