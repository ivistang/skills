# Ticket commands

## Apply a plan

```bash
python3 -B <skill-dir>/scripts/ticket_tracker.py apply-plan --change <change> --round <N> --plan <plan.toml>
```

Plan template and contract comments: [../templates/plan.toml](../templates/plan.toml).

`--round N` is explicit. A new round must equal the highest existing `spec--implement-<K>` plus one (0 when none). If `spec--implement-<N>` already exists, the command is an idempotent retry: the existing coordination title/body must match the plan; existing implementation tickets are reused by slug suffix (`impl--*-<slug>`) with matching title, body, parent, and blockers; only missing tickets are created. New tickets take the next `NN` for the prefix. The coordination ticket is created first, then implementation tickets in topological order preserving plan order among ready tickets. Every implementation ticket gets `parent` set to the coordination id, and plan keys resolve to ticket ids.

Validation of the complete plan happens before any file is created. Partial failure preserves created tickets; re-running creates only missing ones. Success prints the coordination ticket id and `key=<key> -> <ticket-id>` lines in topological order.

## Create a ticket in the current round

```bash
python3 -B <skill-dir>/scripts/ticket_tracker.py new --type implementation --change <change> \
  --title "<title>" --slug <slug> --body-file <path> [--blocked-by <ticket-id,...>]
```

`--type` is `implementation` or `fix`. The ticket is stored under the matching id prefix (`impl--<NN>-<slug>` for implementation, `fix--<NN>-<slug>` for fix). Parent is the highest existing `spec--implement-<N>`; the command fails when no coordination ticket exists. It allocates the next `NN` for the chosen type.

## Add a comment

```bash
python3 -B <skill-dir>/scripts/ticket_tracker.py comment-add <ticket-id> --change <change> \
  --slug <slug> --kind <kind>
```

Creates the comment file with the frontmatter (`kind`, `created`) and a placeholder body, then prints the comment path; edit that file in place to replace the placeholder with the body (conclusions, findings, and pointers - no narrative or raw output). Rejects an existing slug, an unknown ticket, a compacted or withdrawn ticket, and an invalid kind. Comments are append-only: to revise a published comment, add a new slug rather than editing the old file.

## Get a ticket path

```bash
python3 -B <skill-dir>/scripts/ticket_tracker.py path <ticket-id> --change <change>
```

Prints the project-relative path to `main.md` for an active ticket, or `<ticket-id>.md` for a compacted ticket.

## Show the graph or one ticket

```bash
python3 -B <skill-dir>/scripts/ticket_tracker.py show --change <change>
python3 -B <skill-dir>/scripts/ticket_tracker.py show --change <change> <ticket-id> [--full | --kind <kind>]
```

Without a ticket id, prints the graph in topological dependency order with `status` (`open`, `closed`, `withdrawn`), `parent`, `blocked_by`, and title, followed by `frontier: ...`.

With a ticket id, the default is a summary: the ticket body plus one line per comment with slug, kind, and created. `--full` prints the complete rendered ticket identical to the compacted file. `--kind <kind>` prints the ticket body plus the full text of matching comments, sorted by creation.
