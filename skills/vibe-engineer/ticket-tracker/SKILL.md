---
name: ticket-tracker
description: Local execution tickets under changes/<change>/tickets/. Use when planning an approved ticket breakdown, reading or writing local tickets, locating a ticket file, applying a ticket plan, or inspecting the ticket graph or frontier.
---

# Ticket tracker

An **issue** is a Gitea tracker entry. A **ticket** is a local execution unit under `changes/<change>/tickets/` in the project home. Ticket bodies are self-contained; candidates live in the effort's candidate registry. `issue-triage` owns Gitea labels and issue workflow, `implement-spec` owns round execution, and `gitea-cli` owns Gitea transport.

Resolve `<skill-dir>` as the absolute directory containing this `SKILL.md`. Run commands from the project home root with `python3 -B <skill-dir>/scripts/ticket_tracker.py`. Read-only commands resolve `--change` to active `changes/<name>` or archived `changes/archive/<date>-<name>` (pass the full dated directory name); write commands modify active changes only. Script write commands take an exclusive lock on `<git-dir>/ticket-tracker.lock` and write atomically. Ticket files stay uncommitted until `spec-change archive` commits them with the archive.

Break an approved change or round scope into a ticket plan: [reference/planning.md](reference/planning.md).

## Layout and ticket types

Active layout: one directory per ticket with `main.md` and zero or more `comment-<slug>.md` files. Compacted (archive) layout: one `<ticket-id>.md` per ticket, containing the output of `show <ticket-id> --full`; `spec-change archive` compacts active tickets into this layout.

```text
changes/<change>/tickets/
  spec--implement-0/
    main.md
    comment-coordination-record.md
  impl--01-search-hit-block/
    main.md
    comment-decomposition-a1.md
    comment-pre-merge-review-a1.md
```

Ticket types are directory prefixes, not labels:

| Prefix | Kind | Role |
|---|---|---|
| `spec--implement-<N>` | coordination | Round N (N ≥ 0) entry ticket; N 0 is the change scope, later rounds record approved scope and the round's ticket graph. |
| `impl--<NN>-<slug>` | implementation | One approved slice of the change. |
| `fix--<NN>-<slug>` | fix | Self-contained repair that makes implementation match the current change contract: regressions, cross-ticket defects, or completed-ticket adjustments. |

`NN` is zero-padded to at least two digits and increments independently per prefix within a change. Slugs are lowercase kebab: `[a-z0-9]+(?:-[a-z0-9]+)*`.

`main.md` frontmatter fields: `title`, `status`, `blocked_by`, `parent` (implementation and fix tickets only), `created`. Scripts write these fields; direct edits preserve them. `blocked_by` is a YAML list (`blocked_by: []` when empty, `- <ticket-id>` entries when non-empty) and the sole authority for dependencies.

Ticket templates: [coordination](templates/coordination-ticket.md), [implementation](templates/implementation-ticket.md), [fix](templates/fix-ticket.md). Fix tickets open with a one-sentence defect restatement and have no Decomposition. Acceptance criteria are numbered `AC-1`, `AC-2`, …; numbering stays stable as criteria change, additions take the next number, and replaced or cancelled criteria are explained in a `contract-decision` comment.

## Status and direct edits

Ticket state is explicit in `main.md` frontmatter; edit `main.md` directly to change a ticket body or `status`, preserving its frontmatter fields and body sections:

- **`open`**: active ticket.
- **`closed`**: completed ticket; its contract is not edited.
- **`withdrawn`**: terminal for dependencies and frontier; withdrawn tickets cannot be edited or commented.

The **frontier** lists open implementation and fix tickets whose blockers are all closed or withdrawn. Scripts own storage and validation; callers own slicing, approval, evidence sufficiency, and status changes.

## Comments

A comment is one append-only file `comment-<slug>.md`; `slug` matches `^[a-z0-9][a-z0-9-]*$` and is unique within its ticket. Revise by adding a new slug. `comment-add` creates the file with the frontmatter shown in [templates/comment.md](templates/comment.md) and a placeholder body, and prints the file path; you then edit that file in place to write the body (conclusions, findings, and pointers - no narrative or raw output).

Comment kinds: `coordination-record`, `contract-decision`, `trivial-change`, `decomposition`, `pre-merge-review`, `merge-verification`, `final-review`.

Comments hold conclusions, findings, and pointers: what ran, what was observed, which SHA and where. Write the acceptance mapping once in `decomposition`; later records cite `AC-3: pass — <pointer>`. Keep narrative and raw command output in the role report, scratch, or CI; a pointer must be concrete enough to judge without re-running. `main.md` holds the contract.

## Commands

| Command | Role |
|---|---|
| `apply-plan` | Apply a `plan.toml` as a round coordination ticket and implementation tickets |
| `new` | Create an implementation or fix ticket in the current round |
| `comment-add` | Append a comment to a ticket |
| `path` | Print a ticket's project-relative file path |
| `show` | Show the ticket graph, frontier, or one ticket |

Command syntax and behavior: [reference/commands.md](reference/commands.md).
