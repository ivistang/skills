# Archive route

The archive route closes a delivered change: `validate -> reconcile -> archive`.

```mermaid
flowchart LR
    validate -->|clean| archive
    validate -->|conflict/stale| reconcile --> validate
```

- **`validate`** is the shared validation command from the propose route. It checks change structure and target drift; stale or conflict errors send the caller to `reconcile`.
- **`reconcile`** is the shared target-merge command. Resolve conflicts as complete snapshots, then run `validate` again.
- **`fix-citations`** heals dead or out-of-range exploration citations; `archive` runs it automatically after reconciling, so retired files cited by exploration records stop blocking the archive.
- **`archive`** performs the archive operation and its commit together: it runs the archive plan checks, reconciles clean stale targets, compacts active ticket directories into one `<ticket-id>.md` per ticket, writes `spec-delta.md`, syncs target capabilities over delivered specs, removes confirmed retirements, moves the change into `changes/archive/`, drops its duplicate sparse `specs/`, creates the scoped archive commit, and prints the readback.

The calling workflow owns delivery acceptance, retirement confirmation, source issue handling, and whether to archive. These commands only execute and verify the mechanical archive.

Command syntax, options, exit codes, and detailed behavior: [commands.md](commands.md).
