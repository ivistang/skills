---
name: spec-propose
description: Turn a committed exploration into a spec change, or revise an existing change, with a proposal, tasks, and sparse requirement-level target specs.
---

# Spec Propose

Take one change as input, named by the user or clear from context, and create it from its committed explore records or revise it. Propose owns the planning artifacts: proposal, tasks, sparse requirement-level target specs, and the change-level sections of `design.md`. Product code stays untouched. When one change is too large to deliver as one coherent unit, read [reference/SPLITTING.md](reference/SPLITTING.md) and split it into dependent slices before implementation.

Run script commands from the project home root. In the commands below, `<skill-base-dir>` is the directory containing this skill's `SKILL.md`; changes live under `changes/` and delivered specs under `specs/`.

## Operating principles

- **Laziness protocol.** Make the smallest change that solves the problem; add abstractions, capabilities, or requirements only when they earn their place.
- **Subtract before you add.** Before adding a requirement or capability, remove or retire the obsolete one it replaces; use target index omission and retirement declarations instead of leaving dead spec text.
- **Minimize reader load.** Each fact has one home: proposal explains why, design records decisions, requirement files hold complete snapshots, and tasks list work. Link instead of restating.
- **Outcome-oriented execution.** Target requirement files and design describe the delivered end state, not a migration diary or temporary compatibility shape.

## Change layout

```text
specs/<capability>/
  spec.md                       # capability index: purpose and requirement links
  <requirement-slug>.md         # one complete requirement snapshot per file
changes/<change>/
  exploration/<question-slug>.md  # explore records: baseline, evidence, unknowns, conclusions
  design.md                     # restatement, decisions, optional module map, risks/tradeoffs; draft: true until formalized
  proposal.md                   # motivation, scope, capabilities, impact, dependencies, retired capabilities
  tasks.md                      # numbered planning list; created at formalization; tickets carry execution state
  specs/<capability>/
    <requirement-slug>.md       # only changed or added requirement files
    spec.md                     # only when the purpose, requirement list, or order changes
```

## Steps

1. **Resolve the change and establish the Git base.** Resolve the change from the request or conversation context; ask the user only when ambiguity remains. Run:
   ```bash
   python3 -I <skill-base-dir>/scripts/spec_propose.py status --change <change>
   ```
   Follow the status output. If an exploration baseline differs from code HEAD, refresh the affected evidence and its `commit` and `updated_at` frontmatter in that `exploration/<question-slug>.md` record, and update the design restatement if needed; return to `spec-explore` only when the question or design direction itself needs re-exploring. Name the change after its primary capability. If the scope materially changes, rename it and update active references instead of keeping the old name as history.

   Read the delivered state with Git rather than a side file:
   ```bash
   git show HEAD:specs/<capability>/spec.md
   git show HEAD:specs/<capability>/<requirement-slug>.md
   git log --oneline -- specs/<capability>
   ```
   End when you can name the change, its capabilities, and every exploration baseline or target drift status reports.

2. **Scaffold missing artifacts.** Run with every capability the change will touch; omit `--capability` when the design sets `skip_specs: true`:
   ```bash
   python3 -I <skill-base-dir>/scripts/spec_propose.py scaffold \
     --change <change> --capability <capability> [--capability <capability> ...]
   ```
   Follow the scaffold output. Before creating or modifying a capability, check the current `specs/` and active `changes/` so the same behavior is not claimed twice. End when the change has the proposal, design, and (unless still draft) tasks files its state requires, and every intended capability is scaffolded or the design sets `skip_specs: true`.

3. **Write the planning artifacts.** Before writing them, check the split signals in [reference/SPLITTING.md](reference/SPLITTING.md): when the scope contains two or more independently user-observable outcomes, spans multiple loosely coupled capabilities or requirement sets, or separates into weakly coupled task groups with a prerequisite slice, split it into dependent changes before formalizing. Then fill `design.md`'s change-level sections (decisions, optional module map, risks/tradeoffs), and write the proposal, target requirement files, index only when the requirement list changes, and tasks using the templates under `## Template`. Keep `draft: true` until the change is ready for `to-tickets` and implementation; removing it makes numbered tasks required. End when any split decision is settled or recorded as a follow-up change, `proposal.md` covers why, what changes, capabilities, and impact, `design.md` has the required sections, every intended requirement change appears in a target requirement file, an omission from an updated index, or a retirement declaration (or `skip_specs: true`), and tasks are numbered or absent only while `draft: true`.

4. **Offer grilling and settle the design.** Ask whether to use the `grilling` skill to refine the conversational design tree. When the answer is yes, invoke it: facts are yours to find and decisions are the user's. After each round, update the artifacts and show the changed sections. Repeat until the user explicitly confirms the design is stable. That confirmation comes before validation and the commit.

5. **Validate, reconcile stale targets, and commit.** Run:
   ```bash
   python3 -I <skill-base-dir>/scripts/spec_propose.py validate --change <change>
   python3 -I <skill-base-dir>/scripts/spec_propose.py stale-base --change <change>
   ```
   Fix every validation error. With `draft: true`, absent `proposal.md` and `tasks.md` are notes for formalization; design sections and sparse targets still must pass. When `stale-base` reports a target, run the merge preview:
   ```bash
   python3 -I <skill-base-dir>/scripts/spec_propose.py reconcile --change <change>
   ```
   It reports clean auto-merges, scenario-level conflict points (or line hunks within requirement preambles and index files) with current/base/target excerpts, and a summary. Add `--write` to write cleanly merged results to the target files. Resolve any remaining conflict in the target file as a complete snapshot, run `reconcile --write`, and commit the resolution; `--accept-conflicts` is only for manually resolved conflicts and makes that commit the new anchor. A target `spec.md` that omits a delivered requirement link is checked as a deletion. Then commit with a one-line summary without a trailing period:
   ```bash
   python3 -I <skill-base-dir>/scripts/spec_propose.py commit --change <change> [--summary "update <change>"] [--accept-conflicts]
   ```
   The script revalidates, refuses unrelated staged files, stale targets, and commits with no owned diff. It writes `docs(spec): propose <change>` or `docs(spec): update <change>` by default, then prints the HEAD and status readback. Summarize revisions with `git show` and `git diff`; Git history is the only revision log. End when the commit exists, the readback is reported, and no owned change files remain uncommitted.

6. **Hand off.** A committed change can stay untouched across sessions. While `draft: true`, it is not ready for `to-tickets` or implementation: remove the marker, scaffold or write numbered tasks, and validate again. When the codebase evolves, return to `spec-explore` to refresh exploration and design understanding, then revise through `spec-propose`. When no draft marker remains, recommend `to-tickets`. Planning stops here; implementation never starts from this workflow.

## Guardrails

- Planning only; product code stays untouched.
- Target requirement files are complete snapshots. A target capability directory holds only changed or added requirement files, plus `spec.md` when the purpose, requirement list, or order changes; deletions are expressed by omitting the link from the updated index.
- Tasks are a numbered plan; tickets carry execution state.
- Keep `draft: true` until the change is formalized; formalization removes the marker and requires numbered tasks.
- Preserve uncommitted user work. Proposal commits stage only `changes/<change>/`; domain doc updates under `domains/` commit separately in the project home repo.
- Exploration may be absent only when revising an existing full-state change; a new change starts from committed `spec-explore` records.
- Documentation surfaces are live: when planning resolves a term, current architecture fact, or durable decision, update the owning domain docs under `domains/` (glossary, architecture, or ADR) through `domain-modeling` and commit them as a separate documentation change in the project home repo. They do not enter the change task list and do not wait for archive.
- Archiving is a separate post-delivery operation.
- Never push; commits stay local.

## Template

### proposal.md

<proposal-template>
# Proposal

<!-- summary of the proposal -->

## Why

<!-- Explain the motivation for this change. What problem does this solve? Why now? -->

## What Changes

<!-- Describe what will change. Be specific about new capabilities, modifications, or removals. -->

## Capabilities

### New Capabilities

<!-- Capabilities being introduced. Name each capability for a cohesive system
  behavior that can own related requirements as the system evolves. Do not name
  implementation tasks or proposal sections. Avoid broad catch-all names. Use
  kebab-case for path segments you introduce (e.g., user-auth or identity/user-auth)
  that follow the project's existing spec organization. Each creates
  specs/<capability>/. -->
- <capability>: brief description of what this capability covers

### Modified Capabilities

<!-- Existing capabilities whose REQUIREMENTS are changing (not just implementation).
  Only list here if spec-level behavior changes; write the changed requirement files
  under <change>/specs/ and include the capability index only when the requirement
  list changes. Leave empty if no requirement changes. A change with no capabilities
  at all (pure refactor, tooling, docs) must set `skip_specs: true` in design.md.
  Do not invent a requirement just to satisfy validation. -->
- <existing-capability>: what requirement is changing

## Impact

<!-- Affected code, APIs, dependencies, systems -->

## Dependencies

Change dependencies: none

<!-- Other changes that must be delivered before this one. Replace `none` with a
  comma-separated list of backticked change names, e.g. `change-a`, `change-b`.
  Keep prose notes below the line; do not put non-change names in backticks there. -->

## Retired capabilities

None.

</proposal-template>

### tasks.md

<tasks-template>
# Tasks

## 1. <!-- Task Group Name -->

- 1.1 <!-- Task description -->
- 1.2 <!-- Task description -->

## 2. <!-- Task Group Name -->

- 2.1 <!-- Task description -->
- 2.2 <!-- Task description -->

</tasks-template>


### specs/<capability>/spec.md

<spec-index-template>
# Specification

## Purpose

<!-- One or two sentences (50+ characters) on what this capability is for.
  keep it as it is for existing capabilities. -->

## Requirements

- [<Requirement Name>](./<requirement-slug>.md)
- [<Requirement Name>](./<requirement-slug>.md)

</spec-index-template>

### specs/<capability>/<requirement-slug>.md

<requirement-template>

# Requirement: <!-- requirement name -->

<!-- requirement text -->

## Scenario: <!-- scenario name -->
- **WHEN** <!-- condition -->
- **THEN** <!-- expected outcome -->

</requirement-template>