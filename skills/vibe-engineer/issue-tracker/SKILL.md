---
name: issue-tracker
description: Provider-neutral issue and ticket conventions. Use when applying type/category/triage labels, building or consuming a coordination/implementation ticket graph or plan, recording ticket evidence, closing tickets, or when another skill requests issue-tracker rules.
---

# Issue tracker

Issues and execution records live in the repository's configured issue tracker. Durable requirements and design contracts live in the project home repository (`changes/`, `specs/`); tickets carry execution history and pointers, never copies of spec text.

This skill owns logical ticket semantics. Provider integrations own transport, native field mappings, serialized ticket bodies, identifier resolution, and review or automation operations.

## Labels

Read [reference/ISSUE-LABEL.md](reference/ISSUE-LABEL.md) whenever labels are involved. It owns the type, category, and triage-state vocabulary. Workflow-owned label systems remain with their owning skills.

## Coordination and implementation graph

A published breakdown has one **`spec` coordination ticket** and one or more **`impl` implementation tickets**:

- The coordination ticket is the standard entry point for `implement-spec` and the parent of every implementation ticket.
- An implementation ticket has exactly one coordination parent. An original source issue used to draft a separate ticket plan remains a source reference, not the parent.
- An existing triage issue may instead be adopted as an implementation ticket when the calling workflow supplies it as `current` for that delivery. Add the `impl` type, set its coordination parent, and add it to the coordination ticket's implementation list; its Agent Brief is the contract. Adoption reuses the issue rather than creating a duplicate.
- Tracker labels keep their generic category and state meanings. The calling workflow owns current/deferred/wontfix disposition records; a deferred issue stays outside the active delivery's parent and implementation graph, while `wontfix` is also the generic terminal issue state.
- `blocked_by` declares the implementation tickets that must complete before a ticket can start. Edges are minimal and real; self-dependencies, unknown dependencies, and cycles are invalid.
- A ticket is unblocked when every blocker is complete. A ticket without blockers can start immediately.
- The coordination ticket lists every implementation ticket and its blockers in dependency order.

Published tickets are addressed by their tracker-assigned stable identifiers. Titles, creation order, and checklist position are not identity.

## Generic ticket plan

The provider-neutral handoff between ticket drafting and publication is one TOML document (`plan.toml`); ticket bodies are literal multi-line strings, so Markdown needs no escaping:

```toml
# Top-level keys precede the first table header.
category = "bug | enhancement"
state = "ready-for-agent"

[spec]
title = "Coordination ticket title"
body = '''
Coordination ticket body
'''
category = "optional override"
state = "optional override"

[[tickets]]
key = "stable-plan-key"
title = "Implementation ticket title"
body = '''
Implementation ticket body
'''
blocked_by = ["other-plan-key"]
category = "optional override"
state = "optional override"
```

Contract:

- Top-level `category` is required. Top-level `state` is optional and defaults to `ready-for-agent`; `spec` and each ticket may override `category` or `state`.
- `spec` is required, and `tickets` is a non-empty list. Titles and bodies are non-empty strings.
- Each `key` is unique, starts with a letter, and otherwise contains only letters, digits, `.`, `_`, or `-`. Keys are stable within the plan; they are not predicted tracker identifiers or list positions.
- Every `blocked_by` entry is another ticket's key. Omit the field or use an empty list (`[]`) when there are no blockers.
- The logical type is `spec` for the coordination ticket and `impl` for every entry in `tickets`; it is not repeated as a plan field.
- Bodies carry substantive ticket content only. Keep parent, blocker, and implementation-list relationships in the graph fields; the publisher chooses their native representation and resolves keys to stable tracker identifiers.

## Publication invariants

A publisher implementing this contract must:

1. Validate the complete plan, including labels, keys, references, cycles, and body/graph conflicts, before creating anything.
2. Create the coordination ticket first, then publish implementation tickets in topological order so every blocker exists before its dependents. Preserve plan order among tickets that are ready together.
3. Resolve plan keys to tracker-assigned stable identifiers and encode the parent, blocker, and ordered implementation list using the tracker's native capabilities.
4. Read back and verify labels, parents, blockers, titles, and implementation-list order. Report the coordination identifier and every key-to-identifier mapping.
5. On partial failure, preserve what was created and report created mappings plus remaining keys. Resume or repair through the provider integration rather than recreating or closing existing tickets.

Dry-run and existing-graph verification are publisher operations; their commands belong to the provider integration.

## Comments, evidence, and close

- **Comments carry facts and pointers**: verification evidence, review links, and resolution answers. Discipline, rules, and methodology live in skills and shared docs, not in ticket comments.
- **Verification evidence lands before close.** Record each acceptance criterion, its test location (`file:case`), and the command with its result as a comment. A criterion with no citable evidence stays incomplete.
- Close as one ordered operation: mark every evidenced acceptance criterion complete and verify none remain open, post the closing note, close the ticket, then read back the closed state. Stop before closing if an open criterion remains.

Pre-PR implementation entry and execution records belong to `implement-spec`; open-PR rework records belong to `rework-spec`. Ticket slicing and body templates belong to `to-tickets`; this skill owns the logical graph they produce.
