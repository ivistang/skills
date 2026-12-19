---
name: spec-explore
description: Explore an idea against code facts and agree on a design before a spec change exists.
---

# Spec Explore

Turn an idea into an agreed design grounded in code facts before any spec change exists. A complete explore leaves one or more exploration records, one concrete design restatement, explicit user consensus, and one commit. Proposal, tasks, and target specs belong to `spec-propose`.

Run script commands from the project home root. In the commands below, `<skill-base-dir>` is the directory containing this skill's `SKILL.md`; changes live under `changes/`, delivered specs under `specs/`, and domain docs under `domains/`.

## Operating principles

- **Exhaust the design space.** When more than one viable design exists, compare two or three concrete options or prototypes before settling; do not default to the first idea.
- **Foundational thinking.** Settle terms, data shapes, and boundaries before detailing modules or code; module maps and task decomposition wait for `spec-propose`.
- **Experience first.** For product and interaction trade-offs, choose the user's experience over implementation convenience.
- **Raise fidelity with a prototype.** When the user knows the intent but verbal discussion cannot faithfully settle a UI look/interaction or a hard-to-reason state model, call the `prototype` skill in its own throwaway worktree and branch; fold the validated decision back into `design.md` or the exploration record and never merge the prototype.

## Steps

1. **Fix the question.** State the one question the exploration must answer. Ask the user only when ambiguity changes the question or its scope. End when the question is agreed. If the requirements or scope are too foggy to fix one question for a single exploration session, recommend `wayfinder` and stop: wayfinder runs outside Vibe Mode, and this exploration creates no effort state.

2. **Do a preliminary exploration.** Run:
   ```bash
   python3 -I <skill-base-dir>/scripts/spec_explore.py inventory
   ```
   Use the inventory and a quick pass over the relevant code, specs, and domain docs to frame the problem. End when you understand enough to name the change and propose a restatement.

3. **Name the change and draft the restatement.** Derive a kebab-case change name from the request and write a concrete restatement: the behavior the system should have, the decisions and why, the boundaries that remain, and open questions. Show both to the user. End when the user confirms there is no objection to the name and restatement.

4. **Create the change and write the initial `design.md`.** Once confirmed, scaffold the change. When `design.md` already exists for a refresh, skip `scaffold` and edit it in place:
   ```bash
   python3 -I <skill-base-dir>/scripts/spec_explore.py scaffold --change <change>
   ```
   Fill `design.md`'s scaffolded sections from the restatement. An explore-stage design may carry leading YAML frontmatter with `draft: true`; the marker records that the change is not ready for proposal, tasks, tickets, or implementation, and it does not block the explore record commit. End when `changes/<change>/design.md` holds the initial design.

5. **Deep-explore the codebase.** Locate the relevant behavior in source and take `file:line` evidence. Read the current `specs/` capabilities, active `changes/`, and the governing domain docs under `domains/` (glossary, architecture, ADRs) through the `domain-modeling` skill. When a question needs primary-source investigation outside the current repository — library or API docs, upstream source, specifications — call the Skill tool for `research` with the focused question and a target note path such as `notes/research/<question-slug>.md`, then merge its cited findings into the exploration record; local code facts still come from source inspection. Separate **facts** (cited to `file:line` or the primary source), **intent** (the outcome the user wants and why), and **assumptions** (unverified; name what would settle each). As the exploration establishes a term, current architecture fact, or hard-to-reverse technical decision, update the owning domain doc via `domain-modeling` as part of the exploration. Keep durable technical architecture decisions in ADRs; `design.md` holds change-scoped product and behavior decisions. When the user knows the intent but prose is not settling a UI look/interaction or state behavior, call the Skill tool for `prototype` in its own throwaway worktree and branch instead of continuing to guess; record its branch/asset pointer and verdict in the exploration record or `design.md`. End when you can state the current behavior in your own words and every factual claim has a citation or is labeled an assumption.

6. **Write the exploration records.** One question gets one record at `exploration/<question-slug>.md`. Create a template per question when needed:
   ```bash
   python3 -I <skill-base-dir>/scripts/spec_explore.py scaffold --change <change> --exploration <question-slug>
   ```
   Fill the frontmatter with the inspected code `commit` SHA (HEAD of the selected checkout under `repos/<pair-name>/` or the current code worktree) and `updated_at` date, then fill the scaffold headings: Question, Evidence, Current behavior, Constraints, Related specs and changes, Unknowns, and Conclusions. When multiple repository checkouts exist under `repos/`, pass `--repo <pair-name>` to select the inspected checkout. Write artifact prose in the project's documentation language and keep the scaffolded English headings. `research` skill findings may populate the Evidence, Constraints, Unknowns, and Conclusions material, but this skill still owns the record schema, validation, and commit. End when every record answers one question, every factual claim has a citation, and each record's unknown and conclusion sections state the actual result.

7. **Grill only if the user wants it.** Ask whether to refine the design with the `grilling` skill, passing the restatement and codebase exploration results as input. When the answer is yes, invoke it: finding facts is your job, while the decisions are the user's. Keep the design tree conversational and do not write decisions into files during rounds. End when the frontier is empty or the user stops the round.

8. **Present the final design and obtain explicit consensus.** Build the final design from the grilling decisions when grilling happened, otherwise from the deep exploration and its record. Update `design.md`, then give the user its path (`changes/<change>/design.md`) and a summary of changes since the initial restatement, not the full text, and ask for explicit confirmation. Silence, or an answer to a design question, is not consensus. After revisions, update `design.md` again and repeat the path and summary. Module map and task decomposition come later in `spec-propose`. End when the user explicitly confirms the final design and `design.md` holds it.

9. **Validate and commit once, at the end.** Run:
   ```bash
   python3 -I <skill-base-dir>/scripts/spec_explore.py check --change <change>
   ```
   Fix every error. Confirm the domain doc edits produced during exploration with the user and include only explicitly authorized paths (under `domains/`). Then commit with a message following the repository convention:
   ```bash
   python3 -I <skill-base-dir>/scripts/spec_explore.py commit \
     --change <change> --message "<message>"
   # add --include domains/<path> for each approved domain doc
   ```
   The script revalidates, refuses unrelated staged files, stages only `exploration/`, `design.md`, and the authorized domain docs, commits with the given message, and prints the HEAD and status readback. End when the commit exists and the working tree state is reported.

10. **Hand off.** Recommend `spec-propose` and stop. Explore never implements, never creates proposal/tasks/target specs, and never starts the next workflow itself.

## Guardrails

- Product code in the code repository (and its worktrees) is read-only in explore. The only writes are in the project home repo: `changes/<change>/exploration/<question-slug>.md`, `changes/<change>/design.md`, user-authorized `domains/` doc paths (glossary, architecture, ADR, related root maps) updated through `domain-modeling`, and optional `research` destination notes under `notes/research/` (non-authoritative and not staged by the explore commit). `research` writes only the destination note it is given; explore owns validation and the commit. A `prototype` runs only in its own throwaway worktree/branch and is never merged; record its pointer and verdict, not its code.
- One commit at the end of each exploration; a later refresh commits its own delta. Leave unrelated staged and unstaged work alone.
- Wayfinder is an extra recommendation for foggy multi-session exploration, not part of Vibe Mode; recommending or choosing it exits Vibe Mode and creates no effort state.
- Never push; explore only creates local commits.

## Template

### design.md

<design-template>
---
draft: true # true until formalized; false when ready for proposal, tasks, and target specs
skip_specs: false # true if no spec-level behavior changes; false when a delta spec is needed
---

# Design

## Design restatement

### Context

<!-- Current state and constraints that shape the approach. See proposal.md for motivation; don't restate it -->

### Goals / Non-Goals

**Goals**:

<!-- What this design aims to achieve -->

**Non-Goals**:

<!-- What is explicitly out of scope -->

## Decisions

<!-- Change-scoped product and behavior decisions with rationale and alternatives considered; include migration as a decision when needed. Durable technical architecture decisions belong in an ADR. -->

## Module map

<!-- Optional: package/module ownership map; omit when placement is obvious -->

## Risks / Tradeoffs

<!-- Known risks and trade-offs -->

</design-template>

### exploration/<question-slug>.md

<exploration-template>
---
commit: <HEAD SHA actually inspected>
updated_at: <YYYY-MM-DD>
---

# Exploration

## Question

<!-- One question this record answers -->

## Evidence

<!-- `path:line` citations or primary-source URLs; every factual claim cited or labeled as an assumption -->

## Current behavior

<!-- What the code does today, in your own words -->

## Constraints

<!-- Existing contracts, domain rules, and boundaries -->

## Related specs and changes

<!-- Governing capabilities, active changes, ADRs, glossary entries -->

## Unknowns

<!-- Unverified assumptions; name what would settle each -->

## Conclusions

<!-- What the evidence establishes and what remains open -->

</exploration-template>