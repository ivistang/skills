---
name: spec-change
description: Mechanical change-document commands for the project home. Use when establishing or modifying a change (exploration, proposal, targets) or archiving a delivered change.
---

# Spec change

Mechanical commands for a change's full lifecycle in the project home: exploration records, design, proposal artifacts, sparse target specs, and archive. Callers own workflow judgment and approvals.

## Layout

Artifact templates: [design](templates/design.md), [exploration](templates/exploration.md), [proposal](templates/proposal.md), [tasks](templates/tasks.md), [spec index](templates/spec-index.md), [requirement](templates/requirement.md).

```text
specs/<capability>/
  spec.md                       # capability index: fixed `# Specification`, purpose, requirement links
  <requirement-slug>.md         # one complete requirement snapshot per file
changes/<change>/
  exploration/<question-slug>.md  # exploration records: baseline, evidence, unknowns, conclusions
  proposal.md                   # scope, capabilities, retired capabilities, source issue
  design.md                     # decisions, optional module map, risks/tradeoffs
  tasks.md                      # numbered planning list
  specs/<capability>/
    <requirement-slug>.md       # only changed or added requirement files
    spec.md                     # only when the purpose, requirement list, or order changes
  tickets/        # local tickets
changes/archive/YYYY-MM-DD-<change>/  # immutable archived changes
  spec-delta.md                 # generated delta status: added/modified/removed requirements, index changes, retirements
  tickets/       # local tickets archived with the change
```

## Principles

- **Commands only.** The script validates, scaffolds, reconciles, and commits change documents; callers decide when a route runs and whether its result is accepted.
- **Project home root.** Commands locate the project home by searching upward for `.vibe/config.toml`; every command validates the root before touching files.
- **Git is the record.** Commits stage only owned paths, refuse unrelated staged files, leave unrelated work untouched, and print the HEAD and status readback.
- **Validate before commit.** Check and validation commands report errors; commit commands revalidate and refuse stale or conflicted targets unless explicitly accepted.
- **Complete snapshots.** Target requirement files are complete snapshots; capability index links define the requirement list, and omitting a link removes the requirement.

## Routes

Establish or modify a change: [reference/propose.md](reference/propose.md).
Archive a delivered change: [reference/archive.md](reference/archive.md).
Command map, options, exit codes, and detailed behavior: [reference/commands.md](reference/commands.md).
