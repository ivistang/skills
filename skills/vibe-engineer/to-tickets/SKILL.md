---
name: to-tickets
description: Break a spec change, plan, spec, issue, or the current conversation into an approved provider-neutral plan of tracer-bullet tickets with blocking edges, using issue-tracker rules and handing publication to the caller or repository hook.
---

# To Tickets

Break the approved work into **tickets**: tracer-bullet vertical slices, each declaring the tickets that **block** it.

Read the `issue-tracker` skill before drafting labels or the ticket graph. It owns label semantics, the logical coordination/implementation graph, the generic ticket plan contract, and publication invariants. This skill ends by handing the approved plan to the caller or repository publication hook; the configured provider integration publishes and verifies it.

## Operating principles

- **Sequence verifiable units.** Every ticket ends at a checkable state and fits one fresh context; order tickets by real blocking edges so each frontier unit can be completed and verified before the next.
- **Laziness protocol.** Create only concrete build tickets the approved work needs; no speculative, duplicate, or gate-only tickets.
- **Filing is a commitment.** A published ticket enters the full loop — implementation, review, PR, merge. When filing ad hoc outside an approved graph (triage dispositions, in-flight feedback), state that obligation to the user at filing time; a lightweight memo belongs in the triage queue or the conversation record, not in a ticket.
- **Minimize reader load.** Ticket bodies state observable behavior and acceptance criteria; point to the linked change and ticket graph instead of restating spec text, layers, or file lists.

## Process

### 1. Identify the source and gather context

Support all of these sources; a spec change is an optional input, not a prerequisite:

- **Spec change**: read project home `changes/<name>/` directly: its proposal, design, numbered tasks, every target requirement file, and any capability index. Use the target specs and design as the contract and the tasks as a decomposition aid, not as a mandatory one-task-per-ticket mapping. Treat a requirement omitted from a changed capability index as a deletion that needs a ticket, and every entry under `## Retired capabilities` in `proposal.md` as work that needs a retirement outcome.
- **Existing issue**: fetch its full body and comments. If it links a spec change, read that change too; the change holds the requirements and design contract, while the issue holds tracker history and execution context. Surface any conflict for a user decision before drafting tickets.
- **Plan, spec, or current conversation without a spec change**: use that material directly. This includes legacy issues created before the spec workflow. Keep the workflow ticket-led and do not require a retroactive spec change.

Refuse a spec change whose `design.md` has leading YAML frontmatter with `draft: true`; send it back to `spec-propose` for formalization (remove the marker, add numbered tasks, and validate). Work from what is already in context when it is sufficient, and fetch every explicitly named source in full.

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

**Every ticket is a concrete build and ticket-review unit.** It delivers observable behavior and can be reviewed on its own. Never create a gate-only ticket that only runs checks, repeats a review, or verifies another ticket's work. A new requirement approved for the active implementation scope creates a new implementation ticket that cites the linked change in its `Spec change` section; a defect in already-approved work goes back to the existing ticket through rework, not a new fixed ticket.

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

End when the user approves the breakdown.

### 4. Produce and hand off the generic ticket plan

Write the approved breakdown as `<plan.toml>` using the `issue-tracker` skill's **Generic ticket plan** contract. The plan describes one new **`spec` coordination ticket** as the standard entry point for `implement-spec` and the parent of every **`impl` implementation ticket**.

- Set category and state values from the tracker-owned vocabulary, using overrides only where an individual ticket differs.
- Give every implementation ticket a stable plan-local `key`; express every dependency through `blocked_by` keys. Keys are not provisional tracker identifiers, and list position is not identity.
- Keep graph relationships in the plan rather than encoding parent, blocker, or implementation-list markup in ticket bodies. The publication hook resolves stable tracker identifiers and chooses the native representation.
- Keep original source issues in the coordination ticket's `Source` section, not as its parent.
- For a source without a spec change, omit the `Spec change` section from the plan bodies rather than manufacturing a placeholder or creating a retroactive change.
- Do not close or resolve the new coordination ticket or any original source issue.

Before handoff, check that every ticket is a concrete build rather than a gate-only ticket, that `Spec change` appears only when a change exists and names the project home path (`changes/<change>`), and that no spec file was edited to record ticket identifiers.

Hand the plan and its contract source to the caller or repository publication hook. The hook owns provider selection, publication, graph verification, and the key-to-identifier mapping. Relay its publication result; after a partial failure, preserve the created tickets and report created mappings plus remaining keys rather than recreating them.

End when the user-approved plan satisfies the generic contract and has been handed off, any synchronous publication result has been relayed, and no spec file or tracking backlink was edited.

## Template

### Specification coordination ticket

<spec-ticket-template>

## Source

The original spec or issue reference, or a concise contract summary when the source was a plan or conversation.

## Spec change

The linked change name and project home path: `changes/<change>`. Include this section only when a change exists.

## Design direction

Include this section only when there is NO spec change — the spec ticket then carries the contract. When a spec change exists, the design direction lives in its `design.md` and the ticket points to the change; do not duplicate it here.

The coarse implementation direction and candidate module map — which packages/modules are likely involved, at module granularity, not code-level changes or file paths. This is the input each implementer's `tdd` source-footprint trace refines; the footprint emerges during implementation and is not enumerated here.

</spec-ticket-template>

### Implementation ticket

<issue-template>

## Spec change

The linked change name and project home path: `changes/<change>`. Include this section only when a change exists.

## What to build

The end-to-end behaviour this ticket makes work, from the user's perspective, not layer-by-layer implementation.

## Acceptance criteria

- [ ] Criterion 1
- [ ] Criterion 2

</issue-template>

Plan bodies carry only the substantive sections above. Parent, blocker, and implementation-list relationships stay in the plan's graph fields; the publication hook adds their native representation.

In either form, avoid specific file paths or code snippets: they go stale fast. Exception: if a prototype produced a snippet that encodes a decision more precisely than prose can (state machine, reducer, schema, type shape), inline it and note briefly that it came from a prototype. Trim to the decision-rich parts, not a working demo, just the important bits.
