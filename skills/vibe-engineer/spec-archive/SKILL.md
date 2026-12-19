---
name: spec-archive
description: Archive a delivered spec change into the current specs.
---

Archive is the delivery close: current specs become the delivered state, and the change becomes immutable history. Archive accepts only committed inputs for the selected change and the current specs it affects, plus a confirmed delivery; numbered tasks alone are not acceptance.

Run script commands from the project home root. In the commands below, `<skill-base-dir>` is the directory containing this skill's `SKILL.md`; `<spec-propose-base-dir>` is the directory containing the `spec-propose` skill's `SKILL.md`; changes live under `changes/` and delivered specs under `specs/`.

## Operating principles

- **Sequence verifiable units.** Check, resolve conflicts, confirm delivery, apply, and commit form ordered checkable gates; do not move past a failing check or mutate before conflicts are resolved.
- **Make operations idempotent.** Compute each step from current specs and archive state and apply only the difference; after a failed commit or moved directory, inspect actual state and recover through Git instead of rerunning apply blindly.
- **Prove it works.** Treat the committed archive readback, surviving specs, and actual Git state as the result, not the script's claimed success.
- **Encode lessons in structure.** Before closing, surface pending lessons for a tracked change through the tracking flow so rule-worthy lessons are guarded or handed off instead of lingering only in local progress state.

## Specs layout

```text
specs/<capability>/
  spec.md                       # capability index: fixed `# Specification`, purpose, requirement links
  <requirement-slug>.md         # one complete requirement snapshot per file
changes/<change>/
  proposal.md                   # scope, capabilities, retired capabilities
  design.md                     # decisions, optional module map, risks/tradeoffs
  tasks.md                      # numbered planning list
  specs/<capability>/
    <requirement-slug>.md       # only changed or added requirement files
    spec.md                     # only when the purpose, requirement list, or order changes
changes/archive/YYYY-MM-DD-<change>/  # immutable archived changes
  spec-delta.md                 # generated delta status: added/modified/removed requirements, index changes, retirements
```

## Steps

1. **Select the change and prove its affected inputs are committed.** Run:
   ```bash
   python3 -I <skill-base-dir>/scripts/spec_archive.py check --change <change>
   ```
   The check requires the selected change directory and its affected current specs to be committed and clean. Unrelated unstaged project home work is left alone; unrelated staged files are refused. It prints the archive plan, per-capability requirement counts (`added`, `modified`, `removed`), and a merge preview using the `spec-propose` validator and reconcile: clean stale targets are merged on apply, while conflicts report the conflicting scenario or requirement text with current/base/target excerpts and a merge summary. When affected inputs are uncommitted, stop and ask the user to commit them through the owning writeback path (`spec-explore` for an explore record, `spec-propose` for change artifacts); do not commit on their behalf. End when the plan is visible and every affected input is committed; a conflict result is handled in step 3. New archives generate `spec-delta.md` on apply; historical archives keep their existing layout.

2. **Confirm delivery and acceptance.** Confirm that the delivered change is merged and its implementation tickets completed the tracker acceptance flow. Then ask the user explicitly whether delivery and acceptance are confirmed for this change. Verify which surviving scenarios own the delivered behavior, and treat any incomplete task as a question for the user rather than an automatic blocker. End only on an explicit confirmation; proceed to step 3 or stop.

3. **Resolve target merges.** When `check` reports conflicts, stop before archiving. Scenario changes are normal and merge per scenario block: different scenarios changed on the two sides merge cleanly, and a scenario changed on one side only is taken as-is. A conflict means both sides changed the same scenario or requirement text, added or deleted the same scenario incompatibly, or independently changed a requirement omitted from the target index.
   - Resolve each conflicted target file into a complete requirement snapshot or index, including the delivered change. For a removal conflict, restore the link or accept the delivered requirement change in the target index.
   - Run the reconcile command to write clean merges and see any remaining conflict points and summary:
     ```bash
     python3 -I <spec-propose-base-dir>/scripts/spec_propose.py reconcile --change <change> --write
     ```
   - Commit the reconciliation through `spec-propose`. Pass `--accept-conflicts` only when you manually resolved conflicts; that commit records the resolved target as the new anchor:
     ```bash
     python3 -I <spec-propose-base-dir>/scripts/spec_propose.py commit \
       --change <change> --summary "reconcile target specs" [--accept-conflicts]
     ```
     Reconcile reports a manually resolved conflict against the old anchor until that commit lands; re-run `check` afterward. End when `check` passes with no conflicts or stale targets.

4. **Handle capability retirement.** For every capability under `## Retired capabilities` in `proposal.md`, read the evidence and ask the user to confirm that specific retirement. The proposal must name the capability and its reason, and the check refuses a retirement with no current spec or with a target capability. Pass `--confirm-retirement` only after that explicit confirmation. End when each retirement is confirmed or the user cancels.

5. **Apply the archive.** Run:
   ```bash
   python3 -I <skill-base-dir>/scripts/spec_archive.py apply --change <change> [--confirm-retirement]
   ```
   The script reconciles clean stale targets, writes `spec-delta.md` with the requirement-level delta status, applies the sparse target capabilities over the delivered specs, removes only confirmed retirements, moves the change to `changes/archive/YYYY-MM-DD-<change>`, and drops the archived change's duplicate sparse `specs/` directory. It prints the sync/retire lines, per-capability added/modified/removed counts, merge summary, delta path, and the next commit command. It refuses conflicts before syncing or moving; unrelated unstaged work is untouched. End when the archive path exists and apply reports it.

6. **Commit the archive.** Run:
   ```bash
   python3 -I <skill-base-dir>/scripts/spec_archive.py commit \
     --change <change> --date <date> [--message "<message>"]
   ```
   The script stages only the old change path, the archived change, and its affected current specs (derived from `spec-delta.md` and `proposal.md` retirements); it refuses unrelated staged files and commits `docs(spec): archive <change>` or the given message, then prints the HEAD and status readback. If the commit fails after the move, report the state and recover with Git; do not force a second apply. End when the archive commit exists and the readback is reported.

7. **Report the close.** When the change is tracked in `vibe-mode`, confirm its pending lessons are resolved or handed off before reporting the close. State the archive path, the `spec-delta.md` path, which capabilities were updated or retired with their added/modified/removed counts, any merge summary, the commit SHA, and the post-commit status. Archived changes are immutable and not revalidated.

## Guardrails

- Archive is final: archived changes and synced specs are not edited afterward; later work starts a new change.
- Never archive without explicit delivery and acceptance confirmation, and never pass `--confirm-retirement` without confirming each named capability.
- Use `--accept-conflicts` only after manually resolving every conflict into complete snapshots; clean merges are automatic.
- Draft designs are not archivable; formalization comes first.
- Never push; archive commits stay local.
- Git history is the record: keep no custom revision log or base metadata. A new archive keeps a generated `spec-delta.md` status index and drops the duplicate sparse `specs/`; historical archives retain their existing layout and are not rewritten.
