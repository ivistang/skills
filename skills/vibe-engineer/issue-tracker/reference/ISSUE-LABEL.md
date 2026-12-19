# Issue labels

The issue tracker carries two label axes on one issue: a **type** axis for what the ticket is, and a **triage** axis for where it sits in the triage state machine. Workflow-owned label systems (for example `wayfinder:*`) are defined by their own skills and never enter this pool.

## Type labels

| Label | Meaning |
|---|---|
| `impl` | Implementation ticket: lands code, configuration, or docs changes with verifiable acceptance criteria. Every implementation ticket split out by `to-tickets` carries it. |
| `spec` | Spec ticket: describes a problem, approach, user stories, and implementation/testing decisions, or serves as the `to-tickets` spec pointer and ticket graph. Its type stays `spec` once the specification is complete. |

Type describes purpose, not readiness: a fully specified spec ticket still carries `spec`, and `spec + ready-for-agent` is a normal combination. Types live in labels; titles carry no type prefix.

## Triage labels

The label strings are the `triage` skill's role names.

| Label | Axis | Meaning |
|---|---|---|
| `bug` | category | Something is broken |
| `enhancement` | category | New feature or improvement |
| `needs-triage` | state | Maintainer needs to evaluate this issue |
| `needs-info` | state | Waiting on the reporter for more information |
| `ready-for-agent` | state | Fully specified, ready for an AFK agent |
| `ready-for-human` | state | Requires human implementation |
| `wontfix` | state | Will not be actioned |

Every triaged issue carries exactly one category and one state. Conflicting state labels are flagged to the maintainer for a ruling, never silently resolved. The `triage` skill owns the state machine; this file owns the label strings it applies.
